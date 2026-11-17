# 公开介绍站 · 验收清单（已全部通过）

> 更新时间 2026-11-17 · 状态列即当前验收结果

## 路由与权限

- [x] `/` 重定向 `/welcome`；五个公开页可直达、可互相跳转
- [x] `MainLayout` isBlank 以 `startsWith('/welcome')` 判定，内部壳不包裹公开页
- [x] 公开页无任何内部权限内容；六模块入口全部指向 `/login`
- [x] 未登录访问业务页仍走 `/login?redirect=` 拦截，无路由死循环

## 口径一致性

- [x] 16 州市 / 5411 历史火点 / 6 协作智能体 / 七环节 / 六模块 数字与冻结口径一致
- [x] 七环节流水线表述为「查询与检索并行固定执行」，无「按需跳过」措辞
- [x] 技术栈仅列 package.json / requirements.txt 实际依赖
- [x] 火险等级五级（正常/注意/警告/高度/极度），无「四级」表述
- [x] 系统名称与主题 token 值未改动

## 动效与交互

- [x] Lenis + GSAP 集中在 `usePubMotion`，卸载 `ctx.revert()` 无泄漏
- [x] scrub 滚动叙事双向有效（自上而下/自下而上均触发）
- [x] 管线连接线逐段点亮 + 节点高亮 + hover 规范生效
- [x] Hero 常驻内容组：文字无淡出/换位/换内容；padding-top=64px 不被顶栏裁切
- [x] 移动端关 sticky/视差，静态完整展示
- [x] PubPager 序号切换 ≤160ms；模块卡金属底边 hover 正常
- [x] 数字滚轮走「数值 proxy + fmtStat」链路，无 NaN（Number("5,411") 事故不复发）

## WebGL 与降级

- [x] three 动态 import，welcome 独立 chunk；DPR ≤ 1.5
- [x] IO 离屏暂停 + visibilitychange 暂停
- [x] 卸载 dispose + loseContext（多次进出路由无上下文泄漏）
- [x] reduced-motion / 无 WebGL → 静态 SVG 回退
- [x] 颜色运行时读 token，亮暗切换即时生效

## 可访问性

- [x] `useMotionPreference` 三态生效（off 全静态）
- [x] 亮暗双主题全组件适配
- [x] 颗粒层不拦截指针、不影响滚动

## 构建与质量

- [x] `npm run build` 全绿
- [x] SFC 检查全绿
- [x] oxlint（correctness）全绿
- [x] 首屏不含 three（仅 welcome chunk 动态加载）
