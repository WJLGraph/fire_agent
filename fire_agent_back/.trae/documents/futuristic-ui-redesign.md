# 未来感 UI 改版 · 现状存档

> 更新时间 2026-11-17 · 本文件原为 UI 改版方案稿，现重构为「已落地现状」说明；实现代码全部位于前端仓库 `fire_agent_front`

## 一、改版结果概览

改版已全部落地，形成「指挥台面板 + 光照物理」视觉语言，覆盖登录/注册页与 `/welcome` 公开介绍站。约束：主题 token（`src/style/theme-v2.css` 与 `src/utils/themeTokens.js`）、系统名称、业务事实与内部业务页文案不改；所有新样式走 `src/style/qt.css`（仅引用 `--fs-*` 令牌）或页面 scoped 样式。

## 二、已落地的设计系统

```mermaid
flowchart TB
    subgraph T["令牌层（唯一色值来源）"]
        TK["theme-v2.css：--fs-* 色彩/字号/圆角/阴影<br/>data-theme 亮暗双套 · themeTokens.js 运行时读取"]
    end
    subgraph P["公共样式层（只引用令牌）"]
        QT["qt.css 指挥台面板<br/>发丝边/磨砂玻璃/金属渐变底边 hover"]
        UP["ui-polish.css 全局精修（最后加载）"]
        GIS["gis-theme.css 地图主题"]
    end
    subgraph V["页面层"]
        W["welcome 五页：PubPage 壳 + scoped"]
        L["login/register：保留原文案与校验"]
    end
    T --> P --> V
```

| 层 | 实现 |
| --- | --- |
| 主题令牌 | `theme-v2.css` 定义 `--fs-*` 色彩/字号/圆角/阴影令牌，亮暗双主题经 `data-theme` 切换；`themeTokens.js` 提供运行时读取 |
| 公共样式 | `qt.css`（指挥台面板：发丝边、磨砂玻璃、金属渐变底边 hover）、`ui-polish.css`、`gis-theme.css`（地图主题） |
| 布局 | 公开页 12 栏网格，内容最大宽 1240、gutter 48（≤768 为 24），垂直节奏 8px 基数 |
| 字号层级 | display / h2 / h3 / body / caption / mono eyebrow 六级，移动端整体降一档，不用 clamp 乱跳 |
| 章节 | 序号 01–05 + mono eyebrow + 标题 + lead + 右侧 meta；线条随滚动绘制 |

## 三、动效纪律（已固化）

1. 仅保留有信息意义的动效：滚动线条、管线点亮、场景切换、页面转场、数字滚轮；已删除全屏粒子、过度 3D、无意义 hover 抖动。
2. 每页最多 2 种主动效 + 1 种 hover；时长固定 160 / 300 / 600ms 三档。
3. 全部动效接入 `useMotionPreference` 三态（auto/on/off）与 reduced-motion 全静态降级。
4. GSAP 纪律：无 `autoAlpha`、无 `from/fromTo`（用 `set + to`）、无 `overwrite`；只动 transform/opacity/filter；ScrollTrigger 与 Lenis 在 `usePubMotion` 集中集成，`ctx.revert()` 清理。
5. 滚动叙事统一 scrub 模式（随滚动展开/回缩，双向有效）。

## 四、公开站结构（src/views/welcome/）

| 页 | 内容 |
| --- | --- |
| `index.vue` | Hero（WebGL 场景 + 单一常驻左栏内容组，文字永不淡出；指针映射云南经纬度技术读数）+ 章节滚动叙事 |
| `features.vue` | 六模块能力（入口一律导向 `/login`，不出现内部权限内容） |
| `workflow.vue` | 七环节流水线（查询与检索并行固定执行），节点连接线随滚动逐段点亮，hover 上浮亮化 |
| `technology.vue` | 技术栈（口径来自 package.json / requirements.txt，不虚构） |
| `about.vue` | 平台背景与数据口径（16 州市、5411 历史火点、6 协作智能体） |

共享壳：`PubPage` / `PubHeader` / `PubFooter` / `PubPager`（序号双层遮罩 ≤160ms 切换）；WebGL 组件 `HeroGL` / `TerrainGL` / `AgentNetGL` / `FlowField` 共同遵守生命周期契约：three 动态 import、DPR≤1.5、IO 离屏暂停、卸载 dispose + loseContext、无 WebGL/reduced-motion 时静态 SVG 回退、颜色运行时读 CSS token。

```mermaid
stateDiagram-v2
    [*] --> 惰性: 挂载
    惰性 --> 渲染中: 进入视口 → import('three')
    渲染中 --> 暂停: 离开视口/隐藏页
    暂停 --> 渲染中: 重新可见
    渲染中 --> 销毁: 卸载
    销毁 --> [*]: dispose + loseContext
    惰性 --> 静态回退: 无 WebGL / reduced-motion
```

另有 `QtCursor`（精细指针光标）、`DigitRoll`（数字滚轮，gsap 只补间数值 proxy）、低透明度颗粒层。

路由约定：`MainLayout` 以 `startsWith('/welcome')` 判定 isBlank；登录/注册页保留全部原文案与校验逻辑，桌面端左上角加 mono 幽灵「← 返回首页」入口。

## 五、验收口径

- 公开页组构建：`npm run build`、SFC 检查、oxlint 全绿。
- 火险等级五级口径（正常/注意/警告/高度/极度）全站一致。
- 数字计数：内部只存数值 ref，gsap 补间普通对象，渲染层 `fmtStat(n, fallback)` 格式化，禁止格式化字符串混回数值链路。
