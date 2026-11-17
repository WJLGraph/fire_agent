"""思考过程（reasoning）通道回归测试：流式与非流式都必须能拿到 think，且不联网。

背景：langchain-openai 构造消息对象时会丢弃非标 delta.reasoning / reasoning_content，
所有 OpenAI 兼容 Provider（AMD、coarena、longcat、ollama、aliyun）都要走原生 SDK 通道，
否则前端「深度思考」面板整段为空。
"""
import sys
import types

import pytest

from app.core import llm_invoker as inv


class _Msg:
    def __init__(self, content, extra):
        self.content = content
        self.model_extra = extra


class _Choice:
    def __init__(self, message):
        self.message = message


class _Usage:
    prompt_tokens = 11
    completion_tokens = 7
    total_tokens = 18


class _Resp:
    def __init__(self, message):
        self.choices = [_Choice(message)]
        self.usage = _Usage()


class _FakeCompletions:
    def __init__(self, message):
        self._message = message
        self.body = None

    def create(self, **kwargs):
        self.body = kwargs
        return _Resp(self._message)


class _FakeClient:
    def __init__(self, message):
        self.chat = types.SimpleNamespace(completions=_FakeCompletions(message))


@pytest.mark.parametrize("field", ["reasoning", "reasoning_content", "thinking"])
def test_invoke_raw_extracts_reasoning_field_spellings(field):
    ep = {"api_key": "k", "base_url": "https://x/v1", "model": "m"}
    client = _FakeClient(_Msg("正文", {field: "推理：先看数据"}))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(inv, "_raw_client", lambda _ep: client)
        text, reasoning, usage = inv._invoke_openai_raw("coarena", "问题", {}, ep)
    assert text == "正文"
    assert reasoning == "推理：先看数据"
    assert usage == {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18}


def test_request_body_amd_switches():
    ep = {"api_key": "k", "base_url": "b", "model": "m"}
    body = inv._request_body(
        "amd", "p", {"temperature": 0.4, "max_tokens": 4800,
                     "enable_thinking": False, "reasoning_effort": "low"}, ep, stream=True)
    assert body["stream"] is True
    assert body["temperature"] == 0.4 and body["max_tokens"] == 4800
    assert body["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False},
                                  "reasoning_effort": "low"}


def test_request_body_coarena_sends_no_private_params():
    ep = {"api_key": "k", "base_url": "b", "model": "deepseek-v4-1-flash-1017"}
    body = inv._request_body("coarena", "p", {"reasoning_effort": "low"}, ep, stream=False)
    assert "extra_body" not in body
    assert body["temperature"] == 0.1 and body["max_tokens"] == 2048  # 与 ChatOpenAI 默认一致


def test_invoke_llm_returns_reasoning(monkeypatch):
    """非流式主链路：invoke_llm 必须把 reasoning 带回给调用方（RAG 兜底靠它显示思考）"""
    monkeypatch.setattr(inv.settings, "ACTIVE_LLM_PROVIDER", "coarena")
    monkeypatch.setattr(inv, "_provider_chain", lambda: ["coarena"])
    monkeypatch.setattr(inv, "_build_llm", lambda provider, **kw: object())
    monkeypatch.setattr(inv, "_breaker", lambda p: inv._Breaker())
    ep = {"api_key": "k", "base_url": "b", "model": "deepseek-v4-1-flash-1017"}
    monkeypatch.setattr("app.core.llm.openai_compat_endpoint", lambda p, m=None, **kw: ep)
    monkeypatch.setattr(inv, "_invoke_openai_raw",
                        lambda provider, prompt, kwargs, _ep: ("正文", "中文思考", {"total_tokens": 3}))
    res = inv.invoke_llm("问题", temperature=0.1)
    assert res is not None
    assert res.text == "正文"
    assert res.reasoning == "中文思考"
    assert res.provider == "coarena" and res.degraded is False


def test_invoke_llm_langchain_fallback_keeps_reasoning(monkeypatch):
    """端点形态特殊拿不到 ep 时仍走 LangChain，reasoning 从 additional_kwargs 兜住"""
    monkeypatch.setattr(inv.settings, "ACTIVE_LLM_PROVIDER", "coarena")
    monkeypatch.setattr(inv, "_provider_chain", lambda: ["coarena"])

    class _LLM:
        def invoke(self, _prompt):
            return types.SimpleNamespace(
                content="正文",
                additional_kwargs={"reasoning": "旧版通道思考"},
                response_metadata={},
            )

    monkeypatch.setattr(inv, "_build_llm", lambda provider, **kw: _LLM())
    monkeypatch.setattr(inv, "_breaker", lambda p: inv._Breaker())
    monkeypatch.setattr("app.core.llm.openai_compat_endpoint", lambda p, m=None, **kw: None)
    res = inv.invoke_llm("问题")
    assert res.text == "正文"
    assert res.reasoning == "旧版通道思考"


def test_stream_llm_emits_think_from_raw_channel(monkeypatch):
    """流式主链路：原生通道事件要原样产出 think/delta/meta（coarena/AMD 思考显示的前提）"""
    monkeypatch.setattr(inv.settings, "ACTIVE_LLM_PROVIDER", "coarena")
    monkeypatch.setattr(inv, "_provider_chain", lambda: ["coarena"])
    monkeypatch.setattr(inv, "_build_llm", lambda provider, **kw: object())
    monkeypatch.setattr(inv, "_breaker", lambda p: inv._Breaker())
    ep = {"api_key": "k", "base_url": "b", "model": "deepseek-v4-1-flash-1017"}
    monkeypatch.setattr("app.core.llm.openai_compat_endpoint", lambda p, m=None, **kw: ep)
    events = [{"type": "think", "text": "先看等级口径"},
              {"type": "delta", "text": "共五级"}]
    monkeypatch.setattr(inv, "_stream_openai_raw",
                        lambda provider, prompt, kwargs, _ep: iter(events))
    out = list(inv.stream_llm("问题", reasoning_effort="low"))
    assert [e["type"] for e in out] == ["think", "delta", "meta"]
    assert out[0]["text"] == "先看等级口径"
    assert out[-1]["provider"] == "coarena"
    assert out[-1]["model"] == "deepseek-v4-1-flash-1017"
