# 公开介绍站（/welcome）· 规格与现状

> 状态：已全部落地并验收 · 更新时间 2026-11-17 · 本 spec 从「审计计划」重构为「最终规格 + 现状」，配套 [checklist.md](checklist.md) 与 [tasks.md](tasks.md)

## 1. 目标

为未登录访客提供平台介绍站：展示平台定位、六大模块、七环节流水线与技术栈，全部功能入口导向 `/login`；不暴露任何内部权限内容与真实业务数据明细。

## 2. 范围与路由

```mermaid
flowchart TB
    ML["MainLayout<br/>startsWith('/welcome') 判定 isBlank"] --> S["共享壳<br/>PubPage / PubHeader / PubFooter / PubPager"]
    S --> P1["/welcome 总览<br/>HeroGL + 滚动叙事"]
    S --> P2["/welcome/features 六模块卡片"]
    S --> P3["/welcome/workflow 七环节流水线"]
    S --> P4["/welcome/technology 技术栈口径"]
    S --> P5["/welcome/about 背景与数据口径"]
    P1 & P2 & P3 & P4 & P5 --> L["功能入口一律 → /login"]
    subgraph GL["WebGL 组件（动态 import three）"]
        H["HeroGL"] T2["TerrainGL"] A["AgentNetGL"] F["FlowField"]
    end
    H -.-> P1
    T2 & A & F -.-> P1
```

| 路由 | 页面 | 内容 |
| --- | --- | --- |
| `/welcome` | 总览 | Hero（WebGL 场景 + 常驻内容组）+ 数据口径 + 章节滚动叙事 |
| `/welcome/features` | 功能 | 六模块卡片（驾驶舱/智能查询/知识库/Agent 协作/报告中心/系统管理） |
| `/welcome/workflow` | 流程 | 七环节流水线（查询与检索并行固定执行，不得表述为按需跳过） |
| `/welcome/technology` | 技术 | 技术栈（口径 = package.json + requirements.txt，不得虚构） |
| `/welcome/about` | 关于 | 平台背景、数据来源与口径 |

## 3. 冻结口径（事实来源）

- 16 州市、5411 历史火点、6 协作智能体、六模块、七环节流水线。
- 火险等级五级：正常 / 注意 / 警告 / 高度 / 极度。
- 系统名称「焰哨多Agent与可视化平台」不改；主题 token 值不改。
- 统计数字与后端 `GET /dashboard/summary` 口径一致；异常兜底常量只在渲染层。

## 4. 交互与动效规格

1. 共享壳 `PubPage / PubHeader / PubFooter / PubPager`；`MainLayout` 以 `startsWith('/welcome')` 判定 isBlank。
2. Lenis 平滑滚动 + GSAP ScrollTrigger（scrub 模式，双向滚动有效），集中在 `usePubMotion`，卸载 `ctx.revert()`。
3. 章节头：序号 01–05 + mono eyebrow + 标题 + lead；线条随滚动绘制；标题整块遮罩揭示（不拆中文字符）。
4. 管线节点连接线逐段点亮，节点同步高亮；hover 上浮 + 边框亮化 + 字距微增。
5. Hero：单一常驻左栏内容组——文字永不淡出、不换位、不换内容；滚动仅驱动 WebGL 相机/热场与 ≤10px 轻视差；内容区 padding-top 固定顶栏高 64px；移动端关 sticky 与视差，静态完整展示。
6. 指针映射云南经纬度技术读数（阻尼平滑，离开回归中心值；仅动效允许 + 精细指针时显示）。
7. 模块卡金属渐变底边 hover 亮起；PubPager 序号双层遮罩 ≤160ms。
8. 低透明度极细颗粒层：固定全屏、无指针事件。
9. 数字滚轮 `DigitRoll`：内部只存数值 ref，gsap 补间普通 proxy，渲染层 `fmtStat(n, fallback)`。
10. 页面转场可用 View Transitions + clip-path 遮罩；不支持或 reduced-motion 时降级淡入淡出。

## 5. WebGL 规格

- `HeroGL / TerrainGL / AgentNetGL / FlowField`：`import('three')` 动态加载（独立 chunk）。
- DPR ≤ 1.5；IntersectionObserver 离屏暂停 + visibilitychange 暂停。
- 卸载：dispose geometry/material/renderer + `loseContext()`。
- 降级：reduced-motion 或无 WebGL → 静态 SVG 回退。
- 颜色运行时读 CSS token（`useThemeTokens`），随亮暗主题切换。
- 地形场景可用 EffectComposer 选择性 Bloom 与 GPU 粒子，全部带降级路径。

## 6. 无障碍与可访问性

- `useMotionPreference` 三态（auto/on/off）+ `prefers-reduced-motion` 全静态降级。
- 亮暗双主题全量适配（只消费 `--fs-*` 令牌）。
- 公开页不出现内部权限内容；六模块入口一律 `/login`。

## 7. 性能预算

- three 仅在 welcome 路由 chunk 动态加载；大依赖按路由级懒加载分包。
- 每页主动效 ≤ 2 种 + hover ≤ 1 种；时长 160/300/600ms 三档。
- 无全屏粒子、无过度 3D、无无意义 hover 抖动。
