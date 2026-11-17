# 前端工程化重构 · 现状说明

> 更新时间 2026-11-17 · 本文档原为重构计划稿，现重构为「已完成重构」的现状记录；分层细节见 [../../整体实现.md](../../整体实现.md)

## 一、重构成果总览

前端已完成从「页面内联逻辑」到「分层工程」的重构，当前结构即为终态：

```text
src/
├── api/          统一网络层（http 底座 + 8 个业务模块）
├── stores/       Pinia 全局状态（auth / theme）
├── composables/  11 个可复用逻辑单元（流、动效、请求、数字、主题 token…）
├── utils/        19 个纯函数工具（口径、渲染、地图、语音…）
├── components/   base 原子组件 + map/chart/agent-center/welcome 域组件
├── views/        10 个页面域（welcome 5 页 / admin 11 子视图 / chart 4 页…）
└── style/        令牌化主题 + 指挥台面板样式
```

## 二、各阶段落地内容

```mermaid
flowchart LR
    S1["阶段1 网络层抽取<br/>http.js 唯一出口 + 8 api 模块"] --> S2["阶段2 状态与单例治理<br/>Pinia auth/theme<br/>单例流状态 + 登出重置链"]
    S2 --> S3["阶段3 视图层拆分<br/>agent-center / admin / chart 组件化"]
    S3 --> S4["阶段4 公开站重做<br/>welcome 五页 + WebGL 契约"]
    S4 --> S5["阶段5 主题与动效纪律<br/>--fs-* 令牌 + GSAP 纪律"]
    style S5 fill:#e8f8ee,stroke:#4caf50
```

### 阶段 1 · 网络层抽取

- 页面内散落的 `authFetch` 全部收敛到 [src/api/http.js](../../src/api/http.js)：Bearer 注入、`X-Token-Refresh` 静默续期、401 全局登出、信封解包、`*Raw` 变体（404/403/res.ok 分支）、`postStream` SSE。
- 8 个业务 api 模块与后端路由一一对应，函数级 JSDoc 标注端点；页面零直连 fetch（除登录页基础请求走 store）。
- 基线契约见 [network.md](refactor-baseline/network.md)。

### 阶段 2 · 状态与单例治理

- Pinia `auth`（token/user 持久化、`logoutRemote` 先吊销后清理）与 `theme`（data-theme + 持久化）。
- 识别「模块级单例流状态跨组件存活」问题：`useKbQa` / `useAgentStreamState` 提供 reset，登出链路强制调用，防止账号切换串号。

### 阶段 3 · 视图层拆分

- `agent-center` 拆为 index + AgentThinkPanel / ApprovalPanel / 历史列表 / 时间线；思考复读检测、审批兜底轮询等逻辑下沉 composable。
- `admin` 拆为 index + 11 个子视图（总览/模型×6/数据源/日志/用户/Agent）。
- `chart` 4 页共享 `EChart.vue` + `ChartFullscreenDialog` + `useRiskAnalytics`。

### 阶段 4 · 公开站重做（/welcome）

- 五页（总览 + features/workflow/technology/about）+ 共享壳 `PubPage/PubHeader/PubFooter/PubPager` + `usePubMotion`（Lenis+GSAP 集中集成）。
- WebGL 场景（HeroGL/TerrainGL/AgentNetGL/FlowField）全部动态 import three、DPR≤1.5、离屏暂停、dispose、静态回退。
- 数据口径冻结：16 州市、5411 历史火点、6 协作智能体、七环节流水线（查询与检索并行固定执行）、六模块；入口导向 `/login`。
- 审计规格存档见 [specs/public-site-audit](../../specs/public-site-audit/spec.md)。

### 阶段 5 · 主题与动效纪律

- `theme-v2.css` 令牌体系（`--fs-*`）+ `data-theme` 亮暗双主题；组件只消费令牌。
- `qt.css` 指挥台面板语言（磨砂玻璃、发丝边、金属渐变底边）。
- 动效纪律固化：无 autoAlpha / from/fromTo / overwrite；只动 transform/opacity/filter；160/300/600ms 三档；`useMotionPreference` 三态 + reduced-motion 全静态。

## 三、验收口径（持续有效）

- `npm run build`、SFC 检查、`npm run lint`（oxlint correctness + eslint）全绿。
- 登录/注册页文案、字段、校验、接口与跳转目标在历次改版中零变更。
- 火险等级五级口径（正常/注意/警告/高度/极度）以 `utils/riskLevel.js` 为唯一事实源。
- 数字渲染三段式（数值 ref → gsap proxy 补间 → `fmtStat`）不得破坏。

## 四、后续方向（建议，未排期）

1. 单测补齐：http.js 信封/续期/401 分支、riskLevel 阈值边界。
2. `sc-datav-main/` 参考工程移出仓库或入 vendor 子模块。
3. 路由级代码分割细调：admin 域合并 chunk，减小首屏依赖。
