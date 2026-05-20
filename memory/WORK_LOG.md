# Lexy AI Workflow Platform — Work Log

Detailed, chronological record of what was actually built and verified.
Source: MCP `evidence_summary` fields and direct memory of the prior session.
Read this when you need to know **why** something is the way it is.

The MCP tree calls things "Part / Phase / Step". Each Step block below
records: id, title, status, what got built, files touched, how it was
verified.

---

## Part 1 — Foundation Skeleton  (DONE)

### Phase 1.1 Project skeleton

#### Step 8313216d922e4e90b13caaf563c21bec — Frontend skeleton  (DONE)
- Title: Frontend project scaffold (React + TS + Vite + Tailwind + Zustand).
- Created `frontend/` with pinned versions: react 18.3.1, vite 5.4.10,
  reactflow 11.11.4, zustand 4.5.5, tailwindcss 3.4.14, axios 1.7.7,
  react-router-dom 6.26.2, typescript 5.6.2.
- Files: `package.json`, `tsconfig.json`, `vite.config.ts` (proxy
  `/api` -> `127.0.0.1:8000`, alias `@` -> `src`), `tailwind.config.js`,
  `postcss.config.js`, `index.html`, `src/main.tsx`, `src/index.css`,
  `src/App.tsx` with top-nav `NavLink`s for all routes, `src/api/client.ts`
  (axios baseURL `/api`, `getHealth`), `src/store/useAppStore.ts`,
  placeholder pages for Home / Providers / McpTools / Skills / Runs /
  RunDetail / WorkflowEditor / Settings.
- Verified: `npm install` (212 packages), `npm run build` (tsc -b + vite
  build) green, dist sizes ok.

#### Step 3b223e1cc9974011b37395c970fccb52 — Backend skeleton  (DONE)
- Created `backend/` with Python 3.11 + FastAPI 0.115.4 + Pydantic 2.9.2 +
  SQLAlchemy 2.0.36 + pydantic-settings + uvicorn + cryptography + PyYAML
  + alembic + jsonschema.
- Files: `requirements.txt`, `pyproject.toml`, `config.yaml`, `README.md`,
  `.gitignore`, `app/__init__.py`, `app/main.py` (`create_app`, lifespan
  ensuring dirs and `init_db`, `CORSMiddleware` for `127.0.0.1:5173`/
  `localhost:5173`), `app/api/router.py` (api_router prefix `/api`),
  `app/api/health.py`, `app/core/config.py` (Settings via pydantic-settings,
  loads YAML, env prefix `LEXY_`, `data_path`, `workspace_path`,
  `ensure_directories`), `app/db/session.py`, `app/db/base.py` (DeclarativeBase
  + TimestampMixin), `app/db/init_db.py`.
- Verified: `from app.main import app` succeeds; routes include `/`,
  `/api/health`, `/docs`, `/openapi.json`. TestClient `GET /api/health`
  returns `200` with `status=ok` and `workspace_dir` resolving inside the
  backend dir.

#### Step c9e533e1f5764b5f9dddb487a4aba741 — SQLite + Alembic groundwork  (DONE)
- `backend/app/db/{base.py,session.py,init_db.py}` +
  `backend/app/models/system.py` + `backend/alembic.ini` +
  `backend/alembic/env.py`. Switching DB engine only requires
  `LEXY_DATABASE_URL` (or `config.yaml`).
- Verified: `python -c "from app.db.init_db import init_db; init_db()"`
  prints `tables: ['system_settings']`.

#### Step 942e2257f45f44e78cae89b3f54efcd3 — workspace_dir sandbox  (DONE)
- Wired `Settings.workspace_path` -> `Settings.ensure_directories()` at
  boot. `app/core/workspace.py` provides the sandbox utility used by
  filesystem/shell/browser tools later.
- Verified by smoke test: legal paths resolve; `..` and absolute out-of-tree
  paths are rejected.

### Phase 1.2 Front-back integration

#### Step 7dd8e6ab7ddb448a8d762b5e6253279c — `/api/health`  (DONE)
- `backend/app/api/health.py` returns `{status, version, workspace_dir,
  app_name, environment}`. TestClient verified.

#### Step d5774df644014613906280e8a9dc05b6 — Frontend integration  (DONE)
- Frontend `axios` client + TS types + Zustand store + `useBackendHealth`
  hook + `HealthBadge` in top nav. Vite proxies `/api` -> `127.0.0.1:8000`.
  FastAPI CORS allows the two Vite origins. Verified: build green, curl
  preflight + GET return correct CORS headers, browser shows "backend
  online v0.1.0".

