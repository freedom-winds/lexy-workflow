# Lexy AI Workflow Platform — Runtime Notes (Windows)

Hard-won pitfalls and the exact incantations that work on this machine.
Read before invoking shells, MCP tools, or browsers — saves a lot of
loops.

---

## 1. Environment

- **OS:** Windows 11
- **Default shell from `execute_command`:** `C:\WINDOWS\system32\cmd.exe`
- **Code page:** cp936 (this is what makes MCP fail on emoji / surrogates)
- **Python:** backend venv at `f:\projects\lexy_workflow\backend\.venv`
  - Python: `f:\projects\lexy_workflow\backend\.venv\Scripts\python.exe`
  - Uvicorn: `f:\projects\lexy_workflow\backend\.venv\Scripts\uvicorn.exe`
- **Node:** system-installed; npm + npx work in cmd.exe
- **Frontend node_modules:** `f:\projects\lexy_workflow\frontend\node_modules`

---

## 2. MCP encoding rule (very important)

The MCP server (`agent-project-console`) writes via cp936 on Windows. It
**fails on any character outside its codepage**, including most emoji and
surrogate pairs. Symptoms include:
- `update_status` / `add_evidence` returning a server error.
- Server-side records storing mojibake (Chinese titles look like
  `���ʵ��` in the response, which is a different problem — those titles
  were created server-side from the original JSON; do not try to "fix"
  them).

**Rule: every string you send to MCP (`reason`, `evidence_summary`,
`title`, `content`, `summary`, `next_action`, `blocker_reason`, etc.) MUST
be plain ASCII English.** No emoji, no Chinese, no en/em dashes, no
curly quotes. Stick to `-`, `'`, `"` and the standard ASCII printable set.

If a Chinese label is needed for the user, write it in your reply text
(which goes through the normal channel) rather than in the MCP payload.

---

## 3. Shell quirks

`execute_command` runs a fresh `cmd.exe` per invocation. State does not
persist:

- `cd` does NOT carry across calls. Use absolute paths (`f:\\projects\\...`)
  or chain with `&&` inside a single command.
- Background processes started with plain `start` survive but you lose
  the handle. Prefer the PowerShell `Start-Process` pattern (next
  section) so you get redirected log files.
- The tool times out after ~30 s. **Background processes started inside
  the timed-out call DO keep running**; just stop waiting and verify
  with a follow-up call (`curl`, `Get-Process`, etc.).
- Quoting JSON on the command line is painful. Prefer writing a small
  Python script with `write_to_file` and running it, instead of feeding
  multi-line JSON to `curl` via stdin.

---

## 4. Backend dev server (port 8000)

The pattern that survived everything:

```powershell
Start-Process `
  -FilePath 'f:\projects\lexy_workflow\backend\.venv\Scripts\uvicorn.exe' `
  -ArgumentList 'app.main:app','--host','127.0.0.1','--port','8000','--log-level','warning' `
  -WorkingDirectory 'f:\projects\lexy_workflow\backend' `
  -RedirectStandardOutput 'f:\projects\lexy_workflow\backend\_dev_be.log' `
  -RedirectStandardError 'f:\projects\lexy_workflow\backend\_dev_be.err.log' `
  -WindowStyle Hidden
```

Verify:

```cmd
curl http://127.0.0.1:8000/api/health
```

Stop:

```powershell
Get-Process uvicorn -ErrorAction SilentlyContinue | Stop-Process -Force
```

Or: `f:\projects\lexy_workflow\dev.bat stop`.

Logs are at `backend/_dev_be.log` (stdout) and `_dev_be.err.log`
(stderr). They are gitignored; safe to delete.

### init_db

If the DB is missing or schema changed, run:

```cmd
"f:\projects\lexy_workflow\backend\.venv\Scripts\python.exe" -c "from app.db.init_db import init_db; init_db()"
```

(must run from `f:\projects\lexy_workflow\backend` — the script imports
`app.*`).

---

## 5. Frontend dev server (port 5173)

```cmd
cd /d f:\projects\lexy_workflow\frontend && npm run dev
```

Or via the wrapper: `f:\projects\lexy_workflow\dev.bat` (starts both
backend + frontend). `dev.bat stop` kills them.

Vite proxies `/api` -> `http://127.0.0.1:8000`. CORS is allowed for
`127.0.0.1:5173` and `localhost:5173`.

---

## 6. TypeScript invocation (the form that actually works)

Multiple forms were tried. Only this one worked reliably from the
`execute_command` shell:

```cmd
node "f:\projects\lexy_workflow\frontend\node_modules\typescript\bin\tsc" --noEmit -p "f:\projects\lexy_workflow\frontend\tsconfig.json"
```

