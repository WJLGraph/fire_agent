"""
系统管理接口 — 数据源配置 / 模型接入 / Agent 参数 / 系统日志 / 用户权限管理
"""
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
import dotenv
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.routes.media import VISION_UPLOAD_DIR
from app.core.amd_directory import fetch_amd_directory
from app.core.bailian_directory import fetch_bailian_free_models
from app.core.bailian_quota_data import get_bailian_account_quota
from app.core.config import settings
from app.core.database import get_db
from app.core.llm import (
    fetch_coarena_directory,
    fetch_coarena_limits,
    probe_coarena_free_tier,
    is_qwen3_8_available,
    list_provider_models,
)
from app.core.memory_store import delete_user_preferences
from app.core.redact import redact
from app.core.security import get_current_user, get_current_admin
from app.models.kb_document import KbDocument
from app.models.query_history import QueryHistory
from app.models.rag_history import RagHistory
from app.models.report import AnalysisReport
from app.models.task import AgentTask, AgentTaskStep
from app.models.user import User
from app.models.vision import VisionHistory
from app.schemas.admin import ConfigUpdate, RoleUpdate

# 路由级授权收口：本文件所有端点默认要求管理员。
# 用 router 级 dependencies 而不是逐个函数改 —— 逐个改会漏（此前 /config、/logs 等
# 9 个端点就只挂了 get_current_user，任何登录用户都能改写厂商密钥并读全站日志），
# router 级默认全拦，将来新增端点自动继承，无需再记「这个端点该不该限管理员」。
# 下方 3 个 /users 端点保留各自的 get_current_admin 依赖，重复声明不改变行为。
router = APIRouter(dependencies=[Depends(get_current_admin)])

# ====== 简易系统日志（内存环形缓冲） ======
_SYSTEM_LOGS = []
_MAX_LOGS = 200


def log_system_event(source: str, message: str, level: str = "INFO"):
    """记录一条系统日志（供其他模块调用）

    入缓冲前先脱敏：这条日志会被「系统管理 · 运行日志」整条回显给前端，而调用方
    传进来的常常是异常字符串——LLM/地图类报错习惯把请求 URL 原样打出来，里面就带
    api_key。写入口统一洗一遍，比要求每个调用方「记得别把 key 拼进 message」可靠。
    """
    _SYSTEM_LOGS.insert(0, {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "level": level,
        "source": source,
        "message": redact(message),
    })
    if len(_SYSTEM_LOGS) > _MAX_LOGS:
        _SYSTEM_LOGS.pop()


# ====== Agent 参数（内存态，可从环境默认值覆盖） ======
AGENT_CONFIG = {
    "orchestrator_temperature": 0.2,
    "report_temperature": 0.4,
    "max_agents": 5,
}