#### Step d9773a2897d0467194fac8826eadf02e — One-shot dev scripts  (DONE)
- `dev.bat`, `dev.sh`, `setup.bat` at repo root. `setup.bat` creates
  `backend/.venv`, installs requirements, runs `init_db`, then
  `npm install`. `dev.bat` starts uvicorn + Vite in parallel; `dev.bat
  stop` kills them.

---

## Part 2 — Provider & Model management  (DONE)

### Phase 2.1 Provider CRUD + crypto

#### Step c51d4d75b9bc424ba324ad3dd02dbbaf — Provider CRUD API  (DONE)
- `backend/app/models/provider.py` defines `Provider` and `Model` ORM
  with cascade delete.
- `backend/app/schemas/provider.py` defines Pydantic v2 schemas with
  `ConfigDict(protected_namespaces=())` (silences `model_*` warnings).
- `backend/app/services/provider_service.py` centralises encryption and
  serialisation.
- `backend/app/api/providers.py` + `models.py` register the routes.
  Mounted via `backend/app/api/router.py` under `/api`.
- Verified: HTTP smoke against uvicorn on `127.0.0.1:8801` returned 201
  create with masked `api_key_hint sk-t********cdef`, 200 update, 204
  delete with empty body, 200 list empty after delete.

#### Step 29fb31c7515c484aae2435e895c3538a — API Key encryption  (DONE)
- `backend/app/core/crypto.py` uses cryptography Fernet.
  `Settings.encryption_key` drives material; if blank, a key file is
  auto-generated under `data_dir/.fernet_key` on first use.
- `encrypt_api_key` writes to `providers.api_key_encrypted` (Text).
  `decrypt_api_key` is only called from `get_provider_api_key` inside the
  service layer (used by adapters). `mask_api_key` returns
  `sk-XXXX********YYYY` for the `api_key_hint` exposed via the API.
- Verified end-to-end: `api_key_encrypted` is never echoed; `api_key_hint`
  is `sk-t********cdef`; `has_api_key` reflects state; PUT with empty
  string clears the stored token.

#### Step 2c0e5365a4584f5aa0fc58eab7a361f8 — Provider settings page  (DONE)
- `frontend/src/api/types.ts` mirrors backend Provider/Model schemas.
- `frontend/src/api/client.ts` adds `listProviders`, `getProvider`,
  `createProvider`, `updateProvider`, `deleteProvider`, `testProvider`,
  `fetchProviderModels`, `listModels`, `createModel`, `updateModel`,
  `deleteModel`.
- `frontend/src/pages/ProvidersPage.tsx`: table with Name / Type / Base
  URL / masked API key hint / model count / enabled badge + per-row
  Test/Edit/Delete. Create + Edit share modal with client-side validation;
  api_key field is `type=password` and on edit is shown as a placeholder
  hint (empty input keeps stored key).
- Verified: `npx tsc --noEmit` clean.

### Phase 2.2 Provider adapters

#### Step 58b17ac1e1e04a15b896c5a0e711032d — OpenAI Compatible adapter  (DONE)
- `backend/app/adapters/openai_compatible.py`: POST `{base_url}/chat/
  completions` with `Authorization: Bearer api_key`. Neutral `ChatRequest`
  serialised into `model+messages+temperature+top_p+max_tokens+stream` and
  `tools`. `system` prepended as `role=system` message. Tool calls parsed
  back into `ChatToolCall` via `_parse_tool_calls`. Default
  `reasoning_effort` mapping kicks in when `reasoning_enabled=True` and
  model has no `provider_parameter_mapping`. `list_models` tolerates both
  `{data:[...]}` envelope and bare list. `ping` uses `list_models` for
  connectivity.
- Verified: httpx MockTransport — chat payload includes `role=system` at
  index 0, headers carry `Bearer sk-test`, max_tokens forwarded,
  `response.text` and `finish_reason` parsed; `reasoning_enabled=True` with
  default mapping injects `reasoning_effort=high` at top level; list_models
  returns gpt-4o-mini and gpt-3.5-turbo (ignoring rows without id);
  ping with HTTP 401 returns `ok=false` and detail mentioning 401.

