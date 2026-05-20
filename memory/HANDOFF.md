# Lexy AI Workflow Platform — Hand-off Document

> **Read this first.** It is the single entry point for the next agent. After
> reading this you should be able to resume work without re-reading the entire
> repo. For deeper details, follow the links to the other files in this
> `memory/` folder.

---

## 1. Mission (do not paraphrase)

Build the complete **Lexy AI Workflow Platform** strictly according to
`f:/projects/lexy_workflow/req.md` (the authoritative spec).

The user's verbatim instruction (kept in Chinese on purpose):

> 'req.md' 为核心需求文档。根据 skill:agent-project-console，可以感知项目规
> 划好的实现路线并实时更新其状态。确认了解项目与项目规划后，开始逐项完成任
> 务。在完成MVP验收前无需停下。必要时，调用subagent。始终严格遵守MCP：
> agent-project-console 中已规划好的技术路线。不要一次性着眼于整体，而是每
> 次只完成一个phase，并严格按step完成任务。每一次开始、完成、检查、验收
> step，均需要更新同步（使用MCP中的tool）。

Translation in spirit: work the MCP-planned roadmap **one Phase at a time,
one Step at a time**. For every Step, you MUST update MCP at start / progress
/ done / blocker / focus. The MVP definition of done is in req.md §19 + §21.
The final acceptance ends with the built-in **AI Video Creation template**
producing a playable MP4.

---

## 2. Project metadata

- **Working directory:** `f:/projects/lexy_workflow`
- **Spec:** `f:/projects/lexy_workflow/req.md`
- **MCP server:** `agent-project-console` (skill must be activated each
  session via `use_skill agent-project-console`)
- **MCP project_id:** `047148d3e4c74b128177a29a84ec4fbf`
- **Project name in MCP:** `Lexy AI Workflow Platform`
- **MCP layout:** 8 Parts / 22 Phases / 85 Steps
- **Active agent:** `cline`

> ⚠️ **Important MCP encoding rule:** The MCP server runs on Windows under
> cp936 and **cannot encode non-BMP / non-CJK Unicode (e.g. surrogates,
> emoji)**. All `update_status`, `add_evidence`, `update_node`,
> `set_current_focus`, `create_checkpoint` arguments **MUST be ASCII-only
> English**. Existing Chinese titles in the tree are pre-seeded by the human
> and were created server-side; you do not need to mirror them. Always write
> your own evidence/reason strings in plain ASCII English.

---

## 3. Where you are right now

**Current MCP focus node:** `dd5be881e41943e6810973003c4c8ec7`
- Part 3 → Phase 3.2 → Step 2: "Implement drag-add / connect / delete-node /
  delete-edge / copy / move" (req.md §6.2.1 items 1-6).
- Status in MCP: `in_progress`, progress = 10 (server side, not yet bumped).
- Local code state: ~80% complete. tsc clean. Browser e2e + MCP done flip
  pending.

**What is already implemented for this Step:**
- Drag-add from library: DONE via `WorkflowCanvas.onDrop` + `NodeLibrary`.
- Connect (edge add): DONE via React Flow `addEdge` in `onConnect`.
- Move node: DONE (React Flow default behaviour).
- Delete node / delete edge: DONE (code on disk, not yet browser-verified).
  - `WorkflowCanvas` now uses `deleteKeyCode={['Delete','Backspace']}`.
  - `onNodesDelete` / `onEdgesDelete` propagate to parent via `onChange`.
  - Overlay toolbar (top-right of canvas) shows Delete + Duplicate buttons
    when something is selected.
  - Right config panel now has explicit Delete/Duplicate buttons that talk
    to the canvas via the new imperative handle (see below).
- Duplicate: DONE (code on disk).
  - Ctrl+D / Cmd+D shortcut, ignored when typing in inputs/textareas.
  - Overlay button visible on single-node selection.
  - Right config panel button.
  - Implementation: clones `data`, generates new id with the
    `node_<ts>_<rand>` pattern, offsets position by `+24,+24`, appends
    " 副本" to the name, and clears `selected` flag.

