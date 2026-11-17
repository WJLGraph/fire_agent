# 网络层基线（refactor-baseline/network）

> 更新时间 2026-11-17 · 本文件为网络层重构时的基线快照，现重构为当前 [src/api/http.js](../../../src/api/http.js) 的设计契约

## 契约

### 地址

- `API_BASE`：`VITE_API_BASE || '/api'`（去尾斜杠）；`API_V1 = API_BASE + '/v1'`。
- 开发：Vite 代理 `/api → http://localhost:8000`；生产：Nginx 反代 `/api → backend:8000`；跨域名部署才改 `.env.production`。

### authFetch 行为（所有请求的唯一入口）

请求生命周期：

```mermaid
sequenceDiagram
    participant M as 页面/组件
    participant A as api/* 模块
    participant H as authFetch
    participant B as 后端
    participant S as auth store
    M->>A: 调用 api 函数
    A->>H: get/post/put/del/*Raw/postForm/postStream
    H->>H: Headers 注入 Bearer token
    H->>B: fetch
    alt 401
        B-->>H: 401
        H->>S: logout()（清单例流状态）
        H-->>A: throw 登录已过期
    else 正常
        B-->>H: 200 + X-Token-Refresh?
        H->>S: consumeRefreshedToken → setToken 落盘
        H-->>A: 信封解包 / 原始 Response
    end
    A-->>M: data 或异常（message 可直接展示）
```

1. 自动注入 `Authorization: Bearer <token>`（token 来自 Pinia auth store，localStorage 持久化）。
2. 响应头含 `X-Token-Refresh` → 调 `setToken()` 落盘（后端滑动会话：15h 空闲过期，每次成功鉴权重签）。
3. HTTP 401 → `logout()`（清理单例流状态）→ 跳 `/login`。
4. 响应体为统一信封 `{code, message, data}`：`code === 200` 返回 `data`；否则抛 `Error(message)`（message 面向用户，可直接展示）。

### 变体

| 导出 | 用途 |
| --- | --- |
| `get / post / put / del` | 常规 JSON，返回解包后的 `data` |
| `getRaw / postRaw / putRaw / deleteRaw` | 返回原始 `Response`——需要判 404（报告详情）、403（用户列表）、`res.ok`（角色修改/删除用户）的场景 |
| `postFormJson` | FormData 上传（知识库文档、视觉识别、ASR） |
| `postRaw` | 响应为二进制（TTS 音频、识别原图、导出文件） |
| `postStream` | SSE 消费：`fetch` + reader，按帧解析 `event:` / `data:`；Agent 进度、报告增量、RAG 流式问答；鉴权走请求头，token 不进 URL |
| `withQuery` | 查询串拼接（分页、format 等场景） |

### SSE 帧约定（与后端 report_channels 对齐)

`step` / `think` / `think_reset` / `report_delta` / `report_snapshot` / `approval` / `report` / `error`；空闲期后端推送 `: ping` 注释行保活，解析层直接跳过。

## 禁止事项

- 页面组件内不得直接 `fetch('/api/...')`——一律经 `src/api/*` 模块。
- 不得把 token 拼进 URL 或 localStorage 之外的存储。
- 新增后端端点必须先在对应 api 模块补 JSDoc 函数，再在页面使用。
