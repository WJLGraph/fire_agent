# 焰哨 · 森林火险多智能体分析与预警平台（前端）

> 版本 1.0.1 · 更新时间 2026-11-17 · 本文档由当前仓库代码逐文件核对撰写；逐模块实现拆解见 [整体实现.md](整体实现.md)，后端对接见 [fire_agent_back](../fire_agent_back/README.md)

焰哨前端是基于 **Vue 3 + Vite** 的工程化单页应用，为「云南省森林火险智能分析与预警平台」提供全部可视化与交互能力：**OpenLayers 2D 作战地图 + Three.js 3D 地形**、自然语言智能查询、RAG 知识库流式问答、**多智能体协作（SSE 流式 + HITL 人工审批）**、报告中心、系统管理，以及一个 **GSAP + WebGL 驱动的公开介绍站**。所有网络请求走唯一出口 `src/api/http.js`，JWT 只进请求头不进 URL。

[![Vue](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![Vite](https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white)](https://vite.dev/)
[![Element Plus](https://img.shields.io/badge/Element_Plus-2.9-409EFF)](https://element-plus.org/)
[![OpenLayers](https://img.shields.io/badge/OpenLayers-10-1C3C55)](https://openlayers.org/)
[![Three.js](https://img.shields.io/badge/Three.js-0.186-000000?logo=threedotjs&logoColor=white)](https://threejs.org/)
[![ECharts](https://img.shields.io/badge/ECharts-5.6-AA344D?logo=apacheecharts&logoColor=white)](https://echarts.apache.org/)

![总体效果](README.assets/01总体效果.png)

---

## 目录

- [功能页面总览](#功能页面总览)
- [总体架构](#总体架构)
- [技术栈](#技术栈)
- [目录结构](#目录结构)
- [快速开始](#快速开始)
- [路由与权限](#路由与权限)
- [网络层与认证（http.js）](#网络层与认证httpjs)
- [Agent 协作中心（SSE 流式 + HITL 审批）](#agent-协作中心sse-流式--hitl-审批)
- [知识库 RAG 问答](#知识库-rag-问答)
- [作战大屏与地图](#作战大屏与地图)
- [智能查询](#智能查询)
- [专题图表](#专题图表)
- [报告中心](#报告中心)
- [系统管理](#系统管理)
- [五级火险口径（全站唯一事实源）](#五级火险口径全站唯一事实源)
- [公开介绍站（/welcome）](#公开介绍站welcome)
- [主题与动效纪律](#主题与动效纪律)
- [部署](#部署)
- [相关文档](#相关文档)

---

## 功能页面总览

| 路由 | 页面 | 能力（实现入口） |
| --- | --- | --- |
| `/welcome` + features/workflow/technology/about | 公开介绍站（免登录） | Hero WebGL 场景、滚动叙事、七环节流水线点亮、技术栈口径页（`src/views/welcome/` + `usePubMotion`） |
| `/login` | 登录 / 注册 | 双 tab、`?redirect=` 回跳、提交重入保护（`views/login/index.vue` + `stores/auth.js`） |
| `/dashboard` | 作战大屏 | 统计卡（16 州市 / 5411 历史火点 / 6 协作智能体 / DB·模型状态灯）、2D/3D 地图切换、火情视觉识别、TTS 语音播报、预警列表（`views/dashboard/`，9 个子组件） |
| `/smart-query` | 智能查询 | 自然语言 → 解析说明 + 表格 + 图表 + 地图联动 + 查询历史复用（`views/smart-query/`，6 个子组件） |
| `/knowledge-base` | RAG 知识库 | 文档上传与向量化状态、检索测试、SSE 流式问答（含引用角标与任务进程抽屉）（`views/knowledge-base/`，8 个子组件） |
| `/agent-center` | Agent 协作中心 | 任务创建、八节点步骤时间线、思考流面板、报告增量渲染、HITL 审批三动作、历史回放（`views/agent-center/`，8 个子组件） |
| `/report-center` | 报告中心 | 列表/详情/导出 md·html/删除（`views/report-center/`） |
| `/profile` | 个人中心 | 资料与改密、主题与动效偏好（`views/profile/index.vue`） |
| `/chart/*` | 专题图表 ×4 | 历史火点频次/等级、预测占比/区域分布，全屏放大（`views/chart/` + `useRiskAnalytics`） |
| `/admin` | 系统管理（仅管理员） | 体检总览、模型管理（五供应商子页）、Agent、数据源、日志、用户管理（`views/admin/`，12 个文件） |

## 总体架构

前端自身分五层：**入口装配 → 路由守卫 → 网络层（唯一出口）→ 状态层（Pinia + 模块级单例）→ 视图层（页面/组件）**。跨页面的流式状态不放进组件（路由卸载即销毁），而是放进**模块级单例**（`useAgentStreamState` / `useKbQa`），登出时统一清零防串号。

```mermaid
flowchart TB
    subgraph ENTRY["入口装配"]
        HTML["index.html<br/>CDN: ol 兼容构建 / FileSaver / iconfont<br/>meta referrer: no-referrer"] --> MAIN["main.js<br/>主题预应用 → Pinia/Router/ElementPlus(zhCn)<br/>样式按序加载 → 挂载 → 点击反馈"]
    end

    MAIN --> ROUTER["router/index.js<br/>12 条路由 · 守卫 · 公开页 View Transitions"]

    subgraph NET["网络层 · 唯一出口"]
        HTTP["api/http.js<br/>authFetch: Bearer 注入 / X-Token-Refresh 续期<br/>401 登出 · Raw 变体 · XHR 上传进度 · postStream"]
        APIS["api/* 9 模块<br/>auth/dashboard/query/rag/agent/report/vision/admin"]
        HTTP --- APIS
    end

    ROUTER --> VIEWS

    subgraph STATE["状态层"]
        AUTH["stores/auth<br/>token/user 持久化 · 登出清单例"]
        THEME["stores/theme<br/>亮暗主题 data-theme"]
        AGS["useAgentStreamState<br/>模块级单例: 报告/思考/轮次缓冲"]
        KBQ["useKbQa<br/>模块级单例: 问答流 + 任务进程"]
        TS["useTaskStream<br/>SSE 订阅 + 180ms 批量 flush"]
    end

    subgraph VIEWS["视图层"]
        DASH["dashboard<br/>Map2D/Map3D · 火情识别 · 预警"]
        AGENT["agent-center<br/>时间线/思考流/审批面板"]
        OTHER["smart-query / knowledge-base /<br/>report-center / admin / chart / welcome"]
    end

    APIS --> BE["后端 FastAPI :8000<br/>HTTP + SSE"]

    AUTH --> AGS
    AUTH --> KBQ
    TS --> AGS
    DASH --> OTHER
```

## 技术栈

| 类别 | 选型（口径 = package.json） |
| --- | --- |
| 框架 | Vue `^3.5.13` + Vue Router `^4.5.0` + Pinia `^3.0.1` |
| 构建 | Vite `^6.1.0` + @vitejs/plugin-vue；unplugin-auto-import / unplugin-vue-components（ElementPlusResolver） |
| UI | Element Plus `^2.9.6`（main.js 全局注册 + 中文语言包 zhCn） |
| 图表 | ECharts `^5.6.0` |
| 地图 | OpenLayers `ol ^10.4.0` + `@turf/turf ^7.2.0`（空间计算）+ `webgl-heatmap ^0.2.3`（热力） |
| 3D | Three.js `^0.186.1`（仅动态 `import('three')`，3D 地形与公开站 WebGL） |
| 动效 | GSAP `^3.15.0` + Lenis `^1.3.27`（平滑滚动，仅公开站） |
| 工具 | file-saver `^2.0.5`、moment `^2.30.1`、sass-embedded |
| 质量 | ESLint 9 + eslint-plugin-vue + oxlint + npm-run-all2 |

## 目录结构

```text
fire_agent_front/
├── index.html                  # 入口：CDN(ol 兼容构建/FileSaver/iconfont) + no-referrer
├── vite.config.js              # base './'；/api 与 /tianditu 开发代理(剔 Referer)
├── nginx.conf                  # 生产：/api 反代(SSE 关缓冲) + /tianditu 瓦片代理 + SPA 回退
├── Dockerfile                  # node:20 构建 → nginx:alpine 托管 + healthcheck
├── src/
│   ├── main.js                 # 装配：主题预应用 → 插件注册 → 样式按序 → 挂载 → 点击反馈
│   ├── router/                 # index.js 路由表+守卫；navItems.js 导航清单
│   ├── api/                    # http.js 唯一出口 + 8 业务模块（auth/dashboard/query/
│   │                           #   rag/agent/report/vision/admin）
│   ├── stores/                 # auth(token 持久化/续期/登出清单例)、theme
│   ├── composables/            # 11 个：useTaskStream / useAgentStreamState / useKbQa /
│   │                           #   useMotionPreference / usePubMotion / useCountUp /
│   │                           #   useRequest / useResizeObserver / useReveal /
│   │                           #   useRiskAnalytics / useThemeTokens
│   ├── utils/                  # 19 个：riskLevel(五级口径) / markdown(手写渲染) /
│   │                           #   thinkText(思考轮次合并) / themeTokens / llmProviders /
│   │                           #   speech / cityCenter / map3d* / parseGeoData / draw…
│   ├── components/
│   │   ├── base/               # AppPanel/AppEmpty/AppSegmentedControl 等 8 个通用件
│   │   ├── map/                # Map2D(OpenLayers 全功能) / Map3D(Three.js 地形)
│   │   ├── chart/              # EChart 封装 + ChartFullscreenDialog
│   │   ├── agent-center/       # AgentThinkPanel 思考流面板
│   │   ├── common/             # MarkdownView / SpeakButton / VoiceInputButton / HistoryPanel
│   │   └── welcome/            # PubPage/PubHeader/PubFooter/PubPager + HeroGL/TerrainGL/
│   │                           #   AgentNetGL/FlowField + DigitRoll/QtCursor/yunnanGeo
│   ├── views/                  # welcome(5) / login / dashboard / smart-query /
│   │                           #   knowledge-base / agent-center / report-center /
│   │                           #   profile / admin(12 文件) / chart(4)
│   ├── style/                  # theme-v2(令牌) / qt / gis-theme / markdown /
│   │                           #   ui-polish / click-feedback / common
│   └── assets/                 # Yunnan_fire.json / Yunnan_border.json /
│                               #   predict_2025_2026_*.json / GTWR_Predicted_Risk_2025_2026.csv /
│                               #   yunnan_terrain_normal.png
├── README.assets/              # 演示截图与动图（本文引用）
├── docs/                       # 设计文档与毕业论文分册
└── specs/                      # 公开站审计 spec 存档
```

## 快速开始

```bash
# 前置：Node 20+；后端已在 127.0.0.1:8000 运行（见后端仓库 README）
npm install

npm run dev        # http://localhost:5173（/api 代理到 localhost:8000）
npm run build      # 产物 dist/（base './'，可静态托管）
npm run preview    # 本地预览构建产物

npm run lint       # oxlint(correctness) + eslint 全量检查
```

内置账号由后端种子管理员提供（`admin`，口令见后端 `ADMIN_INIT_PASSWORD` 配置说明）。全站 API 地址统一相对路径 `/api`（`utils/config.js`：`VITE_API_BASE || '/api'`），开发靠 Vite 代理、生产靠 Nginx 反代，仅前后端分离跨域名时才改 `.env.production`；`.env*` 不在文档展示。

## 路由与权限

```mermaid
flowchart TB
    NAV["导航触发"] --> VT{"/welcome ↔ /welcome 子页?<br/>(beforeResolve)"}
    VT -->|"是且支持 ViewTransition<br/>且动效未被关闭"| VT2["startViewTransition<br/>旧页淡出上移 + 新页 clip-path 展开<br/>PAGE_ORDER 定方向 + 页码横幅"]
    VT -->|"否"| GUARD["beforeEach 守卫"]
    VT2 --> GUARD
    GUARD --> PUB{"meta.public?<br/>(/welcome* /login)"}
    PUB -->|"是"| NEXT["放行"]
    PUB -->|"否"| LOGIN{"auth.isLoggedIn?"}
    LOGIN -->|"无 token 或状态不可读"| REDIR["跳 /login?redirect=原路径"]
    LOGIN -->|"已登录"| ADMIN{"requiresAdmin<br/>且 role≠admin?"}
    ADMIN -->|"是"| WARN["提示后回 /dashboard"]
    ADMIN -->|"否"| NEXT
```

- 全部页面组件懒加载 `import()`，配合 Vite 自动分包。
- `/welcome` 五页间转场由 `router.beforeResolve` 驱动（`PAGE_ORDER` 序号定前进/后退方向，`qt.css` 消费 `html[data-vt-dir]`）；点击带 `data-no-vt` 的元素（Hero CTA 等）在 `pointerdown` 捕获阶段打标记跳过转场。

## 网络层与认证（http.js）

[src/api/http.js](src/api/http.js) 是**全站唯一网络出口**。Agent 与 RAG 的 SSE 也走 fetch reader（`postStream` / `openTaskStream`），鉴权统一在 `Authorization` 头——**JWT 不进 URL，不落 Nginx 访问日志**。

```mermaid
sequenceDiagram
    participant C as 调用方(api/* 模块)
    participant H as authFetch
    participant B as 后端
    participant A as auth store

    C->>H: get/post/put/del/*Raw/postStream
    H->>H: Headers 注入 Bearer token
    H->>B: fetch(url)
    alt 401（token 失效）
        B-->>H: 401
        H->>A: logout()（清单例流状态）
        H->>H: 跳 /login?redirect=当前页
        H-->>C: throw 登录已过期
    else 正常响应
        B-->>H: 200 + 可能有 X-Token-Refresh
        H->>H: consumeRefreshedToken：<br/>距上次「真实活动」≤10min 才收下续期票
        H->>A: setToken(新 token) 静默落盘
        H-->>C: Response / 信封 {code,message,data}
    end
```

关键实现点：

| 机制 | 细节 |
| --- | --- |
| 真实活动判定 | 只有 `pointerdown/keydown/wheel/visibilitychange` 四类事件刷新 `lastActivityAt`；页面里 10s 级定时轮询**不算**——否则挂后台的标签页靠轮询把「15h 空闲过期」变成永不过期。距上次真实活动 >10 分钟（`IDLE_RENEW_LIMIT_MS`）就不再吸收续期票，让会话自然过期 |
| 信封契约 | `parseJson`：`res.ok` 且 `code===200` 才返回；否则抛 `detail/message`。需要判 HTTP 状态码（404/403）或拿二进制的调用用 `*Raw` 变体自行处理 |
| 查询串 | `buildQuery` 跳过 `undefined/null/空串`；`withQuery` 拼接 |
| 上传进度 | fetch 不暴露上传进度 → `postFormWithProgress` 用 XHR：`onProgress(loaded,total)` 回调 + 同套 401/续期处理（知识库文档大文件上传用） |
| 401 兜底 | 走 `logout()`（仅清本地）而非 `logoutRemote()`——那时 token 已失效，不应再打后端 |

## Agent 协作中心（SSE 流式 + HITL 审批）

![多Agent写作](README.assets/31多Agent写作.gif)

最复杂页面：`views/agent-center/index.vue` + 7 个子组件，状态核心是 `useTaskStream`（SSE 订阅）+ `useAgentStreamState`（**模块级单例**，跨路由存活）。后端八节点流水线的每一步通过 SSE 帧实时投喂给前端：

```mermaid
flowchart TB
    CREATE["POST /agent/tasks<br/>(api/agent.js createTask)"] --> SUB["GET /agent/tasks/{id}/stream<br/>(openTaskStream: fetch + Accept: text/event-stream<br/>不用 EventSource——无法带自定义头)"]
    SUB --> LOOP["fetch reader 循环<br/>buf.split('\\n\\n') 切帧<br/>找 data: 行 JSON.parse<br/>跳过 ': ping' 心跳帧"]
    LOOP --> DISP{"payload.type 分发(handleEvent)"}

    DISP -->|"step"| S1["mergeStep 按 step 名 upsert<br/>时间线节点 running 转圈 / 完成推进<br/>generate_report running → 预点亮打字壳"]
    DISP -->|"report_think"| S2["pushThink 入非响应式缓冲"]
    DISP -->|"report_delta"| S3["pushDelta 入非响应式缓冲"]
    DISP -->|"think_reset"| S4["丢弃缓冲残余 + truncateLiveThink<br/>用服务端截断版替换该轮思考"]
    DISP -->|"report_snapshot"| S5["订阅首帧补齐：切页/断线期间<br/>已产出的正文与思考（本地更全则不动）"]
    DISP -->|"approval"| S6["用审批草稿替换流式缓冲<br/>弹 ApprovalPanel · 关闭本连接"]
    DISP -->|"report"| S7["终态全量覆盖 + 落库思考按轮次合并<br/>入历史 · 关连接 · 释放审批锁"]
    DISP -->|"error"| S8["报错 · 关连接 · syncHistoryFromApi"]

    S2 & S3 --> FLUSH["180ms 定时批量 flush 响应式写入<br/>(FLUSH_MS：逐帧写响应式大字符串会触发<br/>computed 链 O(n²) 重算，长任务整页冻结)"]
    S6 --> ACT["approve / edit / reject<br/>POST /tasks/{id}/resume<br/>提交后 approving 锁 + approvalHandled 标记<br/>吞掉迟到/重放的 approval 帧"]
    ACT --> SUB2["resume 后重新 subscribeSse<br/>同一任务不清缓冲，续跑增量接续上屏"]
    SUB2 --> LOOP
```

**三条可靠性设计**（都是真实用户反馈驱动）：

1. **切页不丢进度**：流式缓冲（报告正文/思考轮次/轮次号）存模块级单例而非组件 ref——报告生成耗时数分钟，切走再回来缓冲还在；任务 ID 有 localStorage 持久化，返回后重新订阅 SSE，`report_snapshot` 首帧补齐离开期间的增量。
2. **性能护城河**：`report_delta/think` 每秒可达数十帧，先入**非响应式**缓冲，180ms 批量 flush 一次响应式写入，避免逐帧 O(n) 重算叠加成 O(n²) 主线程长任务。
3. **思考流按任务累积全部轮次**：评审退回/驳回重写时 `streamThinkRounds` 追加新轮（第 2 轮起带小标题），终态回填用 `mergeThinkRounds` 前后缀对齐合并（`utils/thinkText.js`），同一段不会出现两遍。

审批三动作与后端语义一致：**approve** 通过定稿 / **edit** 编辑内容直接定稿 / **reject** 带反馈重写（前端回到生成态）。审批帧丢失时另有兜底：SSE 断开 → `loadTaskDetailFallback` 拉任务详情，`awaiting_approval` 照样能渲染审批卡。

## 知识库 RAG 问答

![RAG知识库](README.assets/21RAG知识库.gif)

`useKbQa` 同样是**模块级单例**：fetch 流在模块作用域里继续跑，组件卸载只断视图；回到页面时同一段响应式状态重新挂载——流式进行中继续打字，已完成的直接回显。

```mermaid
stateDiagram-v2
    [*] --> 检索中: askStream(q, top_k=5) POST /rag/ask/stream
    检索中 --> 推理中: meta 帧(检索元信息先行渲染)
    推理中 --> 深度思考中: think 帧(qwen3/DeepSeek <think> 段)
    深度思考中 --> 生成回答中: delta 帧(回答打字机)
    生成回答中 --> done: done 帧(完整结果=引用/模型/耗时)
    生成回答中 --> failed: error 帧 / 网络断
    failed --> 生成回答中: 回退非流式 POST /rag/ask 兜底
    done --> [*]
    failed --> [*]
    检索中 --> cancelled: 用户终止(AbortController)
    cancelled --> [*]
```

- **任务进程**：每次提问登记进 `kbTasks`（≤30 条，reactive 包装保证阶段变更触发徽标/抽屉重算），阶段实时推进；旧流未结束又发新问时，旧流以 `qaSeq` 序号判 stale、静默让出状态所有权（服务端照常跑完入档）。
- **僵尸看门狗**：5s 一跳的定时器把运行超 10 分钟（`WATCHDOG_MS`）的 running 任务强判超时并 abort——正常链路远小于此，防服务端极端挂死导致「进行中」永久滞留。
- **登出清理**：`resetKbQaState()` 令所有在途流 stale + abort + 清空全部缓冲，防换账号后回显上一账号问答。

## 作战大屏与地图

![热力图效果](README.assets/04热力图效果.png)

**大屏**（`views/dashboard/`）：统计带走 `GET /dashboard/summary`，数字用 `useCountUp`（数值 ref → gsap 补间 proxy → `fmtStat` 渲染）三段式，异常字段兜底 0/常量；火情识别（`VisionRail`）上传图片 → 结论卡 + 历史；预警列表（`FireWarningBar`）联动地图定位；TTS 播报返回音频二进制直接播放。

![火情识别](README.assets/09火情识别.gif)
![预警信息](README.assets/13预警信息.png)

**Map2D**（OpenLayers）工具箱一览：

| 能力 | 演示 | 说明 |
| --- | --- | --- |
| 五级火点分级渲染 | ![历史火点等级](README.assets/00-1历史火点等级.gif) | `setPointStyle.js` 按 `riskLevel.js` 口径取色 |
| 热力图 | ![热力图](README.assets/04热力图效果.png) | webgl-heatmap 叠加层 |
| 测量距离/面积 | ![测量距离](README.assets/05测量距离.png) | turf 空间计算 |
| 画笔工具 | ![画笔](README.assets/06画笔工具.png) | `draw.js` 交互绘制 |
| 图层管理 / 筛选 | ![图层](README.assets/07图层管理.png) ![筛选](README.assets/10筛选特定火点.png) | 多源图层开关 + 属性筛选 |
| 定位云南 / 火点详情 | ![定位](README.assets/08定位到云南那.gif) ![详情](README.assets/11火点详情.png) | `cityCenter.js` 16 州市中心坐标 |
| 截图下载 | ![下载地图](README.assets/09下载地图.png) | canvas 导出 + FileSaver |
| 2D/3D 切换 | ![切换](README.assets/14切换.png) | Map3D 为 Three.js 地形（高程法线贴图 + 边界立体墙 + 相机飞行） |

**天气/时间组件**（数据来自后端 MCP 高德天气链路）：![天气组件](README.assets/02天气组件.png) ![时间组件](README.assets/03时间组件.png)

## 智能查询

![智能查询](README.assets/11智能查询.gif)

输入自然语言 → `POST /query/ask` 一次拿回「解析说明 + 数据行 + 解读文本」→ `QueryParsePanel`（解析）+ `QueryResultPanel`（表格）+ EChart（自动建议图表）+ `QueryResultMap`（地图高亮定位）四区联动；`QueryHistoryRail` 复用历史（同用户同文本直接回显不发新请求）。

![时空查询](README.assets/13时空查询.png)

## 专题图表

四页 ECharts（`views/chart/` + `useRiskAnalytics` 数据加工），数据源为本地资产（`Yunnan_fire.json`、`predict_2025_2026_*.json`、GTWR CSV）与后端查询；`ChartFullscreenDialog` 全屏放大。

| 图表 | 演示 |
| --- | --- |
| 历史火险等级 | ![历史火点等级](README.assets/00-1历史火点等级.gif) |
| 历史火点频次 | ![历史火点频次](README.assets/00-2历史火点频次.gif) |
| 预测火险等级 | ![预测等级](README.assets/00-3预测等级.gif) |
| 预测火点占比 + 详情 | ![预测占比](README.assets/00-4预测火点占比+详情.gif) |
| 预测区域火险可视化 | ![预测区域](README.assets/00-5预测区域火险可视化.gif) |
| 图表放大 | ![图表放大](README.assets/12图表放大.png) |

## 报告中心

![报告中心](README.assets/41报告中心.gif)

分页列表 + report_type 筛选 → 详情（`utils/markdown.js` 手写 tokenizer 高亮渲染）→ 导出 md/html（blob 下载）→ 删除（确认 + 动画移除）；详情 404 用 `fetchDetailRaw` 判定而非信封码。

![删除报告](README.assets/42删除报告（修正）.png)

## 系统管理

![系统管理](README.assets/51系统管理.gif)

11 个子视图：总览体检（DB/LLM 状态）、模型管理（aliyun/amd/ollama/longcat/coarena 五子页 + 熔断器视图 + 模型目录 + 百炼配额）、Agent、数据源连接测试、日志（脱敏后）、用户管理（角色修改/删除，不可自删）。配置保存 `POST /admin/config`，密钥回显为脱敏值。

## 登录与注册

![注册登录](README.assets/61注册登录.gif)

双 tab 表单；成功 `await router.push(redirect)` 失败降级 `/dashboard`；提交重入保护防连点。

## 五级火险口径（全站唯一事实源）

[src/utils/riskLevel.js](src/utils/riskLevel.js) 是全站唯一等级事实源——canvas 读不到 CSS 变量，故颜色为静态值，与 `theme-v2.css` 的 `--fs-risk-1..5` 严格一致（改动需双向同步）：

```mermaid
flowchart LR
    subgraph 输入字段
        A["Final_Fire_Index<br/>每 20 一档"]
        B["Risk_Score<br/>每 0.2 一档"]
        C["FRP<br/>每 20 一档"]
        D["置信度兜底<br/>low→2 / nominal→3 / high→5"]
    end
    A & B & C & D --> L["Level 1-5"]
    L --> C1["1 正常 #6e9a87 松绿"]
    L --> C2["2 注意 #a8a85a 橄榄"]
    L --> C3["3 警告 #c99a3e 赭黄"]
    L --> C4["4 高度 #d2663a 火烬"]
    L --> C5["5 极度 #a8352e 氧化红"]
```

每级含 `label/desc/measure`（处置建议）与 `SUMMARY_MAP` 全省摘要文案，供地图点样式、热力、图表、预警列表、报告引用统一消费。

## 公开介绍站（/welcome）

- 五页共享 `PubPage / PubHeader / PubFooter / PubPager` 壳；`usePubMotion` 集中集成 Lenis + GSAP ScrollTrigger（scrub 线条绘制、管线逐段点亮、遮罩揭示），卸载 `ctx.revert()` 清理。
- **数据口径冻结**：16 州市、5411 历史火点、6 协作智能体、七环节流水线、六模块；技术栈口径来自 package.json / requirements.txt。
- **WebGL 契约**（HeroGL / TerrainGL / AgentNetGL / FlowField 四组件共同遵守）：

```mermaid
stateDiagram-v2
    [*] --> 惰性: 组件挂载
    惰性 --> 初始化: IntersectionObserver 进入视口<br/>动态 import('three')
    初始化 --> 渲染中: DPR≤1.5 · requestAnimationFrame
    渲染中 --> 暂停: 离开视口 / document.hidden
    暂停 --> 渲染中: 重新可见
    渲染中 --> 销毁: 组件卸载
    销毁 --> [*]: dispose 几何/材质 + loseContext 释放
    惰性 --> 静态回退: 无 WebGL / reduced-motion<br/>静态 SVG 占位
```

- Hero 单一常驻左栏内容组（文字永不淡出换位），滚动仅驱动 WebGL 相机/热场与 ≤10px 视差；六模块功能入口一律导向 `/login`，公开页不出现内部权限内容。

## 主题与动效纪律

- **令牌体系**：`theme-v2.css` 定义全部 `--fs-*` 令牌（色彩/字号/圆角/阴影/火险五级色），`data-theme` 切亮暗；组件只消费令牌不自定色值；`themeTokens.js` 运行时读取供 canvas/WebGL 用色。
- **动效三态**：`useMotionPreference`（auto 随系统 / on / off）是所有动效闸门；reduced-motion 全静态。
- **GSAP 纪律**：禁 `autoAlpha`、`from()/fromTo()`（用 `set + to`）、`overwrite`；只动 transform/opacity/filter；时长 160/300/600ms 三档。
- **数字滚轮**：内部只存数字，gsap 补间普通 proxy 对象，渲染层 `fmtStat(n, fallback)` 格式化——禁止把格式化字符串写回数值源。

## 部署

```mermaid
flowchart LR
    U["浏览器"] --> N["Nginx :8080<br/>fire-agent-frontend 容器"]
    N -->|"静态 dist/ (base './')<br/>gzip · SPA try_files 回退"| U
    N -->|"/api 反代 backend:8000<br/>proxy_buffering off (SSE 必须关缓冲)<br/>读超时 1800s"| B["后端 FastAPI"]
    N -->|"/tianditu 反代天地图<br/>剔除 Referer 防 403 · 缓存 1h"| T["天地图瓦片"]
```

- **容器**（推荐，配合后端 compose）：`Dockerfile` 多阶段——node:20-alpine 构建 → nginx:alpine 托管；内置 healthcheck；compose 中服务名 `fire-agent-frontend`，宿主端口 8080（仅 127.0.0.1 暴露）。
- **纯静态托管**：`npm run build` 后 `dist/` 可部署任意静态服务器，但需自行配置 `/api` 反代并**关闭缓冲**（SSE 依赖）。

## 相关文档

| 文档 | 内容 |
| --- | --- |
| [整体实现.md](整体实现.md) | 前端逐模块逐函数实现拆解（网络层/流式/地图/动效全套图） |
| [docs/design/frontend-refactor-plan.md](docs/design/frontend-refactor-plan.md) | 前端工程化重构方案 |
| [docs/安全加固方案.md](docs/安全加固方案.md) | 前后端安全措施现状 |
| [docs/毕业论文（主册）](docs/基于多智能体协同的森林火险智能分析与预警平台设计与实现_毕业论文.md) · [前端分册](docs/焰哨森林火险智能分析平台_毕业论文_前端分册.md) | 论文 |
| [后端仓库 README](../fire_agent_back/README.md) | API 与智能体编排 |
| [后端整体实现](../fire_agent_back/整体实现.md) | 全链路图文版 |

---

**许可**：仅限学习与课程设计使用。