**New: imperative canvas handle.** `WorkflowCanvas` is now a
`forwardRef<WorkflowCanvasHandle, ...>` component exposing
`{ deleteNode(id), duplicateNode(id) }`. Parent components grab a
`useRef<WorkflowCanvasHandle>` and call into the canvas without mirroring
its internal state. See `frontend/src/canvas/WorkflowCanvas.tsx` and the
`canvasRef` usage in `frontend/src/pages/WorkflowEditorPage.tsx`.

**Files touched in this Step's session (uncommitted on disk):**
- `frontend/src/canvas/WorkflowCanvas.tsx` (rewritten as forwardRef + new
  delete/duplicate logic + selection state + Ctrl+D handler + overlay
  toolbar markup).
- `frontend/src/pages/WorkflowEditorPage.tsx` (added `useRef`, imported
  `WorkflowCanvasHandle`, attached `ref={canvasRef}` to the canvas, added
  Delete/Duplicate buttons in the right config panel, refreshed the empty-
  state hint to mention Delete / Ctrl+D).

**Pending before flipping the Step to done:**
1. Browser e2e on `http://127.0.0.1:5173/workflows/<wfId>`:
   - Drag in two nodes from the library.
   - Connect them by dragging from bottom port to top port.
   - Select a node, press `Delete` -> node + connected edge gone.
   - Select an edge, press `Delete` -> edge gone.
   - Select a node, press `Ctrl+D` -> duplicate appears offset by ~24px.
   - Click the right-panel "复制节点" / "删除节点" buttons, verify same.
   - Click the canvas overlay toolbar buttons, verify same.
   - Save (button activates), reload, positions persist.
2. MCP: `add_evidence` (file paths + browser screenshot note) and
   `update_status status=done evidence_summary='...'` on
   `dd5be881e41943e6810973003c4c8ec7`. ASCII English only.
3. `set_current_focus` to `1425eaf7f79243e58448c9033c2ed27f` (Phase 3.2
   Step 3: zoom / pan / save positions / auto-layout).

**Reminder of the failure that triggered the previous session reset:** the
agent typo'd a node id (`dd5be881d70d4eb19f6dd2dde7c75d2e`) when calling
`set_current_focus`. **Always copy node ids verbatim from the project tree
or from the `PROJECT_STATE.md` table.** The correct id for the current Step
is `dd5be881e41943e6810973003c4c8ec7`.

---

## 4. Roadmap snapshot (Parts → Phases)

Done = Part 1 (1.1, 1.2), Part 2 (2.1, 2.2, 2.3), Part 3 Phase 3.1 fully,
Part 3 Phase 3.2 Step 1. 20 of 85 Steps are `done`. 1 Step
(`dd5be881e41943e6810973003c4c8ec7`) is `in_progress`. See
`memory/PROJECT_STATE.md` for the full id table.

Remaining Phases in execution order (you must NOT reorder):

| # | Phase id | Title | Notes |
|---|---|---|---|
| 3.2/2 | dd5be881e41943e6810973003c4c8ec7 | drag/connect/delete/copy/move | **current focus** |
| 3.2/3 | 1425eaf7f79243e58448c9033c2ed27f | zoom / pan / save positions / auto-layout | dagre for auto-layout |
| 3.3 | cd87d4adfdc048cfb467d75e10348c99 | Node config panels + bottom log dock + top buttons (4 Steps) |
| 3.4 | 9aaab23c389548f29f2e2b7a3369f0fd | Workflow JSON import/export (2 Steps) |
| 4.1 | 1767c7f412c1414cb5310e80a0c186ba | DAG / context / Prompt rendering (3 Steps) |
| 4.2 | 29562b9ca7b84efb8c228eeea2a5755f | Node executors + error policy + status machine (5 Steps) |
| 4.3 | 8a39f96400824de4a3af87374c100b20 | Run / NodeRun / logs / debug-node / Run UI (5 Steps) |
| 5.1 | 6a52011433674062bcb2337b889b9789 | MCP tool registry + UI + high-risk confirmation (3 Steps) |
| 5.2 | 8b56fc76ec0047ec8841491c18ed2a85 | Browser tools (4 Steps) |
| 5.3 | c433ed68cdae46d6a2f11a747328faaf | Filesystem tools (3 Steps) |
| 5.4 | 05a1fbaefc514abbb0fe29f24dc5ca44 | http / shell / image (Mock) / tts (Mock) / ffmpeg / code.run_python (6 Steps) |
| 6.1 | 4a18e09885ce4c99ace518945afd4ead | Skill registry + UI + Schema validation (4 Steps) |
| 6.2 | f518c76f0a714253ac0609d4962365a3 | Built-in 9 Skills |
| 7.1 | 818c8d0ee879441ebbe1167a335b42e9 | Video template JSON + create-from-template API+UI |
| 7.2 | 0c44ebae2f4f4844ba89ac7bd9d175a0 | End-to-end Mock pipeline producing playable MP4 |
| 8.1 | e0d6fb956b614ba2b1a8877b66a7013f | Security review (4 Steps) |
| 8.2 | f369bb5d7c7942899dc41813bfb294ed | MVP acceptance against req.md §19 / §21 (7 Steps) |

