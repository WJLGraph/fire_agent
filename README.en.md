# YanShao · Forest Fire-Risk Multi-Agent Analysis & Early-Warning Platform (Backend)

> Version 1.0.1 · Updated 2026-11-17 · Written against the current codebase; deep design doc see [后端.en.md](后端.en.md), full-stack walkthrough see [整体实现.md](整体实现.md) (Chinese)

The YanShao backend is a forest fire-risk intelligent analysis and early-warning service built on **FastAPI + LangGraph**. Its data foundation is **16 prefecture-level regions of Yunnan, 5,411 historical fire points** and **GTWR-predicted fire risk**. A **six-agent pipeline** (orchestrator, data, GIS, RAG, report, review) turns one natural-language instruction into a complete closed loop of **intent parsing → parallel evidence gathering → knowledge augmentation → GIS overlay → report generation → automated review → human approval**, streamed live via **SSE**, with a **HITL approval gate** and **Postgres checkpoint resume**.

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-latest-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph-1C3C3C)](https://langchain-ai.github.io/langgraph/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20PostGIS-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)

---

## Table of Contents

- [Feature Map](#feature-map)
- [System Architecture](#system-architecture)
- [Multi-Agent Workflow](#multi-agent-workflow)
- [Full Timeline of One Task](#full-timeline-of-one-task)
- [Tech Stack](#tech-stack)
- [Project Layout](#project-layout)
- [Quick Start](#quick-start)
- [Environment Variables](#environment-variables)
- [API Overview (58 Endpoints)](#api-overview-58-endpoints)
- [LLM Multi-Provider Access](#llm-multi-provider-access)
- [RAG Knowledge Base](#rag-knowledge-base)
- [Vision & Speech](#vision--speech)
- [Data Model](#data-model)
- [Security Design](#security-design)
- [Observability](#observability)
- [Testing & Scripts](#testing--scripts)
- [Deployment](#deployment)
- [Related Documents](#related-documents)

---

## Feature Map

| Module | Entry Routes | Capabilities (implementation) |
| --- | --- | --- |
| Intelligent Query | `/api/v1/query` | NL → LLM intent parsing (history/predict/summary) → parameterized SQL → structured results + narrative; history deduped per user with instant replay (`app/services/query_service.py`) |
| Multi-Agent Collaboration | `/api/v1/agent` | LangGraph 8-node StateGraph pipeline, SSE streaming of thoughts and report body, tri-state review loop ≤2 rounds, HITL approval with 3 actions, Postgres checkpoint resume (`app/agents/orchestrator_agent.py`) |
| RAG Knowledge Base | `/api/v1/rag` | Document upload (txt/md/docx/pdf) → OCR fallback chain → 500/50 chunking → Bailian embeddings → pgvector retrieval → rerank (falls back to RRF) → streamed QA (`app/services/rag_service.py`) |
| Report Center | `/api/v1/reports` | List / detail / export (md, html) / delete / standalone generation, isolated per user (`app/api/v1/routes/report.py`) |
| Fire Visual Recognition | `/api/v1/vision` | Image upload → qwen-vl series recognition → history management → original image review (`app/api/v1/routes/media.py`) |
| Speech | `/api/v1/vision` | TTS synthesis (qwen3-tts-flash) + ASR recognition (qwen3-asr-flash), provider switchable aliyun/amd |
| GIS Data Service | `/api/v1/dashboard` | Four GeoJSON feeds (historical fires / predicted risk / region boundaries / emergency resources) for the frontend map, plus dashboard summary stats (`app/services/data_service.py`) |
| System Administration | `/api/v1/admin` | Health check, model capability matrix & circuit-breaker view, runtime config hot update (masked echo), connectivity tests, logs, user management, Bailian model catalog & quota (`app/api/v1/routes/admin.py`) |
| Auth & Session | `/api/v1/auth` | Register / login (throttled) / logout (token_version revocation) / profile / password change (`app/core/security.py`, `app/core/session.py`, `app/core/ratelimit.py`) |

## System Architecture

Five layers: routes (thin shells), orchestration (LangGraph + agents), services (business logic), data (ORM + repositories), cross-cutting (config/LLM/security/observability). Every LLM call must go through the unified layer `llm_invoker` — only then do retries, circuit breaking and provider fallback work globally.

```mermaid
flowchart TB
    FE["Frontend Vue 3 + OpenLayers<br/>fire_agent_front"] -->|"HTTP / SSE"| NGINX["Nginx reverse proxy<br/>/api forwarded · SSE buffering off<br/>/tianditu strips Referer"]

    NGINX --> API["FastAPI app/main.py<br/>:8000"]

    subgraph L1["Routes · app/api/v1/routes/ · 8 thin groups"]
        R1[auth] --- R2[dashboard] --- R3[query] --- R4[rag]
        R5[agent] --- R6[reports] --- R7[vision/media] --- R8[admin]
    end

    subgraph L2["Orchestration"]
        ORCH["OrchestratorAgent<br/>LangGraph StateGraph<br/>app/agents/orchestrator_agent.py"]
        A1[DataAgent] --- A2[GisAgent] --- A3[RagAgent] --- A4[ReportAgent] --- A5[ReviewAgent]
        WF["app/workflows/agent_workflow.py<br/>streamed execution + SSE frame emission"]
        ORCH --> A1 & A2 & A3 & A4 & A5
    end

    subgraph L3["Services · app/services/"]
        S1[QueryService<br/>intent→SQL→narrative] --- S2[RagService<br/>chunk/retrieve/QA] --- S3[DataService<br/>GIS evidence outlet]
    end

    subgraph L4["Data Layer"]
        REPO["app/repositories/<br/>fire / report repositories"] --- ORM["app/models/ · 13 tables<br/>SQLAlchemy ORM"]
        PG[("PostgreSQL 16<br/>+ PostGIS 3.4<br/>+ pgvector")]
        ORM --> PG
    end

    subgraph L5["Cross-cutting · app/core/"]
        C1[config] --- C2[security/session] --- C3[ratelimit/redact]
        C4["llm.py + llm_invoker.py<br/>5 providers × 6 capabilities<br/>retry + circuit breaker + fallback chain"] --- C5[checkpointer<br/>PostgresSaver] --- C6[observability<br/>Langfuse] --- C7[mcp_client] --- C8[reranker/memory_store/uploads]
    end

    API --> L1
    R5 --> WF --> ORCH
    R3 --> S1
    R4 --> S2
    R1 & R8 --> C2 & C3
    A1 & A2 --> S3 --> REPO
    A3 --> S2
    A1 & A2 & A3 & A4 & A5 -.->|"single outlet"| C4
    ORCH --> C5
```

**Layering rules** (violating them breaks the reliability design):

1. Routes never write SQL or prompts; services never touch HTTP; agents never open DB sessions directly.
2. All LLM calls must go through `llm_invoker` — no direct provider SDK calls. Retries, circuit breakers, fallback chains and token accounting only work there.
3. All outbound logs pass `redact`; all config echo passes `mask_secret`.
4. Parallel nodes return only deltas (`steps` / `knowledge_results` use the `operator.add` reducer), never full lists, to prevent parallel write conflicts.

## Multi-Agent Workflow

`OrchestratorAgent` assembles **eight nodes** in a LangGraph `StateGraph`. `parse_task` uses an LLM to produce a structured plan (`TaskPlan`); downstream nodes execute or skip per plan (skip = no-op node, preserving join-barrier correctness).

```mermaid
flowchart TB
    START(("Start")) --> PARSE["1 parse_task<br/>LLM structured planning → TaskPlan"]
    PARSE --> ROUTE{"Conditional routing<br/>reads parsed_intent.plan"}

    ROUTE -->|"plan has query_data"| QD["2 query_data<br/>DataAgent · history/predict retrieval"]
    ROUTE -->|"plan has retrieve_knowledge"| RK["2 retrieve_knowledge<br/>RagAgent · vector search + rerank"]
    ROUTE -->|"neither"| JOIN

    QD --> JOIN["4 join barrier"]
    RK --> JOIN
    JOIN --> GIS{"5 analyze_gis<br/>plan includes GIS analysis?"}
    GIS -->|"yes"| GISEX["GisAgent · spatial evidence<br/>PostGIS buffer/statistics"]
    GIS -->|"no (no-op)"| GR
    GISEX --> GR["6 generate_report<br/>ReportAgent · streamed generation<br/>thoughts + body token by token"]
    GR --> REV{"7 review_report<br/>low-temperature review + hard guardrails"}
    REV -->|"0 issues: pass"| GATE
    REV -->|"issues and rounds<2<br/>return with feedback"| GR
    REV -->|"review itself failed<br/>degraded → human"| GATE
    GATE["8 approval_gate<br/>LangGraph interrupt pause<br/>HITL waits for human decision"]
    GATE -->|"approve"| DONE(("Report finalized"))
    GATE -->|"edit: edited content<br/>becomes final"| DONE
    GATE -->|"reject + feedback:<br/>revisions reset"| GR

    style PARSE fill:#e8f4fd,stroke:#2196f3
    style QD fill:#e8f8ee,stroke:#4caf50
    style RK fill:#e8f8ee,stroke:#4caf50
    style GATE fill:#fff7e6,stroke:#ff9800
    style DONE fill:#e8f8ee,stroke:#4caf50
```

**Three loops and tri-state semantics**:

| Mechanism | Rule | Failure semantics |
| --- | --- | --- |
| Review loop | `review_report` reviews with a low-temperature LLM + `ReviewVerdict` hard guardrails; on failure it returns to `generate_report` with `issues`/`suggestion`, **max 2 rounds** (`revisions` counter) | >2 rounds → forced into approval carrying the latest review opinion |
| Tri-state review | 0 issues = pass; issues & rounds <2 = return for rewrite; **review call itself failing = degraded, pipeline not blocked, escalated to human** | Review failure is not system failure |
| Approval actions | `approve` finalizes; `edit` — the user-edited content **becomes the final report directly**; `reject` rewrites with `rejection_feedback` and resets `revisions` to zero | `AGENT_REQUIRE_APPROVAL=False` bypasses the gate |
| Reflective retry | When `query_data` returns empty, the LLM reflects and relaxes parameters (year/month/city/view) and retries, max 2 rounds | Still empty → the report honestly states the data gap |

Concurrency contract: `steps` / `knowledge_results` are declared `Annotated[list, operator.add]`; parallel-wave nodes (query_data ∥ retrieve_knowledge, isomorphic parallelism) return deltas only; the `status` key is written solely by `parse_task` ("parsed") and `generate_report`/`approval_gate` ("completed"); conditional routing reads only `parsed_intent.plan`, never `status`.

## Full Timeline of One Task

The complete message flow from clicking "Start Task" to a finalized report (SSE frame protocol and checkpoint resume included):

```mermaid
sequenceDiagram
    participant U as User (frontend)
    participant API as FastAPI /api/v1/agent
    participant G as LangGraph graph
    participant L as llm_invoker (breaker/fallback)
    participant DB as PostgreSQL (business + checkpoints)

    U->>API: POST /tasks {query}
    API->>DB: insert agent_tasks (status=running) + thread_id
    API->>G: astream(thread_id, config)
    Note over G: PostgresSaver persists a checkpoint per node
    G->>L: parse_task structured call
    L-->>G: TaskPlan
    par thought stream
        G-->>API: step/think frames (thoughts accumulate across all rounds)
    and parallel evidence
        G->>L: query_data ∥ retrieve_knowledge (isomorphic parallel)
        L-->>G: data_results / knowledge_results (delta)
    end
    G->>G: join → analyze_gis (per plan) → generate_report
    G-->>API: report_delta frames (body token stream) + report_snapshot
    G->>G: review_report tri-state
    alt pass or degraded
        G->>DB: interrupt persisted (awaiting_approval)
    else return for rewrite
        G->>G: rewrite ≤2 rounds
    end
    G-->>API: approval frame (frontend opens approval panel)
    API-->>U: SSE push + ": ping" heartbeat (15s)
    U->>API: POST /tasks/{id}/resume {approve|edit|reject}
    API->>G: Command(resume=decision) resumes from checkpoint
    G-->>API: report/error frame
    API->>DB: final state persisted + analysis_reports archived
    Note over API,DB: lost connection → orphan sweeper marks abandoned<br/>reconnect → GET /tasks/{id}/stream replays from checkpoint
```

SSE frame protocol (`data: {"type": ..., ...}`, frames separated by blank lines):

| Frame | Timing | Payload |
| --- | --- | --- |
| `step` | each node start/end | step_name, status, output summary |
| `think` | report thought-stream delta | delta text; thoughts **accumulate across all rounds per task** |
| `think_reset` | rewrite round begins | frontend clears the current thought panel |
| `report_delta` | report body delta | delta text (`LLM_STREAM_ENABLED=True`) |
| `report_snapshot` | periodic full body | entire body (for reconnect/reconciliation) |
| `approval` | approval gate reached | report draft + review opinion; frontend renders the approval panel |
| `report` | finalized | final markdown + metadata |
| `error` | node failure | message + stage; body ≥600 chars adopts the partial draft |
| `: ping` | every 15s | comment-line heartbeat preventing idle proxy disconnects |

## Tech Stack

| Layer | Technology | Version / Notes |
| --- | --- | --- |
| Web framework | FastAPI + Uvicorn | Pydantic v2 settings, SSE via `StreamingResponse` |
| Agent orchestration | LangGraph | `StateGraph` 8 nodes + `interrupt` HITL + `PostgresSaver` checkpoints |
| LLM access | OpenAI-compatible protocol | 5 providers: aliyun (Bailian) / amd / ollama / longcat / coarena |
| Database | PostgreSQL 16 | PostGIS 3.4 (SRID 4326 spatial queries) + pgvector (RAG vectors) |
| ORM / migration | SQLAlchemy + Alembic | startup-time `ensure_columns` self-healing fallback |
| Auth | bcrypt + JWT (HS256) | `token_version` revocation + 15h sliding session |
| Spatial data | GeoAlchemy2 / shapely | fire points, boundaries, buffer analysis |
| Observability | Langfuse (self-hosted, optional) | degrades to plain logging when `LANGFUSE_ENABLED=False` |
| Tool-based data source | MCP (Amap weather read-only server, optional) | auto-skips on dependency/call failure |
| Document parsing | local MinerU2.5-Pro → cloud enhancement → RapidOCR | three-level OCR fallback |

## Project Layout

```text
fire_agent_back/
├── app/
│   ├── main.py                 # FastAPI entry: 4-step lifespan + middleware stack + 8 route groups
│   ├── core/                   # cross-cutting layer
│   │   ├── config.py           #   all settings (overridable via .env)
│   │   ├── database.py         #   engine / SessionLocal / get_db
│   │   ├── security.py         #   bcrypt / JWT / token_version / get_current_user
│   │   ├── session.py          #   15h sliding session middleware (X-Token-Refresh) + boot self-check
│   │   ├── ratelimit.py        #   login throttling: IP+user 5/5min lock 15min, 20 accounts/IP/window
│   │   ├── llm.py              #   provider registry + capability matrix + circuit breakers
│   │   ├── llm_invoker.py      #   unified call layer: timeout/retry/breaker/fallback/accounting/streaming
│   │   ├── checkpointer.py     #   PostgresSaver checkpoints (HITL resume)
│   │   ├── redact.py           #   log redaction + mask_secret
│   │   ├── uploads.py          #   upload whitelist (extension + magic bytes + size)
│   │   ├── report_channels.py  #   per-task in-process queues + orphan sweeper
│   │   ├── mcp_client.py       #   Amap weather MCP (optional, auto-skip)
│   │   └── observability.py    #   Langfuse wrapper (degrades to logging)
│   ├── api/v1/routes/          # 8 route groups: auth / dashboard / query / rag / agent /
│   │                           #   report / media (vision) / admin
│   ├── agents/                 # orchestrator_agent + data / gis / rag / report agents
│   ├── workflows/              # agent_workflow.py: streamed execution + SSE emission
│   ├── services/               # query_service / rag_service / data_service
│   ├── repositories/           # fire_repository / report_repository
│   └── models/                 # 13 SQLAlchemy ORM tables
├── alembic/                    # migrations (prod); dev relies on create_all + ensure_columns
├── scripts/                    # 8 ops/import scripts (run_all_imports.py etc.)
├── tests/                      # pytest suite (8 tests incl. review tri-state, replay, dashboard fields)
├── docker-compose.yml          # backend + db + frontend (+ --profile observability: Langfuse :3000)
├── nginx.conf                  # /api SSE no-buffer 1800s · /tianditu strips Referer
├── README.md / README.en.md    # onboarding (CN / EN)
├── 后端.md / 后端.en.md        # per-module design doc (CN / EN)
└── 整体实现.md                 # full-stack walkthrough
```

## Quick Start

```bash
# Prerequisites: Python 3.11+, PostgreSQL 16 with PostGIS + pgvector extensions
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env   # fill in DATABASE_URL / JWT_SECRET / LLM keys (never committed)

uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Or with Docker Compose (three services, host ports bound to 127.0.0.1 only):

```bash
docker compose up -d --build
# optional observability stack (Langfuse at :3000)
docker compose --profile observability up -d
```

## Environment Variables

All settings live in `app/core/config.py` (`Settings(BaseSettings)`), overridable via `.env`. **All secret-typed defaults are empty strings; no secret value ever enters the repository or documentation.** Key groups:

| Group | Fields → defaults | Purpose |
| --- | --- | --- |
| Meta | `PROJECT_NAME="焰哨多Agent与可视化平台"` `VERSION="1.0.1"` `REPORT_FOOTER=…` | signature footer appended to every report |
| Environment | `ENV="development"` | production triggers boot self-check + hides docs routes |
| JWT | `JWT_SECRET=""` `JWT_ALGORITHM="HS256"` `ACCESS_TOKEN_EXPIRE_MINUTES=900` | empty default = refuses to boot in production; 900 min = 15h sliding session |
| Seed admin | `ADMIN_INIT_PASSWORD=""` | unset → production refuses to create admin (no weak password persists) |
| CORS | `CORS_ORIGINS=["http://localhost:5173","http://localhost:4173"]` | frontend origin whitelist |
| Database | `DATABASE_URL="postgresql://…@localhost:5432/fire_agent"` | business + checkpoints share one DB |
| Amap | `AMAP_KEY=""` | weather MCP source |
| LLM master | `ACTIVE_LLM_PROVIDER="aliyun"` | one of aliyun/amd/ollama/longcat/coarena |
| Bailian | `LLM_API_KEY=""` `LLM_API_BASE=""` `LLM_MODEL="qwen-plus"` `EMBEDDING_MODEL="qwen3.7-text-embedding-flash"` | embeddings pinned to Bailian |
| Vision/speech | `VISION_PROVIDER="aliyun"` `VISION_MODEL="qwen-vl-plus"` `ASR_MODEL="qwen3-asr-flash"` `TTS_PROVIDER="aliyun"` `TTS_MODEL="qwen3-tts-flash"` | providers switchable aliyun/amd |
| OCR | `OCR_PROVIDER="local"` `OCR_MODEL="MinerU2.5-Pro"` | first tier of the OCR fallback chain |
| AMD | `AMD_API_KEY=""` `AMD_API_BASE="https://developer.amd.com.cn/radeon/v1"` `AMD_MODEL="DeepSeek-V4-Flash"` | — |
| Ollama | `OLLAMA_API_BASE="http://localhost:11434/v1"` `OLLAMA_MODEL="qwen2.5:7b"` | no key needed |
| LongCat | `LONGCAT_API_KEY=""` `LONGCAT_API_BASE="https://api.longcat.chat/openai"` `LONGCAT_MODEL="LongCat-2.5-Preview"` | LLM only |
| coarena | `COARENA_API_KEY=""` `COARENA_API_BASE="https://coarena.ai/api/v1"` `COARENA_MODEL="gemini-3-8-flash"` | catalog fetched live |
| Time window | `QWEN3_8_FLASH_START/END=""` | availability window for a specific model, empty = unlimited |
| RAG | `KB_UPLOAD_DIR="data/knowledge_base"` `KB_CHUNK_SIZE=500` `KB_CHUNK_OVERLAP=50` `KB_TOP_K=5` | chunk / recall parameters |
| Rerank | `RERANK_ENABLED=True` `RERANK_MODEL="qwen3.7-text-rerank"` | uses `LLM_API_KEY`; degrades to RRF |
| Agent | `AGENT_REQUIRE_APPROVAL=True` `LLM_STREAM_ENABLED=True` `PREFERENCES_ENABLED=True` | HITL / streaming / preference-memory switches |
| Observability | `LANGFUSE_ENABLED=False` `LANGFUSE_HOST="http://localhost:3000"` `LANGFUSE_PUBLIC_KEY/SECRET_KEY=""` | off or keyless → plain logging |
| MCP | `MCP_ENABLED=True` | Amap weather read-only server; auto-skips on failure |
| Red-team eval | `GAUNTLET_CHAOS=False` `GAUNTLET_FAULTS_PATH=""` `GAUNTLET_SEED=42` `GAUNTLET_SYS_CANARY=""` | eval harness only; the in-orchestrator hooks are intentionally disabled — zero impact on the normal service |

## API Overview (58 Endpoints)

Uniform envelope `{code, message, data}`; everything except register/login requires `Authorization: Bearer <JWT>`; user-owned data (history/reports/KB/tasks) is strictly isolated by `user_id`, admins see all.

**Auth `/api/v1/auth`** (`auth.py`)

| Method | Path | Description |
| --- | --- | --- |
| POST | `/register` | register (unique username, bcrypt hash) |
| POST | `/login` | login, throttled by `ratelimit`: 5 failures per (IP+username) in 5 min locks 15 min; ≤20 accounts per IP per window (credential stuffing defense) |
| POST | `/logout` | logout: `token_version += 1` revokes every session |
| GET / PUT | `/me` | read / update profile |
| PUT | `/me/password` | change password (old password verified; all old sessions revoked) |

**Intelligent Query `/api/v1/query`** (`query.py`)

| Method | Path | Description |
| --- | --- | --- |
| POST | `/parse` | LLM intent parsing → structured params (history/predict/summary + year/month/city/view) |
| POST | `/execute` | parse + SQL execution + narrative; success persists history (dedup per user per text, full result stored for replay) |
| GET | `/history`, `/history/{id}` | history list / detail (per user) |
| DELETE | `/history`, `/history/{id}` | bulk clear / single delete |

**Dashboard `/api/v1/dashboard`** (`dashboard.py`)

| Method | Path | Description |
| --- | --- | --- |
| GET | `/history-fires` | historical fire points GeoJSON (filters: year/month/city/level) |
| GET | `/predict-risks` | predicted fire-risk GeoJSON (GTWR 2025–2026) |
| GET | `/summary` | dashboard summary stats (counts/distribution/five-level shares) |

**Knowledge Base `/api/v1/rag`** (`rag.py`)

| Method | Path | Description |
| --- | --- | --- |
| POST | `/ask`, `/ask/stream` | RAG QA (full body / SSE streamed) |
| POST | `/documents` | upload document (txt/md/docx/pdf whitelist) → parse → chunk → embed → store |
| GET | `/documents`, `/documents/{id}/content`, `/documents/{id}/file` | list / content preview / original download |
| DELETE | `/documents/{id}` | delete document and all chunks |
| GET/DELETE | `/history`, `/history/{id}` | QA history management |

**Agent `/api/v1/agent`** (`agent.py`)

| Method | Path | Description |
| --- | --- | --- |
| POST | `/tasks` | start task (task row + thread_id, graph runs in background) |
| GET | `/tasks/{id}/stream` | SSE subscription (frame protocol above; reconnect replays from checkpoint) |
| POST | `/tasks/{id}/resume` | HITL decision: `approve` / `edit` / `reject` (with feedback) |
| GET | `/tasks`, `/tasks/{id}` | task list / detail (with steps trace) |
| POST | `/tasks/{id}/cancel`, `/tasks/{id}/retry` | cancel / retry |
| DELETE | `/tasks/{id}` | delete task |
| GET | `/capabilities` | provider capability matrix & availability |
| GET | `/status` | orchestrator runtime status |

**Report Center `/api/v1/reports`** (`report.py`)

| Method | Path | Description |
| --- | --- | --- |
| GET | `/list`, `/{id}` | list / detail |
| POST | `/generate` | standalone report generation (no agent pipeline) |
| GET | `/export/{id}` | export md / html |
| DELETE | `/{id}` | delete |

**Vision & Speech `/api/v1/vision`** (`media.py`)

| Method | Path | Description |
| --- | --- | --- |
| POST | `/analyze` | upload image → vision model fire recognition → vision_history |
| GET/DELETE | `/history`, `/history/{id}`, `/image/{id}` | recognition history / original image |
| POST | `/audio/transcriptions` | ASR speech-to-text (qwen3-asr-flash) |
| POST | `/audio/speech` | TTS text-to-speech (qwen3-tts-flash) |

**Administration `/api/v1/admin`** (`admin.py`; file-level fail-closed: non-admin role → whole file 403)

| Method | Path | Description |
| --- | --- | --- |
| GET / POST | `/config` | runtime config read / hot update (secret fields echoed via `mask_secret`) |
| POST | `/test/db`, `/test/llm` | database / LLM connectivity tests |
| GET | `/llm/models`, `/model-status` | model catalog / per-provider health & breaker states |
| GET | `/bailian/quota` | Bailian model catalog & quota |
| GET | `/status`, `/logs` | system health / runtime logs |

## LLM Multi-Provider Access

- **Registry**: `llm.py` maps 5 providers × 6 capabilities (llm / vision / embedding / rerank / asr / tts). Embeddings are pinned to Bailian; the rest follow `*_PROVIDER` settings.
- **Unified call layer** `llm_invoker.py`: per-call timeout on a thread pool → retry 3 times (1s/2s/4s backoff) → per-provider circuit breaker (`threshold=3, cooldown=60s`, half-open probe) → provider fallback chain `[ACTIVE_LLM_PROVIDER] + (aliyun, amd, ollama, longcat, coarena)` → token accounting per call. Streaming (`stream_llm`) shares the same breaker accounting.
- Default models: `qwen-plus` (LLM), `qwen-vl-plus` (vision), `qwen3.7-text-embedding-flash` (embeddings), `qwen3.7-text-rerank` (rerank), `qwen3-asr-flash` (ASR), `qwen3-tts-flash` (TTS), `MinerU2.5-Pro` (local OCR), `DeepSeek-V4-Flash` (AMD), `qwen2.5:7b` (Ollama), `LongCat-2.5-Preview` (LongCat), `gemini-3-8-flash` (coarena).

## RAG Knowledge Base

Upload (whitelist validation) → document parsing with the OCR fallback chain (local MinerU2.5-Pro → cloud enhancement → RapidOCR) → 500-char chunks with 50-char overlap → Bailian embeddings → pgvector top-`KB_TOP_K` recall → `qwen3.7-text-rerank` precision re-ranking (falls back to RRF fusion on failure) → streamed answer with citations. QA history is persisted per user.

## Vision & Speech

Fire recognition uses the qwen-vl series (provider switchable aliyun/amd); recognition history stores results and original images. ASR/TTS run on `qwen3-asr-flash` / `qwen3-tts-flash`.

## Data Model

13 tables (SQLAlchemy ORM): users, query_history, fire_points, predicted_risk, region_boundary, emergency_resource, analysis_reports, agent_tasks, agent_task_steps, kb_documents, kb_chunks, vision_history, rag_history. User-owned tables carry `user_id` and are filtered per request; deleting a user (admin) cascades to all owned rows plus task steps and KB chunks.

## Security Design

| Mechanism | Implementation |
| --- | --- |
| Password & tokens | bcrypt hashing; JWT HS256 with `sub` + `tv` (token_version snapshot); revocation on logout/password change |
| Sliding session | `SlidingSessionMiddleware` (pure ASGI, zero buffering): re-signs `sub`/`tv` only, 15h idle expiry, delivered via `X-Token-Refresh` (CORS-exposed) |
| Login throttling | in-process memory: 5 failures/(IP+username)/5min → 15min lock; ≤20 accounts per IP per window |
| Admin guard | file-level fail-closed on `admin.py` — non-admin role gets 403 for the whole file |
| Uploads | whitelist: extension + magic bytes + size |
| Log hygiene | outbound logs via `redact`; config echo via `mask_secret` |
| Boot self-check | production refuses to start on missing/weak/placeholder `JWT_SECRET`; production hides `/docs`, `/redoc`, `/openapi.json` |

## Observability

Optional self-hosted Langfuse (`LANGFUSE_ENABLED`, compose profile `observability`, UI at :3000). Disabled or keyless → structured plain logging. Every agent step is persisted to `agent_task_steps` for full replay in the task detail view.

## Testing & Scripts

```bash
pytest            # 8 tests: auth flow, query parse fallback, review tri-state,
                  # report replay, dashboard summary fields, SSE watchdog, uploads, throttling
python scripts/run_all_imports.py   # plus 7 more ops scripts (data import, maintenance)
```

## Deployment

- `docker-compose.yml`: three services — backend (:8000), postgres (+PostGIS+pgvector), frontend (:8080); **all host ports bound to 127.0.0.1**; `--profile observability` adds Langfuse (:3000).
- `nginx.conf`: `/api` reverse proxy with `proxy_buffering off` and 1800s read timeout (SSE survival); `/tianditu` tile proxy stripping `Referer` (Tianditu 403s otherwise); gzip; SPA fallback.
- Lifespan startup is idempotent: create tables → self-heal missing columns → seed admin → recover interrupted tasks.

## Related Documents

| Document | Content |
| --- | --- |
| [后端.en.md](后端.en.md) | per-module design doc (EN) |
| [后端.md](后端.md) | per-module design doc (CN, most detailed) |
| [整体实现.md](整体实现.md) | full-stack walkthrough (CN) |
| [AGENT_UPGRADE_PLAN.md](AGENT_UPGRADE_PLAN.md) | evolution plan |
| [Frontend README](../fire_agent_front/README.en.md) | frontend overview (EN) |
