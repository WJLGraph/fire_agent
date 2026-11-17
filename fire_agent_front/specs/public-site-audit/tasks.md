# 公开介绍站 · 任务台账（全部完成）

> 更新时间 2026-11-17 · 原任务计划已全部执行完毕，本文件重构为完成态台账；实现位置标注到文件

20 项任务按四个执行波次推进：

```mermaid
flowchart LR
    W1["波次一 基础设施<br/>#1 路由组 #2 共享壳 #3 usePubMotion<br/>#4 动效三态 #19 返回首页入口"] --> W2["波次二 WebGL 场景<br/>#5 HeroGL #6 TerrainGL<br/>#7 AgentNetGL #8 FlowField<br/>#9 DigitRoll #10 yunnanGeo"]
    W2 --> W3["波次三 页面装配<br/>#11 总览页 #12 四子页<br/>#13 管线点亮 #14 经纬度读数<br/>#15 颗粒层 #16 底部清理"]
    W3 --> W4["波次四 转场与验收<br/>#17 View Transitions<br/>#18 移动端降级 #20 构建验收"]
    style W4 fill:#e8f8ee,stroke:#4caf50
```

| # | 任务 | 状态 | 实现位置 |
| --- | --- | --- | --- |
| 1 | 公开页路由组与 isBlank 判定 | 已完成 | [src/router/index.js](../../src/router/index.js) |
| 2 | 共享壳 PubPage/PubHeader/PubFooter/PubPager | 已完成 | [src/components/welcome/](../../src/components/welcome/) |
| 3 | Lenis + GSAP 集成 composable | 已完成 | [src/composables/usePubMotion.js](../../src/composables/usePubMotion.js) |
| 4 | 动效三态偏好控制 | 已完成 | [src/composables/useMotionPreference.js](../../src/composables/useMotionPreference.js) |
| 5 | Hero WebGL 场景 + 降级 | 已完成 | [src/components/welcome/HeroGL.vue](../../src/components/welcome/HeroGL.vue) |
| 6 | 地形 WebGL 场景（选择性 Bloom + GPU 粒子 + 降级） | 已完成 | [src/components/welcome/TerrainGL.vue](../../src/components/welcome/TerrainGL.vue) |
| 7 | 智能体网络 WebGL 场景 | 已完成 | [src/components/welcome/AgentNetGL.vue](../../src/components/welcome/AgentNetGL.vue) |
| 8 | 流场背景组件 | 已完成 | [src/components/welcome/FlowField.vue](../../src/components/welcome/FlowField.vue) |
| 9 | 数字滚轮（数值 proxy 补间 + fmtStat） | 已完成 | [src/components/welcome/DigitRoll.vue](../../src/components/welcome/DigitRoll.vue) |
| 10 | 云南 GeoJSON 数据接入 | 已完成 | [src/components/welcome/yunnanGeo.js](../../src/components/welcome/yunnanGeo.js) |
| 11 | 总览页（Hero + 章节叙事 + 口径区） | 已完成 | [src/views/welcome/index.vue](../../src/views/welcome/index.vue) |
| 12 | features / workflow / technology / about 四子页 | 已完成 | [src/views/welcome/](../../src/views/welcome/) |
| 13 | 管线逐段点亮 + hover 规范 | 已完成 | workflow.vue + usePubMotion.js |
| 14 | 指针经纬度读数（阻尼、离场回归） | 已完成 | index.vue |
| 15 | 颗粒层（固定全屏、无指针事件） | 已完成 | index.vue |
| 16 | 底部空壳清理（去强制 min-height、删重复 CTA、统一章节间距 clamp(40px,5vw,64px)） | 已完成 | PubPage.vue 及各子页 |
| 17 | 页面转场（View Transitions + clip-path，降级淡入淡出） | 已完成 | router + usePubMotion |
| 18 | 移动端降级（关 sticky/视差，静态展示） | 已完成 | usePubMotion.js |
| 19 | 登录/注册页返回首页入口（桌面 mono 幽灵风，移动端隐藏） | 已完成 | [src/components/base/BackHomeButton.vue](../../src/components/base/BackHomeButton.vue) |
| 20 | 构建与 lint 全绿验收 | 已完成 | `npm run build` / SFC / oxlint |

## 变更记录（关键修复）

- 等深 fan-in 属后端修复（2026-11-17），公开页流水线口径同步核对。
- 删除双阶段交叉淡入与滚动换文案编排 → 单一常驻左栏内容组（用户反馈后重构）。
- 数字链路事故（Number("5,411") → NaN）后确立「数值 ref + proxy 补间 + fmtStat 渲染」铁律。