Full id table with every Step is in `memory/PROJECT_STATE.md`.

---

## 5. Architecture & key conventions (locked)

### Stack (pinned versions)

**Frontend** (`f:/projects/lexy_workflow/frontend`):
- React 18.3.1, TypeScript 5.6.2, Vite 5.4.10
- React Router 6.26.2, Zustand 4.5.5
- Tailwind 3.4.14, postcss + autoprefixer
- ReactFlow 11.11.4
- axios 1.7.7
- Vite proxies `/api` → `http://127.0.0.1:8000`
- Tailwind `brand` and `brand-dark` colors are configured

**Backend** (`f:/projects/lexy_workflow/backend`):
- Python 3.11
- FastAPI 0.115.4, Pydantic 2.9.2 (use `ConfigDict(protected_namespaces=())`
  on every schema that has `model_*` fields)
- SQLAlchemy 2.0.36, alembic, aiosqlite
- pydantic-settings, PyYAML
- cryptography (Fernet) for API key encryption
- jsonschema, pytest, httpx (used for tests + adapters)

### Backend layout (already created)

```
backend/
  app/
    main.py                  # create_app, lifespan, CORS for 127.0.0.1:5173
    core/
      config.py              # Settings (LEXY_ env prefix, config.yaml)
      crypto.py              # Fernet encryption + mask helpers
      workspace.py           # workspace_dir sandbox utilities
    db/
      base.py session.py init_db.py
    models/
      provider.py            # Provider, Model
      workflow.py            # Workflow (id wf_*, version auto-bump on structural change)
      system.py              # SystemSettings
    schemas/
      provider.py workflow.py
    services/
      provider_service.py    # encryption, mask, model CRUD, default flag
      workflow_service.py    # auto version bump
    adapters/
      base.py                # AdapterContext, ChatRequest, ChatResponse, AdapterError
      openai_compatible.py   # POST /chat/completions
      anthropic_compatible.py# POST /messages with x-api-key
      parameter_mapping.py   # apply_parameter_mapping helper
    api/
      router.py              # api_router prefix=/api
      health.py providers.py models.py workflows.py
  alembic/
  config.yaml requirements.txt pyproject.toml README.md
```

### Frontend layout (already created)

```
frontend/src/
  App.tsx main.tsx index.css
  api/
    client.ts                # axios instance, all CRUD helpers
    types.ts                 # mirror of backend Pydantic schemas
  components/
    HealthBadge.tsx ProviderModelsPanel.tsx
  hooks/
    useBackendHealth.ts
  store/
    useAppStore.ts
  pages/
    HomePage.tsx ProvidersPage.tsx McpToolsPage.tsx SkillsPage.tsx
    RunsPage.tsx RunDetailPage.tsx SettingsPage.tsx
    WorkflowEditorPage.tsx
  canvas/
    nodeCatalog.ts           # 10 NodeKind metadata
    NodeLibrary.tsx          # left sidebar (drag source)
    WorkflowNodeCard.tsx     # single shared React Flow renderer (NODE_TYPE_KEY)
    WorkflowCanvas.tsx       # ReactFlow integration, drop handler
```

### Locked architectural rules