Forms that did NOT work:
- `f:\projects\lexy_workflow\frontend\node_modules\.bin\tsc.cmd` — silent
  failure / wrong CWD interpretation
- `npx tsc --noEmit` — silent failure
- `cd ... && npm run typecheck` — only works if a `typecheck` script is
  defined; we don't have one yet (consider adding it)

If you want to add a script, edit `frontend/package.json` to add
`"typecheck": "tsc --noEmit"`. Then `cd /d f:\\projects\\lexy_workflow\\frontend && npm run typecheck` works.

---

## 7. FastAPI 204 gotcha

FastAPI's default behaviour with `status_code=204` still serializes the
return value (`null`) into the body, which violates the spec and breaks
some clients. The pattern we use throughout the API:

```python
from fastapi import Response

@router.delete("/providers/{provider_id}", response_class=Response, status_code=204)
def delete_provider(provider_id: str, ...):
    provider_service.delete(...)
    return Response(status_code=204)
```

If you ever see `null` body on a 204, this is the fix.

---

## 8. Pydantic v2 `model_*` namespace warning

Pydantic v2 emits warnings on fields starting with `model_` (e.g.
`model_config`, `model_list_endpoint`). Always set:

```python
from pydantic import BaseModel, ConfigDict

class ProviderRead(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    ...
```

This is already done across `backend/app/schemas/*.py`. Apply it to any
new schema that has fields named `model_*`.

---

## 9. React Flow custom nodes — registration pattern

Do NOT register one component per node kind. Instead:

```ts
// canvas/WorkflowNodeCard.tsx
export const NODE_TYPE_KEY = 'workflow_node';
export const nodeTypes = {
  [NODE_TYPE_KEY]: WorkflowNodeCard,
};
```

Set `node.type = NODE_TYPE_KEY` for every node. Carry the canonical kind
on `node.data.kind` (`agent`, `loop`, …). The shared renderer reads
`data.kind` and looks up presentation metadata via `getNodeKindMeta`.

Reasoning: visual treatment is 95% identical across node kinds. Adding
new kinds becomes a single entry in `nodeCatalog.ts`.

---

## 10. Drag-and-drop MIME for the node library

The library sets two formats so drops still work in browsers that
restrict custom MIME types:

```ts
event.dataTransfer.setData(NODE_DRAG_MIME, kind);   // 'application/x-lexy-node-kind'
event.dataTransfer.setData('text/plain', kind);
```

The canvas drop handler reads `NODE_DRAG_MIME` first and falls back to
`text/plain`. Don't forget the fallback when adding new drop sources.

---

## 11. Workflow editor save semantics

- The editor holds the canonical `WorkflowRead` in state plus React
  Flow's working `flowNodes` / `flowEdges`.
- Any canvas mutation flips a `dirty` flag and enables the Save button.
- Save sends `{nodes, edges}` to `PUT /api/workflows/{id}`. The backend
  bumps `version` automatically when nodes or edges change structurally.
- Position is part of the canonical node JSON
  (`node.position = {x, y}`). It is persisted on every save.

---

## 12. Browser e2e

Use `browser_action` against `http://127.0.0.1:5173`. The test workflow
last verified is `wf_65f86aa3b935`. To list current workflows:

```cmd
curl http://127.0.0.1:8000/api/workflows
```

To create a new test workflow:

```cmd
curl -X POST http://127.0.0.1:8000/api/workflows -H "Content-Type: application/json" -d "{\"name\":\"smoke\",\"description\":\"\"}"
```

Editor URL pattern: `http://127.0.0.1:5173/workflows/<wf_id>`.

---

## 13. Files / directories that show up but should NOT be committed

- `backend/_dev_be.log`, `backend/_dev_be.err.log`
- `backend/.venv/`
- `backend/data/` (SQLite DB lives here; gitignored)
- `backend/workspace/` (user workspace; gitignored)
- `frontend/_dev_fe.log`
- `frontend/node_modules/`, `frontend/dist/`, `frontend/tsconfig.tsbuildinfo`
- `_server_workflows.log`
- `key` (root-level; previous experiment)

The `.gitignore` files in `backend/` and `frontend/` cover most of these
already.

---

## 14. Things to NOT do

- Don't add `*` to CORS allowed origins. Add specific origins instead.
- Don't expose `api_key_encrypted` to the frontend. The schema reveals
  only `api_key_hint` and `has_api_key`.
- Don't hard-code reasoning / thinking parameter names per provider.
  Use `apply_parameter_mapping`.
- Don't register multiple React Flow node types unless the visual
  treatment really differs. Use `data.kind` instead.
- Don't put non-ASCII in MCP tool calls. See §2.
- Don't skip ahead in the roadmap. The user's instruction is explicit:
  one Phase at a time, one Step at a time, MCP-updated each transition.
