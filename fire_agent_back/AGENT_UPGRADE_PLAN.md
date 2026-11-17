# 智能体能力演进与当前形态

> 版本 1.0.1 · 更新时间 2026-11-17 · 本文档已从「升级计划」重构为「演进记录 + 现状说明」，与当前代码同步；设计细节见 [后端.md · §4](后端.md)

焰哨的多智能体体系经历了从「单次调用式生成」到「LangGraph 状态机 + 人工闸口」的完整演进。本文记录各阶段的升级内容，并给出当前形态的权威描述——新需求请以「现状」一节为基线设计。

## 一、演进时间线

```mermaid
flowchart LR
    P0["P0 单体生成<br/>单次 LLM 调用直出报告<br/>无过程可观测"] --> P1["P1 图编排<br/>LangGraph 八节点状态机<br/>步骤 trace 入库"]
    P1 --> P15["P1.5 等深 fan-in 修复<br/>消除 join 双触发<br/>下游重复执行"]
    P15 --> P2["P2 评审循环+三态<br/>HITL 审批闸口"]
    P2 --> P2B["P2 流式体验 + 输出防护<br/>SSE 帧协议 + 复读截断"]
    P2B --> P2C["P2 韧性<br/>模板兜底 / 反思重试 /<br/>孤儿清扫 / 重启自愈"]
    P2C --> NOW["当前形态<br/>（见「现状」一节）"]
    GA["Gauntlet 评测<br/>已按需停用（配置保留）"]
    style NOW fill:#e8f8ee,stroke:#4caf50
    style GA fill:#eeeeee,stroke:#9e9e9e
```

| 阶段 | 升级内容 | 落点 |
| --- | --- | --- |
| P0 · 单体生成 | 单次 LLM 调用直接产出报告，无过程可观测 | 已被 P1 取代 |
| P1 · 图编排 | 引入 LangGraph：`parse_task` 拆解计划 → `query_data` ∥ `retrieve_knowledge` 并行 → `join` → `analyze_gis` → `generate_report` → `review_report` → `approval_gate` 八节点状态机；步骤与 trace 入库（`agent_tasks` / `agent_task_steps`） | [orchestrator_agent.py](app/agents/orchestrator_agent.py) |
| P1.5 · 等深 fan-in 修复 | 非对称汇合导致 `join` 被两个 superstep 触发、下游（报告→评审→闸口）整段重复、闸口连续中断两次；改为两并行分支等深直达 `join`、GIS 串行后置 | `build_workflow_graph` |
| P2 · 评审循环 | 评审 Agent 结构化输出 `ReviewVerdict{passed, issues, suggestion}`；有问题退回重写，上限 2 轮 | `review_report` 节点 |
| P2 · 评审三态 | 修复「评审异常/超时/无有效输出被误判为未通过」缺陷：0 问题=通过；有问题=退回；评审自身失败=**降级转人工**（`review_status='degraded'`，不退回、不置失败） | [tests/test_review_tri_state.py](tests/test_review_tri_state.py) |
| P2 · HITL 审批 | `approval_gate` 以 LangGraph `interrupt` 挂起 + Postgres 检查点；三动作 `approve` / `edit`（编辑内容直接定稿）/ `reject`（带反馈触发重写） | `approval_gate` 节点 |
| P2 · 流式体验 | SSE 帧协议（step/think/think_reset/report_delta/report_snapshot/approval/report/error）+ `: ping` 心跳 + 思考流按任务累积轮次（追加不覆盖） | [report_channels.py](app/core/report_channels.py) |
| P2 · 输出防护 | 流式复读循环检测（思考段同句 4 次、正文同句 6 次，Markdown 归一化后判定），命中截断打标 | [tests/test_stream_loop_guard.py](tests/test_stream_loop_guard.py) |
| P2 · 韧性 | 无 LLM 时模板报告兜底（真实数据 + 规范表格）；`query_data` 空结果 `QueryRetryPlan` 反思重试；孤儿任务清扫线程；服务重启任务自愈 | 各节点 |
| 停用 · Gauntlet 评测 | 攻击轮输出护栏（canary）与故障注入（chaos）挂接代码按需求注释下线，`GAUNTLET_*` 配置保留 | 代码内注释 |