1. **React Flow custom nodes:** register a single shared renderer under one
   key (`NODE_TYPE_KEY = 'workflow_node'`) and carry the canonical workflow
   node kind (`agent`, `loop`, …) in `node.data.kind`, NOT in `node.type`.
2. **Workflow JSON shape (canonical):** `WorkflowRead.nodes[]` items use the
   shape from req.md §7.4. The editor bridges to/from React Flow via
   `toFlowNode` / `fromFlowNode` / `toFlowEdge` / `fromFlowEdge` in
   `WorkflowEditorPage.tsx`. Keep edges as `{id, source, target,
   source_handle, target_handle}`.
3. **API Key handling:** Pydantic schemas only ever expose `api_key_hint`
   (masked `sk-XXXX********YYYY`) and `has_api_key`. The plaintext key never
   leaves the service layer. Empty string in PUT clears the stored key. Do
   not expose `api_key_encrypted` to the client.
4. **204 in FastAPI:** must use `response_class=Response` and explicitly
   `return Response(status_code=204)` — otherwise FastAPI emits `null` body
   and the browser/CLI clients break.
5. **CORS:** only `127.0.0.1:5173` and `localhost:5173` are allowed. Do not
   add wildcards.
6. **Config:** read via `app.core.config.get_settings()`. YAML lives at
   `backend/config.yaml`; env overrides use `LEXY_` prefix. Workspace dir is
   ensured at boot.
7. **Provider parameter mapping:** thinking/reasoning fields go through
   `apply_parameter_mapping(payload, mapping, knobs)`. Do not hard-code
   per-provider knob names anywhere else.

---

## 6. Runtime: how to run / verify (Windows)

### Backend dev server (port 8000)

The previous session left a uvicorn instance running via PowerShell
`Start-Process` writing to `backend/_dev_be.log` and `backend/_dev_be.err.log`.
The recommended pattern (the only one that survived all the shells we tried)
is:

```powershell
Start-Process `
  -FilePath 'f:\projects\lexy_workflow\backend\.venv\Scripts\uvicorn.exe' `
  -ArgumentList 'app.main:app','--host','127.0.0.1','--port','8000','--log-level','warning' `
  -WorkingDirectory 'f:\projects\lexy_workflow\backend' `
  -RedirectStandardOutput 'f:\projects\lexy_workflow\backend\_dev_be.log' `
  -RedirectStandardError 'f:\projects\lexy_workflow\backend\_dev_be.err.log' `
  -WindowStyle Hidden
```

`execute_command` will time out after 30 s but the spawned process keeps
running. Verify with `curl http://127.0.0.1:8000/api/health`.

To stop: `Get-Process uvicorn | Stop-Process -Force` or `dev.bat stop`.

### Frontend dev server (port 5173)

```powershell
cd f:\projects\lexy_workflow\frontend ; npm run dev
```

Or (already wired): `f:\projects\lexy_workflow\dev.bat` to start both,
`dev.bat stop` to stop. There is also `setup.bat` to bootstrap a fresh
machine (creates `backend/.venv`, installs `requirements.txt`, runs
`init_db`, then `npm install` in `frontend/`).

### TypeScript verification (the form that actually works)

```powershell
node "f:\projects\lexy_workflow\frontend\node_modules\typescript\bin\tsc" --noEmit -p "f:\projects\lexy_workflow\frontend\tsconfig.json"
```

`node_modules\.bin\tsc.cmd` and `npx tsc` did **not** work in our shells.
Always use the explicit `node tsc` form above.

### Backend tests / smoke

The previous session used `httpx.MockTransport`-based smoke runs in throw-
away `_smoke_*.py` scripts that import the FastAPI app and exercise routes
directly. Clean them up after use. There is no formal pytest suite yet —
adding one is fine but not required for this Step.

### Browser e2e

Use the `browser_action` tool against `http://127.0.0.1:5173`. The last
verified workflow id is `wf_65f86aa3b935` (a "画布测试" workflow created
during canvas testing; safe to keep or to delete via DELETE
`/api/workflows/wf_65f86aa3b935`).

---

## 7. Immediate next actions (do these in order)

1. **Activate the skill** at the start of every new session:
   `use_skill agent-project-console`.

