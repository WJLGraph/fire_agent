# YanShao · Forest Fire-Risk Multi-Agent Analysis & Early-Warning Platform (Frontend)

> Version 1.0.1 · Updated 2026-11-17 · Written against the current codebase; per-module deep dive see [整体实现.md](整体实现.md) (Chinese)

The YanShao frontend is an engineered **Vue 3 + Vite** SPA providing every visualization and interaction surface of the Yunnan forest fire-risk platform: **OpenLayers 2D operations map + Three.js 3D terrain**, natural-language intelligent query, RAG knowledge-base QA, **multi-agent collaboration (SSE streaming + HITL approval)**, a report center, system administration, and a **GSAP + WebGL public introduction site**. Every request flows through the single outlet `src/api/http.js` — the JWT travels only in headers, never in URLs.

[![Vue](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![Vite](https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white)](https://vite.dev/)
[![Element Plus](https://img.shields.io/badge/Element_Plus-2.9-409EFF)](https://element-plus.org/)
[![OpenLayers](https://img.shields.io/badge/OpenLayers-10-1C3C55)](https://openlayers.org/)
[![Three.js](https://img.shields.io/badge/Three.js-0.186-000000?logo=threedotjs&logoColor=white)](https://threejs.org/)
[![ECharts](https://img.shields.io/badge/ECharts-5.6-AA344D?logo=apacheecharts&logoColor=white)](https://echarts.apache.org/)

![Overall](README.assets/01总体效果.png)

---

## Table of Contents

- [Pages at a Glance](#pages-at-a-glance)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Project Layout](#project-layout)
- [Quick Start](#quick-start)
- [Routing & Guards](#routing--guards)
- [Network Layer & Auth (http.js)](#network-layer--auth-httpjs)
- [Agent Center (SSE + HITL Approval)](#agent-center-sse--hitl-approval)
- [RAG Knowledge Base QA](#rag-knowledge-base-qa)
- [Operations Dashboard & Maps](#operations-dashboard--maps)
- [Intelligent Query](#intelligent-query)
- [Analytic Charts](#analytic-charts)
- [Report Center](#report-center)
- [Administration](#administration)
- [Five-Level Fire-Risk Vocabulary (single source of truth)](#five-level-fire-risk-vocabulary-single-source-of-truth)
- [Public Site (/welcome)](#public-site-welcome)
- [Theme & Motion Discipline](#theme--motion-discipline)
- [Deployment](#deployment)
- [Related Documents](#related-documents)

---

## Pages at a Glance

| Route | Page | Capabilities (entry point) |
| --- | --- | --- |
| `/welcome` + features/workflow/technology/about | Public site (no login) | Hero WebGL scene, scroll storytelling, seven-stage pipeline lighting (`src/views/welcome/` + `usePubMotion`) |
| `/login` | Sign in / Sign up | Dual tab, `?redirect=` return, re-entry guard (`views/login/index.vue` + `stores/auth.js`) |
| `/dashboard` | Operations cockpit | Stat cards (16 cities / 5,411 historical fires / 6 agents / DB·model health), 2D/3D map switch, fire visual recognition, TTS broadcast, alert list (`views/dashboard/`, 9 sub-components) |
| `/smart-query` | Intelligent query | NL → parse note + table + chart + map highlight + reusable history (`views/smart-query/`, 6 sub-components) |
| `/knowledge-base` | RAG knowledge base | Upload & embedding status, retrieval test, SSE streamed QA with citation jumps and task-process drawer (`views/knowledge-base/`, 8 sub-components) |
| `/agent-center` | Agent collaboration center | Task creation, 8-node step timeline, thought-stream panel, report delta rendering, HITL approval (3 actions), history replay (`views/agent-center/`, 8 sub-components) |
| `/report-center` | Report center | List / detail / export md·html / delete (`views/report-center/`) |
| `/profile` | Profile | Account & password, theme and motion preferences (`views/profile/index.vue`) |
| `/chart/*` | Analytic charts ×4 | Historical frequency/level, predicted share/distribution, fullscreen zoom (`views/chart/` + `useRiskAnalytics`) |
| `/admin` | Administration (admin only) | Health overview, model management (5 provider sub-pages), agent, datasource, logs, users (`views/admin/`, 12 files) |

## Architecture

Five layers: **bootstrap → router guards → network layer (single outlet) → state (Pinia + module-level singletons) → views**. Cross-page streaming state never lives in components (route unmount would destroy it) — it lives in **module-level singletons** (`useAgentStreamState` / `useKbQa`), cleared on logout to prevent cross-account leakage.

```mermaid
flowchart TB
    subgraph ENTRY["Bootstrap"]
        HTML["index.html<br/>CDN: ol compat build / FileSaver / iconfont<br/>meta referrer: no-referrer"] --> MAIN["main.js<br/>theme pre-applied → Pinia/Router/ElementPlus(zhCn)<br/>ordered styles → mount → click feedback"]
    end

    MAIN --> ROUTER["router/index.js<br/>12 routes · guards · public-site View Transitions"]

    subgraph NET["Network layer · single outlet"]
        HTTP["api/http.js<br/>authFetch: Bearer injection / X-Token-Refresh renewal<br/>401 logout · Raw variants · XHR upload progress · postStream"]
        APIS["api/* 8 business modules<br/>auth/dashboard/query/rag/agent/report/vision/admin"]
        HTTP --- APIS
    end

    ROUTER --> VIEWS

    subgraph STATE["State"]
        AUTH["stores/auth<br/>token/user persistence · singleton reset on logout"]
        THEME["stores/theme<br/>light/dark via data-theme"]
        AGS["useAgentStreamState<br/>singleton: report/thought/round buffers"]
        KBQ["useKbQa<br/>singleton: QA stream + task process"]
        TS["useTaskStream<br/>SSE subscription + 180ms batched flush"]
    end

    subgraph VIEWS["Views"]
        DASH["dashboard<br/>Map2D/Map3D · vision · alerts"]
        AGENT["agent-center<br/>timeline / thought panel / approval"]
        OTHER["smart-query / knowledge-base /<br/>report-center / admin / chart / welcome"]
    end

    APIS --> BE["Backend FastAPI :8000<br/>HTTP + SSE"]

    AUTH --> AGS
    AUTH --> KBQ
    TS --> AGS
    DASH --> OTHER
```

## Tech Stack

| Category | Choice (per package.json) |
| --- | --- |
| Framework | Vue `^3.5.13` + Vue Router `^4.5.0` + Pinia `^3.0.1` |
| Build | Vite `^6.1.0` + @vitejs/plugin-vue; unplugin-auto-import / unplugin-vue-components (ElementPlusResolver) |
| UI | Element Plus `^2.9.6` (globally registered in main.js with zhCn locale) |
| Charts | ECharts `^5.6.0` |
| Map | OpenLayers `ol ^10.4.0` + `@turf/turf ^7.2.0` + `webgl-heatmap ^0.2.3` |
| 3D | Three.js `^0.186.1` (dynamic `import('three')` only) |
| Motion | GSAP `^3.15.0` + Lenis `^1.3.27` (public site only) |
| Utils | file-saver `^2.0.5`, moment `^2.30.1`, sass-embedded |
| Quality | ESLint 9 + eslint-plugin-vue + oxlint + npm-run-all2 |

## Project Layout

```text
fire_agent_front/
├── index.html                  # CDN (ol compat / FileSaver / iconfont) + no-referrer
├── vite.config.js              # base './'; /api and /tianditu dev proxies (Referer stripped)
├── nginx.conf                  # prod: /api proxy (SSE buffering off) + tile proxy + SPA fallback
├── Dockerfile                  # node:20 build → nginx:alpine + healthcheck
├── src/
│   ├── main.js                 # bootstrap: theme → plugins → ordered styles → mount
│   ├── router/                 # index.js routes+guards; navItems.js
│   ├── api/                    # http.js single outlet + 8 business modules
│   ├── stores/                 # auth / theme
│   ├── composables/            # 11: useTaskStream / useAgentStreamState / useKbQa /
│   │                           #   useMotionPreference / usePubMotion / useCountUp /
│   │                           #   useRequest / useResizeObserver / useReveal /
│   │                           #   useRiskAnalytics / useThemeTokens
│   ├── utils/                  # 19: riskLevel (5-level vocabulary) / markdown / thinkText /
│   │                           #   themeTokens / llmProviders / speech / cityCenter /
│   │                           #   map3d* / parseGeoData / draw ...
│   ├── components/             # base (8) / map (Map2D, Map3D) / chart / agent-center /
│   │                           #   common / welcome (Pub* + 4 WebGL + DigitRoll/QtCursor)
│   ├── views/                  # welcome(5) / login / dashboard / smart-query /
│   │                           #   knowledge-base / agent-center / report-center /
│   │                           #   profile / admin(12) / chart(4)
│   ├── style/                  # theme-v2 tokens / qt / gis-theme / markdown /
│   │                           #   ui-polish / click-feedback / common
│   └── assets/                 # Yunnan_fire.json / Yunnan_border.json /
│                               #   predict_2025_2026_*.json / GTWR csv / terrain normal map
├── README.assets/              # demo screenshots & GIFs (referenced here)
├── docs/                       # design docs & thesis volumes
└── specs/                      # public-site audit archive
```

## Quick Start

```bash
# Prerequisites: Node 20+; backend running at 127.0.0.1:8000 (see backend README)
npm install

npm run dev        # http://localhost:5173 (/api proxied to localhost:8000)
npm run build      # dist/ with base './', hostable anywhere static
npm run preview    # preview the build
npm run lint       # oxlint (correctness) + eslint
```

The built-in account comes from the backend seed admin (`admin`; password per backend `ADMIN_INIT_PASSWORD`). The API base is uniformly relative `/api` (`utils/config.js`: `VITE_API_BASE || '/api'`) — Vite proxies it in dev, Nginx in prod; only cross-domain split deploys touch `.env.production`. `.env*` contents are never shown in docs.

## Routing & Guards

```mermaid
flowchart TB
    NAV["navigation"] --> VT{"/welcome ↔ /welcome subpage?<br/>(beforeResolve)"}
    VT -->|"yes, ViewTransition supported<br/>and motion allowed"| VT2["startViewTransition<br/>old page fades up 200ms, new page<br/>clip-path expands 320ms<br/>PAGE_ORDER decides direction + page banner"]
    VT -->|"no"| GUARD["beforeEach guard"]
    VT2 --> GUARD
    GUARD --> PUB{"meta.public?<br/>(/welcome* /login)"}
    PUB -->|"yes"| NEXT["pass"]
    PUB -->|"no"| LOGIN{"auth.isLoggedIn?"}
    LOGIN -->|"no token or unreadable state"| REDIR["/login?redirect=original path"]
    LOGIN -->|"logged in"| ADMIN{"requiresAdmin<br/>and role≠admin?"}
    ADMIN -->|"yes"| WARN["warn, back to /dashboard"]
    ADMIN -->|"no"| NEXT
```

- All page components are lazy `import()`ed for automatic chunk splitting.
- Transitions between the five `/welcome` pages are driven by `router.beforeResolve` (`PAGE_ORDER` order decides forward/backward; `qt.css` consumes `html[data-vt-dir]`); elements with `data-no-vt` (hero CTAs) bypass transitions via a `pointerdown` capture-phase flag.

## Network Layer & Auth (http.js)

[src/api/http.js](src/api/http.js) is the **single network outlet**. Agent and RAG SSE streams also use fetch readers (`postStream` / `openTaskStream`) with header-based auth — **the JWT never enters URLs or Nginx access logs**.

```mermaid
sequenceDiagram
    participant C as callers (api/* modules)
    participant H as authFetch
    participant B as backend
    participant A as auth store

    C->>H: get/post/put/del/*Raw/postStream
    H->>H: inject Authorization: Bearer
    H->>B: fetch(url)
    alt 401 (token invalid)
        B-->>H: 401
        H->>A: logout() (resets stream singletons)
        H->>H: redirect /login?redirect=current
        H-->>C: throw session expired
    else ok
        B-->>H: 200 + maybe X-Token-Refresh
        H->>H: consumeRefreshedToken:<br/>only if last real user activity ≤10min
        H->>A: setToken silently persisted
        H-->>C: Response / envelope {code,message,data}
    end
```

Key mechanics:

| Mechanism | Detail |
| --- | --- |
| Real-activity detection | only `pointerdown/keydown/wheel/visibilitychange` refresh `lastActivityAt`; 10s-level polling timers **don't count** — otherwise a background tab would keep the 15h idle expiry alive forever. If idle >10min (`IDLE_RENEW_LIMIT_MS`), the renewal ticket is dropped so the session naturally expires |
| Envelope contract | `parseJson`: requires `res.ok` && `code===200`; otherwise throws `detail/message`. Calls needing HTTP status (404/403) or binary use the `*Raw` variants |
| Query strings | `buildQuery` skips `undefined/null/''`; `withQuery` appends |
| Upload progress | fetch exposes no upload progress → `postFormWithProgress` (XHR): `onProgress(loaded,total)` + same 401/renewal handling |
| 401 fallback | calls `logout()` (local-only), not `logoutRemote()` — the token is already dead; don't hit the backend again |

## Agent Center (SSE + HITL Approval)

![Multi-agent writing](README.assets/31多Agent写作.gif)

The most complex page: `views/agent-center/index.vue` + 7 sub-components, state core is `useTaskStream` (subscription) + `useAgentStreamState` (**module-level singleton**, survives route changes). Every pipeline stage arrives as an SSE frame:

```mermaid
flowchart TB
    CREATE["POST /agent/tasks<br/>(api/agent.js createTask)"] --> SUB["GET /agent/tasks/{id}/stream<br/>(openTaskStream: fetch + Accept: text/event-stream<br/>not EventSource — no custom headers possible)"]
    SUB --> LOOP["fetch reader loop<br/>buf.split('\\n\\n') frames<br/>data: line JSON.parse<br/>': ping' heartbeats skipped"]
    LOOP --> DISP{"payload.type dispatch (handleEvent)"}

    DISP -->|"step"| S1["mergeStep upsert by step name<br/>timeline running spinner / completed advance<br/>generate_report running → typing shell pre-lit"]
    DISP -->|"report_think"| S2["pushThink into non-reactive buffer"]
    DISP -->|"report_delta"| S3["pushDelta into non-reactive buffer"]
    DISP -->|"think_reset"| S4["drop buffered residue + truncateLiveThink<br/>server-truncated text replaces that round"]
    DISP -->|"report_snapshot"| S5["first frame backfill: body/thought produced<br/>while away (local kept if longer)"]
    DISP -->|"approval"| S6["approval draft replaces stream buffer<br/>ApprovalPanel opens · connection closed"]
    DISP -->|"report"| S7["terminal full overwrite + thought rounds merged<br/>history pushed · lock released"]
    DISP -->|"error"| S8["error toast · connection closed · history synced"]

    S2 & S3 --> FLUSH["180ms timer batched flush into reactive state<br/>(FLUSH_MS: per-frame writes into large reactive strings<br/>chain O(n²) recomputation — page freeze on long tasks)"]
    S6 --> ACT["approve / edit / reject<br/>POST /tasks/{id}/resume<br/>approving lock + approvalHandled flag<br/>swallows late/replayed approval frames"]
    ACT --> SUB2["re-subscribe after resume<br/>same task keeps buffer, deltas continue on screen"]
    SUB2 --> LOOP
```

**Three reliability designs** (all driven by real user feedback):

1. **Page switching never loses progress**: stream buffers (report body / thought rounds / run number) live in a module-level singleton, not component refs; task IDs persist in localStorage, and on return the `report_snapshot` first frame backfills what was produced while away.
2. **Performance moat**: `report_delta/think` can arrive tens of times per second; deltas enter **non-reactive** buffers first, then flush into reactive state in 180ms batches — avoiding O(n) reactive recomputation stacking into an O(n²) main-thread long task.
3. **Thoughts accumulate across all rounds per task**: review returns / rejection rewrites append new rounds to `streamThinkRounds` (round 2+ gets a light heading); terminal backfill merges via `mergeThinkRounds` prefix/suffix alignment (`utils/thinkText.js`) so the same passage never appears twice.

Approval actions mirror backend semantics: **approve** finalizes / **edit** — the edited content becomes final / **reject** rewrites with feedback (frontend returns to generating state). If the approval frame is lost, the fallback kicks in: SSE drop → `loadTaskDetailFallback` fetches task detail and still renders the approval card for `awaiting_approval`.

## RAG Knowledge Base QA

![RAG knowledge base](README.assets/21RAG知识库.gif)

`useKbQa` is also a **module-level singleton**: the fetch stream keeps running in module scope while the component unmounts; on return the same reactive state re-mounts — streaming continues typing, finished answers render directly.

```mermaid
stateDiagram-v2
    [*] --> Retrieving: askStream(q, top_k=5) POST /rag/ask/stream
    Retrieving --> Reasoning: meta frame (retrieval info rendered first)
    Reasoning --> DeepThink: think frame (qwen3/DeepSeek <think> section)
    DeepThink --> Generating: delta frame (answer typewriter)
    Generating --> done: done frame (full result = citations/model/elapsed)
    Generating --> failed: error frame / network drop
    failed --> Generating: fallback to non-streamed POST /rag/ask
    done --> [*]
    failed --> [*]
    Retrieving --> cancelled: user abort (AbortController)
    cancelled --> [*]
```

- **Task process**: every question registers into `kbTasks` (≤30 entries, `reactive`-wrapped so phase changes recompute badges/drawer); phases advance in real time. A stale stream (`qaSeq` superseded) silently yields state ownership while the server finishes and archives.
- **Zombie watchdog**: a 5s interval force-fails running tasks older than 10min (`WATCHDOG_MS`) and aborts the current stream — normal chains are far shorter; protects against a pathologically hung server leaving "in progress" forever.
- **Logout cleanup**: `resetKbQaState()` marks all in-flight streams stale + aborts + clears everything, preventing the next account from seeing the previous account's QA.

## Operations Dashboard & Maps

![Heatmap](README.assets/04热力图效果.png)

**Dashboard** (`views/dashboard/`): stat cards via `GET /dashboard/summary`, numbers through the three-stage pipeline (`useCountUp`: numeric ref → gsap tween proxy → `fmtStat` rendering) with fallbacks on bad fields; fire recognition (`VisionRail`) upload → verdict card + history; alert list (`FireWarningBar`) linked to map fly-to; TTS broadcast returns audio binary played directly.

![Fire recognition](README.assets/09火情识别.gif)
![Alerts](README.assets/13预警信息.png)

**Map2D** (OpenLayers) toolbox:

| Capability | Demo | Notes |
| --- | --- | --- |
| 5-level fire-point styling | ![Historical levels](README.assets/00-1历史火点等级.gif) | `setPointStyle.js` colors per `riskLevel.js` |
| Heatmap | ![Heatmap](README.assets/04热力图效果.png) | webgl-heatmap overlay |
| Measure distance/area | ![Measure](README.assets/05测量距离.png) | turf spatial math |
| Brush drawing | ![Brush](README.assets/06画笔工具.png) | `draw.js` interactions |
| Layer manager / filters | ![Layers](README.assets/07图层管理.png) ![Filter](README.assets/10筛选特定火点.png) | multi-source toggles + attribute filters |
| Fly-to Yunnan / point details | ![Fly-to](README.assets/08定位到云南那.gif) ![Details](README.assets/11火点详情.png) | `cityCenter.js` 16 city centers |
| Snapshot download | ![Download](README.assets/09下载地图.png) | canvas export + FileSaver |
| 2D/3D switch | ![Switch](README.assets/14切换.png) | Map3D = Three.js terrain (normal-map elevation + boundary walls + camera flights) |

**Weather/clock widgets** (data via backend MCP Amap weather chain): ![Weather](README.assets/02天气组件.png) ![Clock](README.assets/03时间组件.png)

## Intelligent Query

![Intelligent query](README.assets/11智能查询.gif)

Natural-language input → one `POST /query/ask` returns "parse note + data rows + narrative" → `QueryParsePanel` + `QueryResultPanel` (table) + EChart (suggested chart) + `QueryResultMap` (map highlight) working in concert; `QueryHistoryRail` replays history (same user + same text renders the stored result without a new request).

![Spatiotemporal query](README.assets/13时空查询.png)

## Analytic Charts

Four ECharts pages (`views/chart/` + `useRiskAnalytics`), sourced from local assets (`Yunnan_fire.json`, `predict_2025_2026_*.json`, GTWR CSV) and backend queries; `ChartFullscreenDialog` for zoom.

| Chart | Demo |
| --- | --- |
| Historical fire-risk levels | ![Historical levels](README.assets/00-1历史火点等级.gif) |
| Historical fire frequency | ![Frequency](README.assets/00-2历史火点频次.gif) |
| Predicted levels | ![Predicted levels](README.assets/00-3预测等级.gif) |
| Predicted share + details | ![Share](README.assets/00-4预测火点占比+详情.gif) |
| Predicted regional risk | ![Regional](README.assets/00-5预测区域火险可视化.gif) |
| Fullscreen zoom | ![Zoom](README.assets/12图表放大.png) |

## Report Center

![Report center](README.assets/41报告中心.gif)

Paged list + report_type filter → detail (`utils/markdown.js` hand-written tokenizer rendering) → export md/html (blob download) → delete (confirm + animated removal); detail 404 is decided via `fetchDetailRaw` HTTP status, not envelope code.

![Delete report](README.assets/42删除报告（修正）.png)

## Administration

![Administration](README.assets/51系统管理.gif)

11 sub-views: health overview (DB/LLM), model management (aliyun/amd/ollama/longcat/coarena sub-pages + breaker view + model catalog + Bailian quota), agent, datasource tests, logs (redacted), user management (role change/delete, no self-delete). Config saves via `POST /admin/config`; secrets echo masked.

## Sign in / Sign up

![Sign in](README.assets/61注册登录.gif)

Dual-tab form; success `await router.push(redirect)` with `/dashboard` fallback; re-entry guard prevents double submits.

## Five-Level Fire-Risk Vocabulary (single source of truth)

[src/utils/riskLevel.js](src/utils/riskLevel.js) is the only level vocabulary — canvas can't read CSS variables, so colors are static constants kept strictly in sync with `theme-v2.css` `--fs-risk-1..5` (changes must be two-way):

```mermaid
flowchart LR
    subgraph Inputs
        A["Final_Fire_Index<br/>one level per 20"]
        B["Risk_Score<br/>one level per 0.2"]
        C["FRP<br/>one level per 20"]
        D["Confidence fallback<br/>low→2 / nominal→3 / high→5"]
    end
    A & B & C & D --> L["Level 1-5"]
    L --> C1["1 Normal #6e9a87 pine green"]
    L --> C2["2 Caution #a8a85a olive"]
    L --> C3["3 Warning #c99a3e ochre"]
    L --> C4["4 High #d2663a ember"]
    L --> C5["5 Extreme #a8352e oxidized red"]
```

Every level carries `label/desc/measure` (response guidance) plus `SUMMARY_MAP` province-wide summaries, consumed uniformly by map styles, heatmap, charts, alert list and reports.

## Public Site (/welcome)

- Five pages share the `PubPage / PubHeader / PubFooter / PubPager` shell; `usePubMotion` centrally integrates Lenis + GSAP ScrollTrigger (scrub line drawing, pipeline lighting, mask reveals), cleaned up via `ctx.revert()`.
- **Frozen data vocabulary**: 16 cities, 5,411 historical fires, 6 collaborating agents, seven-stage pipeline, six modules; tech-stack wording tracks package.json / requirements.txt.
- **WebGL contract** (shared by HeroGL / TerrainGL / AgentNetGL / FlowField):

```mermaid
stateDiagram-v2
    [*] --> Idle: mounted
    Idle --> Init: IntersectionObserver enters viewport<br/>dynamic import('three')
    Init --> Rendering: DPR≤1.5 · rAF loop
    Rendering --> Paused: leaves viewport / document.hidden
    Paused --> Rendering: visible again
    Rendering --> Destroyed: unmount
    Destroyed --> [*]: dispose geometry/materials + loseContext
    Idle --> StaticFallback: no WebGL / reduced motion<br/>static SVG placeholder
```

- Hero keeps a single persistent left content group (text never fades or moves); scrolling only drives WebGL camera/heat changes and ≤10px parallax; all six module entries lead to `/login` — no privileged content on public pages.

## Theme & Motion Discipline

- **Tokens**: `theme-v2.css` defines all `--fs-*` tokens (color/type/radius/shadow/five risk colors); `data-theme` switches light/dark; components consume tokens only; `themeTokens.js` reads them at runtime for canvas/WebGL.
- **Motion tri-state**: `useMotionPreference` (auto / on / off) gates every animation; reduced-motion goes fully static.
- **GSAP discipline**: no `autoAlpha`, no `from()/fromTo()` (use `set + to`), no `overwrite`; animate transform/opacity/filter only; durations 160/300/600ms.
- **Number rollups**: store numbers only; gsap tweens a plain proxy; rendering formats via `fmtStat(n, fallback)` — formatted strings never flow back into numeric sources.

## Deployment

```mermaid
flowchart LR
    U["Browser"] --> N["Nginx :8080<br/>fire-agent-frontend container"]
    N -->|"static dist/ (base './')<br/>gzip · SPA try_files fallback"| U
    N -->|"/api proxy backend:8000<br/>proxy_buffering off (SSE requirement)<br/>1800s read timeout"| B["FastAPI backend"]
    N -->|"/tianditu tile proxy<br/>Referer stripped (prevents 403) · 1h cache"| T["Tianditu tiles"]
```

- **Container** (recommended, alongside backend compose): multi-stage `Dockerfile` — node:20-alpine build → nginx:alpine serving dist/ with healthcheck; compose service `fire-agent-frontend`, host port 8080 (127.0.0.1 only).
- **Pure static hosting**: `npm run build` then serve `dist/` anywhere — but you must provide the `/api` reverse proxy with **buffering off** (SSE depends on it).

## Related Documents

| Document | Content |
| --- | --- |
| [整体实现.md](整体实现.md) | per-module per-function deep dive (CN) |
| [docs/design/frontend-refactor-plan.md](docs/design/frontend-refactor-plan.md) | frontend engineering refactor plan |
| [docs/安全加固方案.md](docs/安全加固方案.md) | security posture (CN) |
| [docs/毕业论文（主册）](docs/基于多智能体协同的森林火险智能分析与预警平台设计与实现_毕业论文.md) · [frontend volume](docs/焰哨森林火险智能分析平台_毕业论文_前端分册.md) | thesis |
| [Backend README](../fire_agent_back/README.en.md) | API & agent orchestration (EN) |

---

**License**: for coursework and learning use only.