# ====== 阿里百炼免费额度模型目录（新用户开通即送；额度政策可能调整，以百炼控制台为准） ======
# category: text=大语言 / vision=视觉 / multimodal=全模态 / audio=语音 / embedding=向量
BAILIAN_FREE_MODELS = {
    # ---- 大语言模型 ----
    "qwen-flash":        {"name": "Qwen-Flash 极速版",   "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "text", "desc": "速度最快、成本最低，适合智能查询意图解析"},
    "qwen-turbo":        {"name": "Qwen-Turbo 标准版",   "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "text", "desc": "均衡性价比，适合高频调用"},
    "qwen-plus":         {"name": "Qwen-Plus 增强版",    "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "text", "desc": "效果与性能均衡，系统默认模型"},
    "qwen-max":          {"name": "Qwen-Max 旗舰版",     "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "text", "desc": "最强推理能力，适合报告生成"},
    "qwen-long":         {"name": "Qwen-Long 长文本",    "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "text", "desc": "超长上下文，适合大文档处理"},
    "deepseek-v3":       {"name": "DeepSeek-V3",         "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "text", "desc": "DeepSeek 通用对话模型"},
    "deepseek-r1":       {"name": "DeepSeek-R1 推理版",  "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "text", "desc": "深度推理，适合复杂分析"},
    "qwq-plus":          {"name": "QwQ-Plus 推理版",     "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "text", "desc": "Qwen 推理增强模型"},
    "qwen3-235b-a22b":   {"name": "Qwen3-235B-A22B",     "quota": "100万 tokens", "validity": "90天",  "days": 90,  "category": "text", "desc": "Qwen3 旗舰 MoE 大模型"},
    "qwen3-32b":         {"name": "Qwen3-32B",           "quota": "100万 tokens", "validity": "90天",  "days": 90,  "category": "text", "desc": "Qwen3 中等规模"},
    "qwen3-30b-a3b":     {"name": "Qwen3-30B-A3B",       "quota": "100万 tokens", "validity": "90天",  "days": 90,  "category": "text", "desc": "Qwen3 MoE 高性价比"},
    "qwen3-14b":         {"name": "Qwen3-14B",           "quota": "100万 tokens", "validity": "90天",  "days": 90,  "category": "text", "desc": "Qwen3 轻量版"},
    "qwen3-8b":          {"name": "Qwen3-8B",            "quota": "100万 tokens", "validity": "90天",  "days": 90,  "category": "text", "desc": "Qwen3 轻量版"},
    "qwen3-4b":          {"name": "Qwen3-4B",            "quota": "100万 tokens", "validity": "90天",  "days": 90,  "category": "text", "desc": "Qwen3 极轻量"},
    # ---- 视觉模型 ----
    "qwen-vl-plus":              {"name": "Qwen-VL-Plus",         "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "vision", "desc": "图文理解主力模型"},
    "qwen-vl-max":               {"name": "Qwen-VL-Max",          "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "vision", "desc": "视觉理解旗舰"},
    "qwen2.5-vl-72b-instruct":   {"name": "Qwen2.5-VL-72B",       "quota": "100万 tokens", "validity": "90天",  "days": 90,  "category": "vision", "desc": "开源视觉大模型 72B"},
    "qwen2.5-vl-32b-instruct":   {"name": "Qwen2.5-VL-32B",       "quota": "100万 tokens", "validity": "90天",  "days": 90,  "category": "vision", "desc": "开源视觉大模型 32B"},
    "qvq-plus":                  {"name": "QvQ-Plus 视觉推理",     "quota": "100万 tokens", "validity": "90天",  "days": 90,  "category": "vision", "desc": "视觉推理增强"},
    "qwen3-vl-plus":             {"name": "Qwen3-VL-Plus",        "quota": "100万 tokens", "validity": "90天",  "days": 90,  "category": "vision", "desc": "Qwen3 视觉理解"},
    # ---- 全模态模型 ----
    "qwen-omni-turbo":  {"name": "Qwen-Omni-Turbo",     "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "multimodal", "desc": "文本+图像+音频全模态理解"},
    "qwen-omni-plus":   {"name": "Qwen-Omni-Plus",      "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "multimodal", "desc": "全模态旗舰"},
    "qwen3-omni-flash": {"name": "Qwen3-Omni-Flash",    "quota": "100万 tokens", "validity": "90天",  "days": 90,  "category": "multimodal", "desc": "Qwen3 全模态极速版"},
    # ---- 语音模型 ----
    "qwen-tts":            {"name": "Qwen-TTS 语音合成",       "quota": "限时免费", "validity": "以控制台为准", "days": 90, "category": "audio", "usage": "tts", "desc": "文本转语音"},
    "qwen3-tts-flash":     {"name": "Qwen3-TTS-Flash",         "quota": "限时免费", "validity": "以控制台为准", "days": 90, "category": "audio", "usage": "tts", "desc": "新一代语音合成"},
    "cosyvoice-v2":        {"name": "CosyVoice-2 语音合成",     "quota": "限时免费", "validity": "以控制台为准", "days": 90, "category": "audio", "usage": "tts", "desc": "情感语音合成"},
    "paraformer-v2":       {"name": "Paraformer-V2 识别",       "quota": "限时免费", "validity": "以控制台为准", "days": 90, "category": "audio", "usage": "asr", "desc": "语音识别"},
    "qwen3-asr-flash":     {"name": "Qwen3-ASR-Flash 识别",    "quota": "限时免费", "validity": "以控制台为准", "days": 90, "category": "audio", "usage": "asr", "desc": "新一代语音识别"},
    # ---- 向量模型（RAG Embedding） ----
    "text-embedding-v3":  {"name": "Text-Embedding-V3",  "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "embedding", "desc": "系统 RAG 默认向量模型（1024维）"},
    "text-embedding-v4":  {"name": "Text-Embedding-V4",  "quota": "100万 tokens", "validity": "180天", "days": 180, "category": "embedding", "desc": "新一代向量模型（多维度）"},
}

# 免费额度模型分类展示名称
MODEL_CATEGORIES = {
    "text": "大语言模型",
    "vision": "视觉模型",
    "multimodal": "全模态模型",
    "audio": "语音模型",
    "embedding": "向量模型",
}

# 百炼控制台直达链接（免费额度各分类页 + 高校权益）
BAILIAN_CONSOLE_URLS = {
    "console": "https://bailian.console.aliyun.com",
    "free_text": "https://bailian.console.aliyun.com/cn-beijing?tab=costing-balance#/costing-balance/free-quota?modelType=Text",
    "free_vision": "https://bailian.console.aliyun.com/cn-beijing?tab=costing-balance#/costing-balance/free-quota?modelType=Vision",
    "free_multimodal": "https://bailian.console.aliyun.com/cn-beijing?tab=costing-balance#/costing-balance/free-quota?modelType=Multimodal",
    "free_audio": "https://bailian.console.aliyun.com/cn-beijing?tab=costing-balance#/costing-balance/free-quota?modelType=Audio",
    "free_embedding": "https://bailian.console.aliyun.com/cn-beijing?tab=costing-balance#/costing-balance/free-quota?modelType=Embedding",
    "usage": "https://bailian.console.aliyun.com/cn-beijing?tab=costing-balance#/costing-balance",
    "aliyun_benefit": "https://home.console.aliyun.com/home/dashboard/Benefit",
}

# ====== AMD GPU Cloud ======
# 模型目录实时抓取自官方 tokenfactory 页面（app/core/amd_directory.py），
# 计费层级（免费/限时免费/付费）由官方 badge/section 自动标注，不做本地写死。
# tier 展示名称
AMD_TIER_NAMES = {"free": "免费", "limited_free": "限时免费", "paid": "付费"}

# AMD 开发者控制台直达链接
AMD_CONSOLE_URLS = {
    "console": "https://developer.amd.com.cn/",
    "models": "https://developer.amd.com.cn/radeon",
    "usage": "https://developer.amd.com.cn/",
}

# LongCat 官方模型目录（仅 LLM；来源: https://longcat.chat/platform/docs/zh/）
LONGCAT_MODELS = [
    {"id": "LongCat-2.5-Preview", "name": "LongCat-2.5-Preview",
     "desc": "高性能 Agentic 模型（1M 上下文 / 最大输出 128K）"},
    {"id": "LongCat-2.0", "name": "LongCat-2.0",
     "desc": "高性能 Agentic 模型（1M 上下文 / 最大输出 128K）"},
]

# LongCat 平台直达链接
LONGCAT_CONSOLE_URLS = {
    "console": "https://longcat.chat/platform/",
    "docs": "https://longcat.chat/platform/docs/zh/",
}

# coarena 平台直达链接
COARENA_CONSOLE_URLS = {
    "console": "https://coarena.ai/",
    "docs": "https://coarena.ai/docs",
}

# ====== 配置变更日志：字段中文名 + 旧→新 明细 ======
CONFIG_FIELD_LABELS = {
    "active_provider": "当前模型底座",
    "amap_key": "高德地图 Key",
    "llm_api_key": "阿里百炼 API Key",
    "llm_api_base": "阿里百炼 API 地址",
    "llm_model": "阿里百炼对话模型",
    "embedding_model": "向量模型",
    "vision_provider": "视觉提供商",
    "vision_model": "视觉模型",
    "asr_model": "语音识别模型",
    "tts_provider": "语音合成提供商",
    "tts_model": "语音合成模型",
    "ocr_provider": "文档识别提供商",
    "ocr_model": "文档识别模型",
    "amd_api_key": "AMD API Key",
    "amd_api_base": "AMD API 地址",
    "amd_model": "AMD 对话模型",
    "ollama_api_base": "Ollama 地址",
    "ollama_model": "Ollama 模型",
    "longcat_api_key": "LongCat API Key",
    "longcat_api_base": "LongCat API 地址",
    "longcat_model": "LongCat 对话模型",
    "coarena_api_key": "coarena API Key",
    "coarena_api_base": "coarena API 地址",
    "coarena_model": "coarena 对话模型",
    "qwen3_8_flash_start": "Qwen3.8-Flash 可用起始时间",
    "qwen3_8_flash_end": "Qwen3.8-Flash 可用结束时间",
    "kb_chunk_size": "知识库切片大小",
    "kb_chunk_overlap": "知识库切片重叠",
    "kb_top_k": "知识库检索条数",
    "rerank_enabled": "检索精排",
    "rerank_model": "精排模型",
    "llm_stream_enabled": "流式输出",
    "agent_require_approval": "报告人工审批",
    "orchestrator_temperature": "编排温度",
    "report_temperature": "报告温度",
    "max_agents": "最大并发 Agent 数",
}
_SECRET_FIELDS = {"amap_key", "llm_api_key", "amd_api_key", "longcat_api_key", "coarena_api_key"}
_PROVIDER_FIELDS = {"active_provider", "vision_provider", "tts_provider", "ocr_provider"}
_PROVIDER_VALUE_LABELS = {
    "aliyun": "阿里百炼", "amd": "AMD GPU Cloud", "ollama": "本地 Ollama",
    "longcat": "LongCat", "coarena": "coarena", "local": "本地引擎",
}


def _fmt_change(field: str, val) -> str:
    """配置变更日志的取值展示：密钥脱敏、布尔译开/关、提供商译中文名"""
    if val is None or val == "":
        return "未设置"
    if field in _SECRET_FIELDS:
        return _mask(str(val))
    if isinstance(val, bool):
        return "开" if val else "关"
    if field in _PROVIDER_FIELDS:
        return _PROVIDER_VALUE_LABELS.get(str(val), str(val))
    return str(val)

# ====== 配置脱敏 ======
def _mask(key: str) -> str:
    """敏感字段脱敏：只留 3 位前缀用于「辨认是哪把 key」，后缀一律不显示。

    此前是 `key[:3] + "****" + key[-3:]`，6 个真实字符对定长 API key 来说足以
    在撞库/日志泄露时缩小爆破空间；接口返回给前端的任何东西都算公开面。
    """
    if not key:
        return ""
    if len(key) <= 3:
        return "*" * len(key)
    return key[:3] + "****"


def _current_config() -> dict:
    """返回去敏的当前配置 + Agent 参数"""
    return {
        "datasource": {
            "database_url": settings.DATABASE_URL.split("@")[-1],
            "amap_key": _mask(settings.AMAP_KEY),
        },
        "model": {
            "active_provider": settings.ACTIVE_LLM_PROVIDER,
            # 阿里云 / 通用 OpenAI
            "llm_api_key": _mask(settings.LLM_API_KEY),
            "llm_api_base": settings.LLM_API_BASE,
            "llm_model": settings.LLM_MODEL,
            "embedding_model": settings.EMBEDDING_MODEL,
            # 视觉 / 语音模型
            "vision_provider": settings.VISION_PROVIDER,
            "vision_model": settings.VISION_MODEL,
            "asr_model": settings.ASR_MODEL,
            "tts_provider": settings.TTS_PROVIDER,
            "tts_model": settings.TTS_MODEL,
            "ocr_provider": settings.OCR_PROVIDER,
            "ocr_model": settings.OCR_MODEL,
            # AMD GPU Cloud
            "amd_api_key": _mask(settings.AMD_API_KEY),
            "amd_api_base": settings.AMD_API_BASE,
            "amd_model": settings.AMD_MODEL,
            # 本地 Ollama
            "ollama_api_base": settings.OLLAMA_API_BASE,
            "ollama_model": settings.OLLAMA_MODEL,
            # LongCat（仅 LLM）
            "longcat_api_key": _mask(settings.LONGCAT_API_KEY),
            "longcat_api_base": settings.LONGCAT_API_BASE,
            "longcat_model": settings.LONGCAT_MODEL,
            # coarena（仅 LLM，每日免费额度限特定模型）
            "coarena_api_key": _mask(settings.COARENA_API_KEY),
            "coarena_api_base": settings.COARENA_API_BASE,
            "coarena_model": settings.COARENA_MODEL,
            # Qwen3.8-Flash-Next 时间窗口
            "qwen3_8_flash_start": settings.QWEN3_8_FLASH_START,
            "qwen3_8_flash_end": settings.QWEN3_8_FLASH_END,
            "qwen3_8_available": is_qwen3_8_available(),
        },
        "rag": {
            "kb_chunk_size": settings.KB_CHUNK_SIZE,
            "kb_chunk_overlap": settings.KB_CHUNK_OVERLAP,
            "kb_top_k": settings.KB_TOP_K,
            "rerank_enabled": settings.RERANK_ENABLED,
            "rerank_model": settings.RERANK_MODEL,
            "llm_stream_enabled": settings.LLM_STREAM_ENABLED,
        },
        "agent": {
            **dict(AGENT_CONFIG),
            "require_approval": settings.AGENT_REQUIRE_APPROVAL,
        },
    }


@router.get("/config")
async def get_config(current: User = Depends(get_current_user)):
    """获取系统当前配置（脱敏，需登录）"""
    return {"code": 200, "message": "success", "data": _current_config()}


@router.post("/config")
async def update_config(req: ConfigUpdate, current: User = Depends(get_current_user)):
    """更新系统配置（写入 .env 并热生效）"""
    env_path = Path(".env")
    updated = {}
    mappings = {
        "active_provider": "ACTIVE_LLM_PROVIDER",
        "amap_key": "AMAP_KEY",
        "llm_api_key": "LLM_API_KEY",
        "llm_api_base": "LLM_API_BASE",
        "llm_model": "LLM_MODEL",
        "embedding_model": "EMBEDDING_MODEL",
        "vision_provider": "VISION_PROVIDER",
        "vision_model": "VISION_MODEL",
        "asr_model": "ASR_MODEL",
        "tts_provider": "TTS_PROVIDER",
        "tts_model": "TTS_MODEL",
        "ocr_provider": "OCR_PROVIDER",
        "ocr_model": "OCR_MODEL",
        "amd_api_key": "AMD_API_KEY",
        "amd_api_base": "AMD_API_BASE",
        "amd_model": "AMD_MODEL",
        "ollama_api_base": "OLLAMA_API_BASE",
        "ollama_model": "OLLAMA_MODEL",
        "longcat_api_key": "LONGCAT_API_KEY",
        "longcat_api_base": "LONGCAT_API_BASE",
        "longcat_model": "LONGCAT_MODEL",
        "coarena_api_key": "COARENA_API_KEY",
        "coarena_api_base": "COARENA_API_BASE",
        "coarena_model": "COARENA_MODEL",
        "qwen3_8_flash_start": "QWEN3_8_FLASH_START",
        "qwen3_8_flash_end": "QWEN3_8_FLASH_END",
        "kb_chunk_size": "KB_CHUNK_SIZE",
        "kb_chunk_overlap": "KB_CHUNK_OVERLAP",
        "kb_top_k": "KB_TOP_K",
        "rerank_enabled": "RERANK_ENABLED",
        "rerank_model": "RERANK_MODEL",
        "llm_stream_enabled": "LLM_STREAM_ENABLED",
        "agent_require_approval": "AGENT_REQUIRE_APPROVAL",
    }
    changes = []
    requested = False
    for field, env_key in mappings.items():
        val = getattr(req, field, None)
        if val is None:
            continue
        requested = True
        # 跳过脱敏值（防止前端把掩码 ak_****F9D 当真实密钥写回 .env）
        if "****" in str(val):
            continue
        old = getattr(settings, env_key, None)
        if str(old) == str(val):
            continue  # 与当前值一致：不重写 .env、不计入变更明细
        setattr(settings, env_key, val)
        if env_path.exists():
            dotenv.set_key(env_path, env_key, str(val))
        updated[field] = val
        changes.append(
            f"{CONFIG_FIELD_LABELS.get(field, field)}：{_fmt_change(field, old)} → {_fmt_change(field, val)}"
        )

    # Agent 参数（仅内存态）
    agent_fields = ["orchestrator_temperature", "report_temperature", "max_agents"]
    for f in agent_fields:
        val = getattr(req, f, None)
        if val is None:
            continue
        requested = True
        old = AGENT_CONFIG.get(f)
        if old == val:
            continue
        AGENT_CONFIG[f] = val
        updated[f] = val
        changes.append(f"{CONFIG_FIELD_LABELS.get(f, f)}：{old} → {val}")

    # 每次保存都落一条日志：有变更写「中文名：旧 → 新」明细，无变更也明确告知，
    # 避免管理端点保存后运行日志毫无动静
    if changes:
        log_system_event("config", "更新配置：" + "；".join(changes))
    elif requested:
        log_system_event("config", "保存配置：各项与当前配置一致，无变更")
    return {"code": 200, "message": "success", "data": {"updated": updated, "config": _current_config()}}


@router.post("/test/db")
async def test_db(current: User = Depends(get_current_user)):
    """测试数据库连接"""
    from sqlalchemy import text
    from app.core.database import engine
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        log_system_event("datasource", "数据库连接测试成功: " + settings.DATABASE_URL.split("@")[-1])
        return {"code": 200, "message": "success", "data": {"ok": True, "detail": "数据库连接正常"}}
    except Exception as e:
        return {"code": 200, "message": "success", "data": {"ok": False, "detail": str(e)[:200]}}


@router.post("/test/llm")
async def test_llm(current: User = Depends(get_current_user)):
    """测试当前活跃提供商模型连接"""
    from app.core.llm import llm_available
    if not llm_available():
        provider = settings.ACTIVE_LLM_PROVIDER
        key_field = {"amd": "AMD_API_KEY", "ollama": "OLLAMA_API_BASE", "longcat": "LONGCAT_API_KEY",
                     "coarena": "COARENA_API_KEY"}.get(provider, "LLM_API_KEY")
        return {"code": 200, "message": "success", "data": {"ok": False, "detail": f"未配置 {key_field}"}}
    from langchain_core.messages import HumanMessage
    llm = __import__("app.core.llm", fromlist=["get_llm"]).get_llm(temperature=0)
    if llm is None:
        provider = settings.ACTIVE_LLM_PROVIDER
        detail = (
            "Qwen3.8-Flash-Next 不在可用时间窗口内"
            if provider == "amd" and "Qwen3.8" in settings.AMD_MODEL and not is_qwen3_8_available()
            else "模型不可用"
        )
        return {"code": 200, "message": "success", "data": {"ok": False, "detail": detail}}
    try:
        resp = llm.invoke([HumanMessage(content="回复OK两个字")])
        text = resp.content if hasattr(resp, "content") else str(resp)
        active_model = {
            "amd": settings.AMD_MODEL,
            "ollama": settings.OLLAMA_MODEL,
            "longcat": settings.LONGCAT_MODEL,
            "coarena": settings.COARENA_MODEL,
        }.get(settings.ACTIVE_LLM_PROVIDER, settings.LLM_MODEL)
        log_system_event("model", f"模型连接测试成功: {active_model}（{settings.ACTIVE_LLM_PROVIDER}）")
        return {"code": 200, "message": "success", "data": {"ok": True, "detail": f"模型响应：{text[:50]}"}}
    except Exception as e:
        return {"code": 200, "message": "success", "data": {"ok": False, "detail": str(e)[:200]}}


@router.get("/llm/models")
async def list_llm_models(provider: str = "aliyun", current: User = Depends(get_current_user)):
    """
    获取 LLM 提供商可用模型列表（含百炼免费额度信息、模型分类、密钥概况）

    - 百炼：实时解析官方计费文档的免费额度目录（官方新增/调整自动跟随），
      并调用 /models 端点校验当前 Key 可用模型；
      文档抓取失败时回退内置静态目录。
    - AMD：实时抓取官方 tokenfactory 目录（免费/限时免费/付费自动标注）。
    控制台「账号免费额度剩余量/过期时间/状态」为账号级数据，
    由 /bailian/quota 端点配合用户 Cookie 实时获取（响应附控制台直达链接）。
    """
    if provider not in ("aliyun", "amd", "ollama", "longcat", "coarena"):
        provider = "aliyun"
    current_model = {
        "aliyun": settings.LLM_MODEL,
        "amd": settings.AMD_MODEL,
        "ollama": settings.OLLAMA_MODEL,
        "longcat": settings.LONGCAT_MODEL,
        "coarena": settings.COARENA_MODEL,
    }[provider]
    available = list_provider_models(provider)
    fetch_ok = bool(available)
    avail_set = set(available)

    def _row(mid: str, name: str, quota: str, validity: str, days: int, desc: str,
             category: str, is_free: bool, verified: bool, usage: str = ""):
        # 按分类匹配当前使用的模型（text→LLM / embedding→Embedding / vision→Vision / audio→ASR/TTS）
        if provider == "amd":
            # AMD：text→AMD_MODEL；vision→VISION_MODEL（仅当视觉提供商为 amd 时）；
            # speech→TTS_MODEL（TTS_PROVIDER=amd）；ocr→OCR_MODEL（OCR_PROVIDER=amd）
            if category == "vision":
                cur = settings.VISION_MODEL if settings.VISION_PROVIDER == "amd" else ""
            elif category == "speech":
                cur = settings.TTS_MODEL if settings.TTS_PROVIDER == "amd" else ""
            elif category == "ocr":
                cur = settings.OCR_MODEL if settings.OCR_PROVIDER == "amd" else ""
            else:
                cur = settings.AMD_MODEL
        elif provider == "longcat":
            cur = settings.LONGCAT_MODEL
        elif provider == "coarena":
            cur = settings.COARENA_MODEL
        elif category == "audio":
            cur = settings.TTS_MODEL if usage == "tts" else settings.ASR_MODEL
        else:
            current_map = {
                "text": settings.LLM_MODEL,
                "embedding": settings.EMBEDDING_MODEL,
                "vision": settings.VISION_MODEL if settings.VISION_PROVIDER == "aliyun" else "",
                "multimodal": settings.VISION_MODEL if settings.VISION_PROVIDER == "aliyun" else "",
            }
            cur = current_map.get(category, settings.LLM_MODEL)
        return {
            "id": mid, "name": name, "free_quota": quota, "validity": validity, "days": days,
            "desc": desc, "category": category, "usage": usage,
            "category_name": MODEL_CATEGORIES.get(category, "其他"),
            "is_free": is_free, "verified": verified, "is_current": mid == cur,
        }

    def _guess_category(mid: str) -> str:
        """根据模型 ID 推断分类（用于 /models 返回中不在免费目录的模型）"""
        low = mid.lower()
        if "embedding" in low or "rerank" in low:
            return "embedding"
        if "omni" in low:
            return "multimodal"
        if any(k in low for k in ("tts", "asr", "audio", "paraformer", "cosyvoice", "sambert")):
            return "audio"
        if any(k in low for k in ("vl", "qvq", "-vision")):
            return "vision"
        return "text"

    def _usage_of(mid: str) -> str:
        """推断语音模型的用途（tts / asr），用于匹配当前 ASR/TTS 配置"""
        low = mid.lower()
        if any(k in low for k in ("tts", "cosyvoice", "sambert", "voice-enrollment", "voice-design")):
            return "tts"
        if any(k in low for k in ("asr", "paraformer", "transcription")):
            return "asr"
        return ""

    models = []
    if provider == "aliyun":
        # 1) 实时解析官方计费文档的免费额度目录（官方新增/调整自动跟随）
        directory = fetch_bailian_free_models()
        dir_ids = set()
        if directory:
            for m in directory:
                mid = m["model"]
                dir_ids.add(mid)
                models.append(_row(mid, mid, m["quota"], m["validity"], m["days"],
                                   f"{m['desc']}（官方免费额度目录）", m["category"], True,
                                   mid in avail_set, _usage_of(mid)))
        else:
            # 文档抓取/解析失败 → 回退内置静态目录
            dir_ids = set(BAILIAN_FREE_MODELS)
            for mid, info in BAILIAN_FREE_MODELS.items():
                models.append(_row(mid, info["name"], info["quota"], info["validity"], info["days"],
                                   info["desc"] + "（内置目录回退）", info["category"], True,
                                   mid in avail_set, info.get("usage", "")))
        # 2) /models 中存在但不在免费目录的模型（按规则自动分类）
        for mid in available:
            if mid in dir_ids:
                continue
            cat = _guess_category(mid)
            models.append(_row(mid, mid, "-", "-", 0, "其他可用模型（不在免费额度目录）",
                               cat, False, True))
        directory_ok = bool(directory)
    elif provider == "amd":
        # 实时抓取 AMD tokenfactory 官方目录（免费/限时免费/付费自动标注），失败时回退 /models 结果
        directory = fetch_amd_directory()
        dir_ids = set()
        for m in directory:
            if m["category"] not in ("text", "vision", "speech", "ocr"):
                continue
            dir_ids.add(m["id"])
            tier_name = AMD_TIER_NAMES.get(m["tier"], "未知")
            desc = m["desc"] + (f"（发布方: {m['publisher']}）" if m["publisher"] else "")
            row = _row(m["id"], m["name"], tier_name, "以控制台为准", 0,
                       desc, m["category"], m["tier"] != "paid", m["id"] in avail_set)
            row["tier"] = m["tier"]
            row["tier_name"] = tier_name
            row["vendor"] = m["publisher"]
            row["status"] = m.get("status", "")
            row["capability_label"] = m.get("capability_label", "")
            row["multimodal"] = bool(m.get("multimodal"))
            row["also_text"] = bool(m.get("also_text"))
            models.append(row)
        # /models 中存在但官方目录没有的模型（按规则自动分类）
        for mid in available:
            if mid in dir_ids:
                continue
            row = _row(mid, mid, "-", "以控制台为准", 0, "接口返回的其他模型（未在官方目录中）",
                       _guess_category(mid), False, True)
            row["tier"] = ""
            row["tier_name"] = "未知"
            models.append(row)
        directory_ok = bool(directory)
    elif provider == "longcat":
        # LongCat 官方静态目录（仅 LLM，共 2 个模型），verified 用 /models 实时校验
        for m in LONGCAT_MODELS:
            models.append(_row(m["id"], m["name"], "-", "-", 0, m["desc"], "text", True,
                               m["id"] in avail_set))
        # /models 返回但不在官方目录的模型（官方新增自动跟随）
        known = {m["id"] for m in LONGCAT_MODELS}
        for mid in available:
            if mid not in known:
                models.append(_row(mid, mid, "-", "-", 0, "接口返回的其他模型（未在官方目录中）",
                                   "text", True, True))
        directory_ok = True
    elif provider == "coarena":
        # coarena 目录 pricing 全 0 只是标价，真实免费名单按账号动态下发：
        # 已配置 Key 时用最小调用实测（命中 402 即从文案解析完整名单），未配置只标注价
        directory = fetch_coarena_directory()
        tier = probe_coarena_free_tier(directory)
        coarena_verified_at = (datetime.now().strftime("%Y-%m-%d %H:%M") if tier else None)
        for m in directory:
            ctx = f"{m['context'] // 1000}K" if m["context"] else "-"
            desc = m["desc"] or f"{m['vendor']} · 上下文 {ctx}"
            if tier is None:
                is_free = bool(m["free"])
                quota = "标价免费" if m["free"] else "付费"
                free_state = "unverified"
            elif m["id"] in tier["free_ids"]:
                is_free, quota, free_state = True, "每日免费", "free"
            elif m["id"] in tier["paid_ids"] or tier["complete"]:
                is_free, quota, free_state = False, "付费", "paid"
            else:
                is_free = bool(m["free"])
                quota = "标价免费" if m["free"] else "付费"
                free_state = "unverified"
            row = _row(m["id"], m["name"], quota, "每日 00:00 UTC 重置", 0, desc, "text",
                       is_free, m["id"] in avail_set)
            row["free_state"] = free_state
            row["vision"] = m["vision"]
            row["context"] = m["context"]
            row["max_output"] = m["max_output"]
            row["vendor"] = m["vendor"]
            models.append(row)
        directory_ok = bool(directory)
    else:
        for mid in available:
            models.append(_row(mid, mid, "-", "-", 0, "", _guess_category(mid), False, True))

    # 排序：AMD 按计费层级（免费 > 限时免费 > 付费）> 当前使用 > 已验证；
    # 其他提供商：有免费额度在前（有效期长者优先）> 无额度；组内 当前使用 > 已验证
    if provider == "amd":
        _tier_order = {"free": 0, "limited_free": 1, "paid": 2, "": 3}
        models.sort(key=lambda m: (
            _tier_order.get(m.get("tier", ""), 3),  # 免费优先，付费靠后
            not m["is_current"],                    # 当前使用优先
            not m["verified"],                       # 已验证优先
        ))
    else:
        models.sort(key=lambda m: (
            not m["is_free"],            # 免费额度优先
            -m["days"],                  # 有效期长优先
            not m["is_current"],         # 当前使用优先
            not m["verified"],           # 已验证优先
            m["category"] != "text",     # 大语言模型类内靠前
        ))

    # 密钥使用概况（脱敏；额度明细无公开 API，附控制台链接）
    if provider == "amd":
        console_urls = AMD_CONSOLE_URLS
        quota_note = ("模型目录实时抓取自 AMD 官方 tokenfactory 页面（免费/限时免费/付费自动标注）。"
                      "Dedicated 专属模型（付费）需消耗自有 Credits 部署实例，精确计费以 AMD 开发者控制台为准。")
    elif provider == "longcat":
        console_urls = LONGCAT_CONSOLE_URLS
        quota_note = ("LongCat 仅提供对话（LLM）模型，目录来自官方文档；"
                      "Embedding 检索不受切换影响，始终使用阿里百炼。")
    elif provider == "coarena":
        console_urls = COARENA_CONSOLE_URLS
        quota_note = ("coarena 每日免费额度仅限官方按账号下发的一部分模型——官方目录所有模型标价均为 0，"
                      "标价不可作数；已配置 Key 时，点击「获取模型列表」会用 1 token 最小调用实测免费名单"
                      "（命中付费模型时官方 402 文案会附带完整免费名单，自动解析后标注「每日免费/付费」）。"
                      "额度每日 00:00 UTC 重置；限流 30 请求/分钟、2 并发。"
                      "OpenAI 兼容地址 https://coarena.ai/api/v1，Anthropic 兼容地址 https://coarena.ai/api。"
                      "Embedding 检索不受切换影响，始终使用阿里百炼。")
    else:
        console_urls = BAILIAN_CONSOLE_URLS
        quota_note = ("阿里云未提供基于 DashScope API Key 的额度/余额查询公开接口，"
                      "精确剩余额度与到期时间请点击控制台链接查看（需阿里云账号登录）。")
    _key_of = {"aliyun": settings.LLM_API_KEY, "amd": settings.AMD_API_KEY, "ollama": "",
               "longcat": settings.LONGCAT_API_KEY, "coarena": settings.COARENA_API_KEY}
    _base_of = {"aliyun": settings.LLM_API_BASE, "amd": settings.AMD_API_BASE,
                "ollama": settings.OLLAMA_API_BASE, "longcat": settings.LONGCAT_API_BASE,
                "coarena": settings.COARENA_API_BASE}
    _configured_of = {"aliyun": bool(settings.LLM_API_KEY), "amd": bool(settings.AMD_API_KEY),
                      "ollama": bool(settings.OLLAMA_API_BASE), "longcat": bool(settings.LONGCAT_API_KEY),
                      "coarena": bool(settings.COARENA_API_KEY)}
    key_info = {
        "provider": provider,
        "provider_name": {"aliyun": "阿里云百炼", "amd": "AMD GPU Cloud", "ollama": "本地 Ollama",
                          "longcat": "LongCat", "coarena": "coarena"}.get(provider, provider),
        "api_key_masked": _mask(_key_of.get(provider, "")),
        "api_key_configured": _configured_of.get(provider, False),
        "api_base": _base_of.get(provider, ""),
        "current_model": current_model,
        "embedding_model": settings.EMBEDDING_MODEL,
        "vision_provider": settings.VISION_PROVIDER,
        "vision_model": settings.VISION_MODEL,
        "asr_model": settings.ASR_MODEL,
        "tts_provider": settings.TTS_PROVIDER,
        "tts_model": settings.TTS_MODEL,
        "ocr_provider": settings.OCR_PROVIDER,
        "ocr_model": settings.OCR_MODEL,
        "available_count": len(available),
        "free_count": sum(1 for m in models if m["is_free"]),
        # coarena：免费名单是否已用账号 Key 实测（其余提供商无此概念，返回 null）
        "free_verified": (any(m.get("free_state") in ("free", "paid") for m in models)
                          if provider == "coarena" else None),
        # coarena 实测时刻与 402 文案解析出的免费名单（带时间戳，供前端标签展示）
        "free_verified_at": (coarena_verified_at if provider == "coarena" else None),
        "free_names": ([m["name"] for m in models if m.get("free_state") == "free"]
                       if provider == "coarena" else None),
        "console_urls": console_urls,
        "quota_note": quota_note,
        "qwen3_8_available": is_qwen3_8_available(),
        "directory_ok": bool(directory_ok) if provider in ("aliyun", "amd", "coarena") else None,
        # coarena 当日额度用量（/limits 需 Key；未配置或失败为 null）
        "limits": fetch_coarena_limits() if provider == "coarena" else None,
    }

    log_system_event("model", f"拉取 {provider} 模型列表: /models 返回 {len(available)} 个")
    return {
        "code": 200, "message": "success",
        "data": {
            "provider": provider,
            "fetch_ok": fetch_ok,
            "available_count": len(available),
            "current_model": current_model,
            "categories": MODEL_CATEGORIES,
            "models": models,
            "key_info": key_info,
        },
    }


@router.get("/bailian/quota")
async def bailian_account_quota(current: User = Depends(get_current_user)):
    """
    百炼账号免费额度（静态内置快照，2026-10-02 从控制台同步）

    控制台「剩余量/过期时间/状态」为账号级登录态数据、无公开 API，
    按需求改为静态内置（app/core/bailian_quota_data.py）；
    额度变动时更新该文件即可。模型目录本身仍实时获取（官方计费文档）。
    """
    data = get_bailian_account_quota()
    return {"code": 200, "message": "success", "data": {"ok": True, **data}}


@router.get("/model-status")
async def model_status(current: User = Depends(get_current_user)):
    """模型状态总览 — 每类模型当前用哪个提供商/模型、是否配置完整、调用链路是什么

    不发起真实探测请求（避免页面加载被慢端点拖住），基于配置文件与熔断器内存态推导：
    - models: 7 类能力（对话 / 向量 / 精排 / 视觉 / 语音识别 / 语音合成 / 文档识别）
    - providers: 四个提供商的配置状态与当前激活项
    - breakers: LLM 降级链熔断器实时状态（连续失败 ≥3 次熔断 60s）
    """
    from app.core.llm_invoker import breaker_status

    provider_labels = {
        "aliyun": "阿里百炼",
        "amd": "AMD GPU Cloud",
        "ollama": "本地 Ollama",
        "longcat": "LongCat",
        "coarena": "coarena",
        "local": "本地引擎",
    }

    def _provider_model(p: str) -> str:
        return {
            "amd": settings.AMD_MODEL,
            "ollama": settings.OLLAMA_MODEL,
            "longcat": settings.LONGCAT_MODEL,
            "coarena": settings.COARENA_MODEL,
        }.get(p, settings.LLM_MODEL)

    def _row(key: str, label: str, description: str, usage: str, provider: str,
             model: str, configured: bool, enabled: bool = True, chain: str = ""):
        return {
            "key": key,
            "label": label,
            "description": description,
            "usage": usage,
            "provider": provider,
            "provider_label": provider_labels.get(provider, provider),
            "model": model or "",
            "configured": bool(configured),
            "enabled": bool(enabled) and bool(configured),
            "chain": chain,
        }

    active = settings.ACTIVE_LLM_PROVIDER or "aliyun"

    # AMD 视觉模型为多模态（VLM）：与对话模型同款时，它同时承担文本生成与图片识别；
    # 在模型状态行内明确标注，避免管理端误以为"视觉模型不能当对话模型用"
    _amd_vlm_as_llm = (
        active == "amd"
        and settings.VISION_PROVIDER == "amd"
        and bool(settings.AMD_MODEL)
        and settings.AMD_MODEL == settings.VISION_MODEL
    )
    llm_desc = "Agent 流水线与报告撰写的主模型"
    if _amd_vlm_as_llm:
        llm_desc += "（多模态 VLM，同时承担火情图片识别）"
    vision_desc = "火情图片/卫星图理解与描述"
    if settings.VISION_PROVIDER == "amd":
        vision_desc += "（多模态，可兼作对话模型）"
    providers = [
        {"key": "aliyun", "label": provider_labels["aliyun"],
         "configured": bool(settings.LLM_API_KEY), "active": active == "aliyun",
         "base_url": settings.LLM_API_BASE or "", "model": settings.LLM_MODEL},
        {"key": "amd", "label": provider_labels["amd"],
         "configured": bool(settings.AMD_API_KEY), "active": active == "amd",
         "base_url": settings.AMD_API_BASE or "", "model": settings.AMD_MODEL},
        {"key": "ollama", "label": provider_labels["ollama"],
         "configured": bool(settings.OLLAMA_API_BASE), "active": active == "ollama",
         "base_url": settings.OLLAMA_API_BASE or "", "model": settings.OLLAMA_MODEL},
        {"key": "longcat", "label": provider_labels["longcat"],
         "configured": bool(settings.LONGCAT_API_KEY), "active": active == "longcat",
         "base_url": settings.LONGCAT_API_BASE or "", "model": settings.LONGCAT_MODEL},
        {"key": "coarena", "label": provider_labels["coarena"],
         "configured": bool(settings.COARENA_API_KEY), "active": active == "coarena",
         "base_url": settings.COARENA_API_BASE or "", "model": settings.COARENA_MODEL},
    ]

    models = [
        _row("llm", "对话 / 报告生成", llm_desc,
             "任务拆解、反思重试、报告生成、质量评审", active,
             _provider_model(active),
             {"aliyun": bool(settings.LLM_API_KEY), "amd": bool(settings.AMD_API_KEY),
              "ollama": bool(settings.OLLAMA_API_BASE),
              "longcat": bool(settings.LONGCAT_API_KEY),
              "coarena": bool(settings.COARENA_API_KEY)}.get(active, False),
             chain="激活 Provider 优先，失败按 阿里百炼/AMD/Ollama/LongCat/coarena 顺序降级"),
        _row("embedding", "向量模型", "知识库文档切片向量化与检索",
             "知识库入库、RAG 语义检索", "aliyun", settings.EMBEDDING_MODEL,
             bool(settings.LLM_API_KEY)),
        _row("rerank", "检索精排", "对向量召回结果做相关性精排（失败回退 RRF 融合）",
             "知识库检索结果重排", "aliyun", settings.RERANK_MODEL,
             settings.RERANK_ENABLED and bool(settings.LLM_API_KEY),
             enabled=settings.RERANK_ENABLED, chain="Rerank → RRF 融合原序"),
        _row("vision", "视觉理解", vision_desc,
             "图片问询、火情影像识别", settings.VISION_PROVIDER, settings.VISION_MODEL,
             (bool(settings.AMD_API_KEY) if settings.VISION_PROVIDER == "amd"
              else bool(settings.LLM_API_KEY))),
        _row("asr", "语音识别", "语音输入转文本（固定走百炼）",
             "Agent 中心语音输入、智能查询语音", "aliyun", settings.ASR_MODEL,
             bool(settings.LLM_API_KEY)),
        _row("tts", "语音合成", "报告/结论语音播报（AMD OmniVoice 兜底）",
             "报告播报、结论朗读", settings.TTS_PROVIDER, settings.TTS_MODEL,
             (bool(settings.AMD_API_KEY) if settings.TTS_PROVIDER == "amd"
              else bool(settings.LLM_API_KEY or settings.AMD_API_KEY)),
             chain="百炼 → AMD OmniVoice"),
        _row("ocr", "文档识别", "PDF/扫描件识别为 Markdown（GB/T 标准文档）",
             "知识库文档入库", settings.OCR_PROVIDER, settings.OCR_MODEL,
             bool(settings.AMD_API_KEY) if settings.OCR_PROVIDER == "amd" else True,
             chain="PaddleOCR → AMD MinerU → 本地 RapidOCR"),
    ]

    return {
        "code": 200,
        "message": "success",
        "data": {
            "active_provider": active,
            "active_provider_label": provider_labels.get(active, active),
            "active_model": _provider_model(active),
            "models": models,
            "providers": providers,
            "breakers": breaker_status(),
            "note": "AMD GPU Cloud 为默认底座；任一提供商连续失败 3 次进入 60s 熔断，"
                    "自动切换降级链（阿里百炼 → AMD → Ollama → LongCat → coarena → 模板兜底）。",
        },
    }


@router.get("/status")
async def system_status(current: User = Depends(get_current_user)):
    """系统运行状态总览"""
    db_ok = False
    try:
        from sqlalchemy import text
        from app.core.database import engine
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    from app.core.llm import llm_available
    active_model = {
        "amd": settings.AMD_MODEL,
        "ollama": settings.OLLAMA_MODEL,
        "longcat": settings.LONGCAT_MODEL,
        "coarena": settings.COARENA_MODEL,
    }.get(settings.ACTIVE_LLM_PROVIDER, settings.LLM_MODEL)
    return {
        "code": 200,
        "message": "success",
        "data": {
            "version": settings.VERSION,
            "project": settings.PROJECT_NAME,
            "database": "connected" if db_ok else "disconnected",
            "llm_available": llm_available(),
            "llm_model": active_model,
            "llm_provider": settings.ACTIVE_LLM_PROVIDER,
            "embedding_model": settings.EMBEDDING_MODEL,
            "agents": [
                {"name": "Orchestrator", "framework": "LangGraph", "status": "ready"},
                {"name": "DataAgent", "framework": "LangChain Tool", "status": "ready"},
                {"name": "GisAgent", "framework": "Shapely/GeoPandas", "status": "ready"},
                {"name": "RagAgent", "framework": "LangChain RAG", "status": "ready"},
                {"name": "ReportAgent", "framework": "LangChain LLM", "status": "ready"},
                {"name": "Reviewer", "framework": "LLM Review", "status": "ready"},
            ],
        },
    }


@router.get("/logs")
async def system_logs(limit: int = 100, current: User = Depends(get_current_user)):
    """获取系统日志"""
    _SYSTEM_LOGS.insert(0, {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "level": "INFO",
        "source": "system",
        "message": "日志接口被访问",
    })
    logs = _SYSTEM_LOGS[:limit]
    return {"code": 200, "message": "success", "data": logs}


# ====== 用户权限管理（仅管理员） ======

@router.get("/users")
async def list_users(
    current: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """获取用户列表（仅管理员）"""
    users = db.query(User).order_by(User.id).all()
    return {
        "code": 200,
        "message": "success",
        "data": [
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "role": u.role,
                "created_at": u.created_at.strftime("%Y-%m-%d %H:%M:%S") if u.created_at else "",
            }
            for u in users
        ],
    }


@router.put("/users/{user_id}/role")
async def update_user_role(
    user_id: int,
    req: RoleUpdate,
    current: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """修改用户角色（仅管理员；不能修改自己的角色）"""
    if req.role not in ("user", "admin"):
        raise HTTPException(status_code=400, detail="角色只能是 user 或 admin")
    if user_id == current.id:
        raise HTTPException(status_code=400, detail="不能修改自己的角色")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    user.role = req.role
    db.commit()
    log_system_event("admin", f"用户 {user.username} 角色已变更为 {req.role}（操作人: {current.username}）")
    return {"code": 200, "message": "success", "data": {"id": user.id, "role": user.role}}


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: int,
    current: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """删除用户（仅管理员；不能删除自己）

    users 被 5 张业务表外键引用且库中未设 ON DELETE 级联，直接删用户会被
    PostgreSQL 拒绝（500）。这里按「删账号 = 一并清理个人数据」处理：先删任务
    （含步骤）、报告、查询/问答历史、识别记录与知识库文档，最后删用户；
    文件删除放在事务提交之后，提交失败不会先丢文件。
    """
    if user_id == current.id:
        raise HTTPException(status_code=400, detail="不能删除自己的账号")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    active = (
        db.query(AgentTask.id)
        .filter(
            AgentTask.user_id == user_id,
            AgentTask.status.in_(("pending", "running", "awaiting_approval")),
        )
        .first()
    )
    if active:
        raise HTTPException(status_code=400, detail="该用户有进行中的任务，请先取消任务后再删除")

    username = user.username
    files = []

    vision_rows = db.query(VisionHistory).filter(VisionHistory.user_id == user_id).all()
    files += [Path(VISION_UPLOAD_DIR) / r.image_path for r in vision_rows if r.image_path]
    for r in vision_rows:
        db.delete(r)

    docs = db.query(KbDocument).filter(KbDocument.user_id == user_id).all()
    files += [Path(d.source_path) for d in docs if d.source_path]
    for d in docs:
        db.delete(d)  # 分片由 relationship 级联删除

    db.query(QueryHistory).filter(QueryHistory.user_id == user_id).delete(synchronize_session=False)
    db.query(RagHistory).filter(RagHistory.user_id == user_id).delete(synchronize_session=False)

    task_ids = [tid for (tid,) in db.query(AgentTask.id).filter(AgentTask.user_id == user_id).all()]
    if task_ids:
        db.query(AgentTaskStep).filter(AgentTaskStep.task_id.in_(task_ids)).delete(synchronize_session=False)
        db.query(AgentTask).filter(AgentTask.id.in_(task_ids)).delete(synchronize_session=False)
    report_count = (
        db.query(AnalysisReport)
        .filter(AnalysisReport.user_id == user_id)
        .delete(synchronize_session=False)
    )

    db.delete(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="该用户仍有关联数据，删除失败")

    for path in files:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
    delete_user_preferences(user_id)
    log_system_event(
        "admin",
        f"用户 {username} 已被删除（清理任务 {len(task_ids)} / 报告 {report_count} / "
        f"文档 {len(docs)}；操作人: {current.username}）",
    )
    return {"code": 200, "message": "success", "data": {"id": user_id}}