2. **Confirm focus** is on `dd5be881e41943e6810973003c4c8ec7`. If not, call
   `set_current_focus` with that exact id.

3. **Step dd5be881 code is on disk and tsc-clean.** All five sub-features
   were implemented in the last session (see §3). The remaining work is
   verification:
   - Make sure backend (8000) and frontend (5173) dev servers are up.
     `curl http://127.0.0.1:8000/api/health` should return 200; if not,
     re-spawn uvicorn via the PowerShell `Start-Process` snippet in §6.
   - Browser-verify on `http://127.0.0.1:5173/workflows/wf_65f86aa3b935`
     (or any workflow):
       a. Drag in two nodes from the left library.
       b. Connect them by dragging from the bottom port to the top port.
       c. Click a node, press `Delete` -> node + its connected edge gone.
       d. Click an edge, press `Delete` -> edge gone.
       e. Select a node, press `Ctrl+D` -> duplicate appears offset
          ~24px, original name + " 副本".
       f. Click the right-panel "复制节点" / "删除节点" buttons.
       g. Click the canvas overlay-toolbar buttons (top-right).
       h. Save (button must activate when dirty), reload, positions
          persist.
   - If any of those misbehave, fix in `WorkflowCanvas.tsx` /
     `WorkflowEditorPage.tsx` and re-run tsc.

4. **Mark Step done** in MCP with an evidence summary in ASCII English.
   Required: at least one `add_evidence` call (file path or screenshot
   note) before the `update_status status=done`.

5. **Set focus** to `1425eaf7f79243e58448c9033c2ed27f` and proceed (Step
   3.2/3): zoom (already wired by React Flow), pan (already wired), save
   node positions (already wired through `fromFlowNode`), **auto-layout**
   (this is the new piece — install `dagre` and write a simple
   top-to-bottom layout pass that updates `flowNodes` positions).

6. After Phase 3.2 is fully done, move on to Phase 3.3 (`cd87d4adfdc...`)
   starting with Step `70b9dc7b...` (AI Agent node config panel — req.md
   §6.2.3 full field list).

---

## 8. MCP usage cheat-sheet

```text
get_project_tree(project_id, include_done=true)         # full roadmap
search_nodes(project_id, status=['in_progress','planned'])
set_current_focus(project_id, node_id, reason)
update_status(node_id, status='in_progress', progress=10, reason='...')
update_status(node_id, status='done', progress=100,
              evidence_summary='ASCII English summary of what was built and verified',
              reason='...')
add_evidence(node_id, evidence_type='file_path'|'command_output'|'note',
             title='...', content='...', summary='...', confidence='high')
report_blocker(node_id, blocker_reason, impact, next_action, needs_human)
resolve_blocker(node_id, resolution, evidence_summary)
create_checkpoint(project_id, summary, completed=[], in_progress=[],
                  next=[], blockers=[], current_focus_node_id, agent_name='cline')
```

Every Step you touch needs at least:
- `update_status status=in_progress` at the start (with `progress` reflecting
  reality — 10 if just starting, 50 if half-way, etc.).
- `add_evidence` for each material artifact (file paths, commit hashes,
  command outputs).
- `update_status status=done` with `evidence_summary` when finished.

After every 3-5 Steps run a `create_checkpoint` for situational awareness.

---

## 9. Files to read on resumption

| File | Why |
|---|---|
| `memory/HANDOFF.md` | This file. Always first. |
| `memory/WORK_LOG.md` | Detailed history of what was done in each Phase. |
| `memory/PROJECT_STATE.md` | Authoritative MCP id table for every Part / Phase / Step. |
| `memory/RUNTIME_NOTES.md` | Windows-specific gotchas, encoding rules, pitfalls. |
| `req.md` | Spec. Always re-read the section relevant to the current Step. |

Then run `get_project_tree` to confirm nothing changed since the snapshot,
and start working.

---

## 10. Definition of done (project-level)

Pulled verbatim from req.md §21 — all 15 items must hold true at MVP
acceptance. The video creation template producing a playable MP4 is the
final gate. Until then, do not stop, do not rearrange Phases, and do not
skip MCP updates.