#### Step 1dfe93fb3b4b47afbaf288fb8ded2153 — Anthropic Compatible adapter  (DONE)
- `backend/app/adapters/anthropic_compatible.py`: POST `{base_url}/messages`
  with `x-api-key` header and `anthropic-version: 2023-06-01`. Neutral
  ChatRequest split: system content hoisted to top-level `system` (merging
  any `role=system` entries); remaining turns become role+content blocks of
  `{type:text}`. Tools mapped to `{name, description, input_schema}`.
  `thinking_budget_tokens > 0` with no explicit mapping falls back to
  `{thinking:{type:enabled, budget_tokens:N}}` via
  `apply_parameter_mapping(format='anthropic_thinking')`. `list_models`
  requires `model_list_endpoint` and otherwise raises `AdapterError` with
  a clear message; `ping` falls back to a minimal `/messages` probe
  (`max_tokens=1`) when no endpoint is configured.
- Verified: MockTransport — `x-api-key`+`anthropic-version` headers,
  `system` top-level field, `max_tokens` forwarded, `thinking={type:enabled,
  budget_tokens:4096}` present, `tools[0].name=search`. `list_models`
  without endpoint raises with the right message.

#### Step 1aa43e7d594842f9887ee9d321035d22 — provider_parameter_mapping  (DONE)
- `backend/app/adapters/parameter_mapping.py`:
  `apply_parameter_mapping(payload, mapping, knobs, only=None)`. Each entry
  has `field` (dotted path), `from` (which neutral knob to read), `format`
  (`passthrough|anthropic_thinking|openai_reasoning_effort|int|bool|
  string`), and an optional `when` gate. `_set_at_path` handles nested
  injection like `extra.reasoning_effort`. Both adapters consume the same
  helper. Per-model mapping in providers API allows opt-in fields without
  code changes.
- Verified: gating works, anthropic_thinking format wraps integers into the
  expected dict.

#### Step 44a19b321dd4453ba2f4f05147c65238 — `/providers/{id}/test`  (DONE)
- `backend/app/api/providers.py` route now decrypts the stored key, builds
  `AdapterContext` via `build_context`, and calls `adapter.ping(ctx)`.
  Result wrapped in `ProviderTestResult` with `ok`, `detail`, `latency_ms`
  (around the asyncio.run boundary), and `model_count`. Adapter exceptions
  become `ok=false` with human-readable `detail`. Missing `api_key`
  returns "No API key configured" without making a network call.
  `asyncio.run` bridges the async adapter from sync FastAPI route.

### Phase 2.3 Model management

#### Step e3677af05ca443ac986dfb8f34154bc8 — `/providers/{id}/fetch-models`  (DONE)
- POST endpoint calls `adapter.list_models(ctx)` and persists each new
  model name as a `Model` row via `provider_service.create_model`.
  Existing names skipped (uniqueness enforced by `uq_model_provider_name`).
  Returns `FetchModelsResult { ok, detail, fetched, saved, skipped, models }`.
  AdapterError for missing endpoint surfaces unchanged.

#### Step a466e72aa5fc4f279ea52e37a727872a — Model CRUD  (DONE)
- `backend/app/api/models.py` and `backend/app/services/provider_service.py`
  expose Model CRUD: GET/POST `/api/models`, GET/PUT/DELETE
  `/api/models/{id}` with optional `?provider_id=` filter.
- Uniqueness on `(provider_id, name)` at DB level (`uq_model_provider_name`),
  surfaced as HTTP 409 on conflict. `capabilities`, `default_parameters`,
  `provider_parameter_mapping` stored as JSON columns. `is_default=True`
  auto-clears the flag on other models for the same provider via
  `_clear_other_defaults`. `ModelCreate`/`ModelUpdate` schemas use
  `ConfigDict(from_attributes=True)`.
- Verified: end-to-end smoke against uvicorn confirmed POST /models 201
  with capabilities `{text:true, vision:true, tool_calling:true}`,
  GET /models?provider_id=... returns the entry, DELETE returns 204.

#### Step fbbb2cb311b34130847827709f00c3f8 — Model UI  (DONE)
- `frontend/src/components/ProviderModelsPanel.tsx`: per-provider models
  panel embedded as expandable row in `ProvidersPage`. Lists models with
  inline capability badges (text vision tool_calling json_mode reasoning
  streaming image_generation audio_generation video_generation, mapped to
  short Chinese labels), shows is_default + enabled state pills. Users
  can: auto-fetch via POST /providers/{id}/fetch-models with
  success/error message; manually add a model with name + display_name +
  capability checkbox grid; edit existing; delete with confirmation.
  Expand button added to ProvidersPage.tsx through a Fragment + `isOpen`
  state. `npx tsc --noEmit` clean.

---

## Part 3 — Workflow editor  (in progress)

### Phase 3.1 Data + Home page  (DONE)