## 二、现状（权威基线）

### 2.1 图拓扑

```mermaid
flowchart TB
    START(("开始")) --> PARSE["parse_task → TaskPlan"]
    PARSE --> FAN{"条件 fan-out"}
    FAN --> QD["query_data"]
    FAN --> RK["retrieve_knowledge<br/>并行固定执行，不按需跳过"]
    QD --> JOIN["join"]
    RK --> JOIN
    JOIN --> GIS{"计划含 GIS？"}
    GIS -->|"是"| GEX["analyze_gis"]
    GIS -->|"否（直达）"| GR
    GEX --> GR["generate_report"]
    GR --> REV{"review_report"}
    REV -->|"通过 / 降级"| GATE["approval_gate"]
    REV -->|"退回（≤2轮）"| GR
    GATE -->|"approve / edit"| DONE["定稿入库 analysis_reports"]
    GATE -->|"reject 带反馈"| GR
    style GATE fill:#fff7e6,stroke:#ff9800
    style DONE fill:#e8f8ee,stroke:#4caf50
```

### 2.2 关键语义（改动前必读）

1. **任何节点失败都不得把整任务直接置失败跳过审批**——单点失败记录到步骤 `error`，流程继续走完。
2. **评审三态**：评审失败 ≠ 未通过；降级转人工，文案用中性警告色「评审未完成，已转人工确认」，禁止空拼接文案（0 问题显示「未发现问题」）。
3. **重写上限 2 轮**：评审退回达上限仍不通过 → 停止重写转人工；审批 `reject` 触发的重写将 `revisions` 清零。
4. **`edit` 直接定稿**：人工编辑内容替换报告后立即入库，不再生成、不再评审。
5. **查询与检索并行固定执行**：对外表述不得写成「按需跳过检索」。
6. **思考流以任务为单位累积全部轮次**：重写时追加，`think_reset` 作轮次分界，向后兼容旧 `thinking` 字段。
7. **报告重写计数、审批决策、评审状态**分别存于 `AgentState.revisions / decision / review_result` 与 `agent_tasks.review_status`，回放以此为准。

### 2.3 配置开关

| 配置 | 默认 | 说明 |
| --- | --- | --- |
| `AGENT_REQUIRE_APPROVAL` | `True` | 报告必须经 HITL 闸口定稿 |
| `LLM_STREAM_ENABLED` | `True` | 流式生成与 SSE |
| `PREFERENCES_ENABLED` | `True` | 用户偏好记忆（memory_store） |
| `GAUNTLET_CHAOS` 等 | — | 评测挂接已停用，配置保留 |

### 2.4 质量门

- [tests/test_review_tri_state.py](tests/test_review_tri_state.py)：评审三态与降级文案。
- [tests/test_stream_loop_guard.py](tests/test_stream_loop_guard.py)：复读截断。
- [tests/test_report_replay.py](tests/test_report_replay.py)：快照回放一致性。
- 约定：涉及状态机、审批、评审语义的改动，必须先补测试再动实现。

## 三、后续方向（建议，未排期）

1. **评审证据链**：让评审 Agent 逐条引用报告中的数据来源编号，进一步压低幻觉。
2. **闸口超时策略**：`awaiting_approval` 长期无人处理时的提醒/自动转办。
3. **子任务级并发可视化**：前端时间线区分并行分支泳道。
4. **评测回归**：以 `scripts/` 评测脚本为基础建立报告质量基线集（当前 Gauntlet 已停用，需轻量替代）。
5. **多报告模板**：按任务类型（巡查简报 / 风险专报 / 处置建议）切换报告骨架。

---

*历史版本的具体实施步骤已并入本演进表；更早的计划细节见 git 历史。*