#### Step 99aff2037cfb40d998556d6afe57dd3c — Workflow CRUD API  (DONE)
- `backend/app/models/workflow.py` (Workflow ORM with JSON columns for
  nodes/edges/variables and auto-generated `wf_*` id), Pydantic schemas in
  `backend/app/schemas/workflow.py` with `WorkflowSummary` including
  `node_count`/`edge_count`/`last_run_status` placeholders, service layer
  in `backend/app/services/workflow_service.py` with auto-version-bump on
  structural change, FastAPI router `backend/app/api/workflows.py` wired
  into `/api`.
- Verified: HTTP smoke covered list/create/get/update-meta/update-
  structural/list-summary/404/delete/list-final and reported ALL OK.

#### Step 85423e328d5746c0baeca13d36e1dc50 — Home page  (DONE)
- `frontend/src/pages/HomePage.tsx` (req.md §6.1): status banner, workflow
  card grid (id/version/description/node_count/edge_count/timestamps/
  last_run badge + Edit/Run/Delete), create-workflow modal that POSTs and
  navigates to the editor, Provider/MCP/Skill/Settings quick-link tiles,
  recent-runs placeholder.
- Verified end-to-end via Puppeteer browser (create flow + card render)
  and curl (DELETE 204, list emptied).

### Phase 3.2 Canvas core  (in progress)

#### Step c0fbb1f0ef4a4057ba526d7747e822d9 — React Flow canvas + node library  (DONE)
- New files (`frontend/src/canvas/`):
  - `nodeCatalog.ts` — 10 NodeKind types from req.md §6.2.2 (input,
    agent, skill, mcp_tool, condition, loop, transform, human_review,
    file_output, output) with `NodeKindMeta` (label, description, accent
    Tailwind classes, icon, defaultName). Exports `NODE_CATALOG`,
    `getNodeKindMeta`, `NODE_DRAG_MIME = 'application/x-lexy-node-kind'`.
  - `WorkflowNodeCard.tsx` — Shared React Flow custom node renderer.
    Exports `WorkflowNodeData` interface (`{kind, name, description?,
    enabled?}`), `WorkflowNodeCard` memoized component with Top input +
    Bottom output handles, accented header, optional description.
    Exports `NODE_TYPE_KEY = 'workflow_node'` and `nodeTypes` map.
  - `NodeLibrary.tsx` — Left sidebar (w-64) with all 10 catalog entries
    as draggable cards. Sets DataTransfer with both `NODE_DRAG_MIME` and
    `text/plain` fallback. Optional `onAdd` callback for click-to-add.
  - `WorkflowCanvas.tsx` — React Flow integration. Background grid +
    Controls + MiniMap (color-mapped per node kind via accent classes).
    Uses `useNodesState`/`useEdgesState`. Drag-drop handler:
    `screenToFlowPosition({clientX, clientY})` to materialize new nodes
    with id `node_<timestamp>_<rand>`. `defaultEdgeOptions: smoothstep,
    stroke #94a3b8`. Imports `useState` correctly at top.
- Rewrote `frontend/src/pages/WorkflowEditorPage.tsx`:
  - Top action bar with Save (active when dirty), Import/Export/Debug/
    Run placeholders (disabled with "即将推出" / "待执行引擎接入" tooltips).
  - Body: `NodeLibrary` (left) + `ReactFlowProvider`-wrapped
    `WorkflowCanvas` (center) + node-config aside (right, w-80) + 32px
    run-log dock (bottom).
  - Loads workflow via `getWorkflow()`, bridges WorkflowNode/WorkflowEdge
    to/from React Flow using `toFlowNode`/`fromFlowNode`/`toFlowEdge`/
    `fromFlowEdge`. Save calls `updateWorkflow`. Selection state shows
    kind, ID, name in right panel. `toFlowNode` handles missing position
    with grid fallback. `fromFlowEdge` maps `sourceHandle` ->
    `source_handle`.
- Bugs fixed during this Step:
  - Initial WorkflowCanvas had `import { useState } from 'react'` at the
    bottom; merged into top import block.
  - Removed unused `NodeKind` import from `WorkflowEditorPage.tsx`.
- Verified: `tsc` exit 0, clean.
- Browser e2e at `http://127.0.0.1:5173/workflows/wf_65f86aa3b935`
  confirmed all UI panels render: top bar with workflow name + ID +
  version + Save/Import/Export/Debug/Run buttons; left library with all
  10 node types (IN/AI/SK/MC/IF/LP/TR/HR/FO/OUT) and accent colors;
  canvas with grid + Controls + MiniMap; right config panel "Select a
  canvas node to edit"; bottom log dock "节点 0 · 连线 0".

#### Step dd5be881e41943e6810973003c4c8ec7 — drag/connect/delete/copy/move  (in progress, 10%)
- Code on disk, tsc clean (browser e2e + MCP done flip pending).
- What was built (session 2026-05-17T03:21-03:32):
  - Rewrote `frontend/src/canvas/WorkflowCanvas.tsx` as a
    `forwardRef<WorkflowCanvasHandle, WorkflowCanvasProps>` component.
    Exposed imperative handle `{ deleteNode(id), duplicateNode(id) }` so
    the parent (editor page) can act on the selected node without
    mirroring canvas state.
  - Added `deleteKeyCode={['Delete','Backspace']}` to `<ReactFlow>`.
  - Wired `onNodesDelete` / `onEdgesDelete` to propagate dangling-edge
    cleanup + parent `onChange` (so dirty flag flips).
  - Added selection tracking via `onSelectionChange` (`selectedNodeIds`,
    `selectedEdgeIds`).
  - Implemented `deleteNodeIds` / `deleteEdgeIds` helpers that strip
    nodes + dangling edges and notify parent.
  - Implemented `duplicateNodeById`: clones `data`, mints new id with
    `node_<ts>_<rand>` pattern, offsets by `+24,+24`, appends " 副本"
    to the name, clears `selected`.
  - Added Ctrl+D / Cmd+D shortcut for duplicate (skipped when typing in
    INPUT / TEXTAREA / SELECT / contentEditable).
  - Added canvas overlay toolbar (top-right, `z-10`) with Delete +
    Duplicate buttons. Visible only on selection. Shows "已选 N 个节点"
    or "已选 N 条连线" label.
  - Updated `frontend/src/pages/WorkflowEditorPage.tsx`:
    - Added `useRef<WorkflowCanvasHandle>` and attached to the canvas.
    - Added Delete / Duplicate buttons in the right config panel (under
      type + ID + name section) that call into the canvas via the ref.
    - Refreshed empty-state hint to mention Delete + Ctrl+D.
- Files touched (uncommitted on disk):
  - `frontend/src/canvas/WorkflowCanvas.tsx` (~400 lines).
  - `frontend/src/pages/WorkflowEditorPage.tsx`.
- Verified: `node tsc --noEmit` exit 0.
- Pending before flipping the Step to done:
  1. Browser e2e on `http://127.0.0.1:5173/workflows/<wfId>` covering
     all five sub-features (drag-add, connect, delete-via-key, delete-
     via-button, duplicate-via-key, duplicate-via-button, save+reload
     persistence).
  2. MCP `add_evidence` (file paths + screenshot note).
  3. MCP `update_status status=done evidence_summary='...'` on
     `dd5be881e41943e6810973003c4c8ec7` (ASCII English only).
  4. `set_current_focus` to `1425eaf7f79243e58448c9033c2ed27f`.
- See HANDOFF.md §3 + §7 for the exact resume-here plan.

#### Step 1425eaf7f79243e58448c9033c2ed27f — zoom/pan/positions/auto-layout  (NOT STARTED)
- Items 7-9 (zoom, pan, save positions) are largely free from React Flow
  + the existing save bridge. Auto-layout is the new piece — install
  `dagre` and write a top-to-bottom layout pass that updates
  `flowNodes` positions.

### Phases 3.3 / 3.4 — NOT STARTED
- 3.3 four Steps (AI Agent panel, provider capability probe, other-node
  panels, bottom log dock + top buttons).
- 3.4 two Steps (export JSON, import + validation).

---

## Part 4 / Part 5 / Part 6 / Part 7 / Part 8 — NOT STARTED

See `memory/PROJECT_STATE.md` for the full id table. Implementation order
is fixed by the user; do not skip ahead.

---

## Side state worth knowing

- A test workflow `wf_65f86aa3b935` named "画布测试" was created during
  Step c0fbb1f0 verification. Still in DB; safe to delete via `DELETE
  /api/workflows/wf_65f86aa3b935` or keep for further canvas testing.
- `_server_workflows.log` at repo root and `backend/_dev_be.{log,err.log}`
  are dev-server logs; safe to delete.
- `key` file at repo root: previous experiment; check before deleting.
- `backend/app/api/router.py` is the open editor tab — was being edited
  while Phase 3.2 work was happening. Last seen state is unchanged from
  the Phase 2 wiring.

---

## Verified counts (from MCP at session end)

- 8 Parts, 22 Phases, 85 Steps total.
- 20 Steps `done`, 1 `in_progress`, 64 `planned`, 0 blocked, 0 review.
- Project progress: 29.27% (rolled up by MCP).
