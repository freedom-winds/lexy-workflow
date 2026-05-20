import asyncio
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

import httpx
import websockets

ROOT = Path(r"f:\projects\lexy_workflow")
SCREENSHOT = ROOT / "memory" / "canvas_e2e_step_dd5be881.png"
WORKFLOW_ID = "wf_65f86aa3b935"
FRONTEND_URL = f"http://127.0.0.1:5173/workflows/{WORKFLOW_ID}"
API_URL = f"http://127.0.0.1:8000/api/workflows/{WORKFLOW_ID}"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 9333


class CDP:
    def __init__(self, ws):
        self.ws = ws
        self.next_id = 1
        self.pending = {}
        self.events = []

    async def recv_loop(self):
        async for raw in self.ws:
            msg = json.loads(raw)
            if "id" in msg and msg["id"] in self.pending:
                fut = self.pending.pop(msg["id"])
                if "error" in msg:
                    fut.set_exception(RuntimeError(msg["error"]))
                else:
                    fut.set_result(msg.get("result", {}))
            else:
                self.events.append(msg)

    async def send(self, method, params=None):
        msg_id = self.next_id
        self.next_id += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[msg_id] = fut
        await self.ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        return await asyncio.wait_for(fut, timeout=20)


async def main():
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.put(API_URL, json={"nodes": [], "edges": []})
        r.raise_for_status()

    profile = tempfile.mkdtemp(prefix="lexy-cdp-")
    proc = subprocess.Popen(
        [
            CHROME,
            f"--remote-debugging-port={PORT}",
            "--remote-allow-origins=*",
            f"--user-data-dir={profile}",
            "--headless=new",
            "--disable-gpu",
            "--disable-extensions",
            "--no-first-run",
            "--window-size=1280,800",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        async with httpx.AsyncClient(timeout=5) as client:
            for _ in range(50):
                try:
                    (await client.get(f"http://127.0.0.1:{PORT}/json/version")).raise_for_status()
                    break
                except Exception:
                    await asyncio.sleep(0.2)
            else:
                raise RuntimeError("Chrome CDP did not start")
            target_url = quote(FRONTEND_URL, safe=":/")
            try:
                target = (await client.put(f"http://127.0.0.1:{PORT}/json/new?{target_url}")).json()
            except Exception:
                target = (await client.get(f"http://127.0.0.1:{PORT}/json/new?{target_url}")).json()
            ws_url = target["webSocketDebuggerUrl"]

        async with websockets.connect(ws_url, max_size=16 * 1024 * 1024) as ws:
            cdp = CDP(ws)
            recv_task = asyncio.create_task(cdp.recv_loop())
            await cdp.send("Page.enable")
            await cdp.send("Runtime.enable")
            await cdp.send("Input.setIgnoreInputEvents", {"ignore": False})
            await cdp.send("Page.navigate", {"url": FRONTEND_URL})

            async def eval_js(expr):
                res = await cdp.send(
                    "Runtime.evaluate",
                    {
                        "expression": expr,
                        "awaitPromise": True,
                        "returnByValue": True,
                        "userGesture": True,
                    },
                )
                if "exceptionDetails" in res:
                    raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"]))
                result = res.get("result", {})
                if result.get("type") == "undefined":
                    return None
                return result.get("value")

            async def wait_for(expr, timeout=10, label="condition"):
                deadline = time.time() + timeout
                last = None
                while time.time() < deadline:
                    try:
                        last = await eval_js(expr)
                        if last:
                            return last
                    except Exception as exc:
                        last = str(exc)
                    await asyncio.sleep(0.2)
                diag = await eval_js(
                    """(() => ({
                        href: location.href,
                        title: document.title,
                        readyState: document.readyState,
                        rootHtml: document.querySelector('#root')?.innerHTML?.slice(0, 500) || '',
                        bodyText: document.body.innerText.slice(0, 1000),
                        flowCount: document.querySelectorAll('.react-flow').length,
                        paneCount: document.querySelectorAll('.react-flow__pane').length,
                        nodeCount: document.querySelectorAll('.react-flow__node').length,
                    }))()"""
                )
                recent_events = [e for e in cdp.events[-20:] if e.get("method") in {"Runtime.consoleAPICalled", "Runtime.exceptionThrown", "Page.loadEventFired", "Page.domContentEventFired"}]
                print("DIAG", json.dumps(diag, ensure_ascii=False))
                print("EVENTS", json.dumps(recent_events, ensure_ascii=False)[:2000])
                raise RuntimeError(f"timeout waiting for {label}; last={last}")

            async def counts():
                return await eval_js(
                    """(() => ({
                    nodes: document.querySelectorAll('.react-flow__node').length,
                    edges: document.querySelectorAll('.react-flow__edge').length,
                    toolbar: !!document.querySelector('[data-testid="canvas-toolbar"]'),
                    saveDisabled: (() => {
                      const b=[...document.querySelectorAll('button')]
                        .find(x => String(x.className).includes('bg-brand'));
                      return b ? b.disabled : null;
                    })()
                }))()"""
                )

            async def assert_counts(label, expected_nodes=None, expected_edges=None):
                state = await counts()
                if expected_nodes is not None and state["nodes"] != expected_nodes:
                    raise RuntimeError(f"{label}: expected nodes={expected_nodes}, got {state}")
                if expected_edges is not None and state["edges"] != expected_edges:
                    raise RuntimeError(f"{label}: expected edges={expected_edges}, got {state}")
                print("OK", label, state)
                return state

            async def drop_node(kind, xoff, yoff):
                return await eval_js(
                    f"""(() => {{
                    const pane = document.querySelector('.react-flow__pane') || document.querySelector('.react-flow');
                    if (!pane) throw new Error('pane not found');
                    const rect = pane.getBoundingClientRect();
                    const x = rect.left + {xoff};
                    const y = rect.top + {yoff};
                    const dt = new DataTransfer();
                    dt.setData('application/x-lexy-node-kind', '{kind}');
                    dt.setData('text/plain', '{kind}');
                    for (const type of ['dragenter', 'dragover', 'drop']) {{
                        const ev = new DragEvent(type, {{ bubbles: true, cancelable: true, clientX: x, clientY: y, dataTransfer: dt }});
                        pane.dispatchEvent(ev);
                    }}
                    return document.querySelectorAll('.react-flow__node').length;
                }})()"""
                )

            async def nodes_info():
                return await eval_js(
                    """(() => [...document.querySelectorAll('.react-flow__node')].map((n, i) => {
                    const r = n.getBoundingClientRect();
                    const src = n.querySelector('.react-flow__handle.source');
                    const tgt = n.querySelector('.react-flow__handle.target');
                    const sr = src ? src.getBoundingClientRect() : null;
                    const tr = tgt ? tgt.getBoundingClientRect() : null;
                    return {
                        i,
                        id: n.getAttribute('data-id'),
                        text: n.innerText,
                        center: [r.left + r.width / 2, r.top + r.height / 2],
                        source: sr ? [sr.left + sr.width / 2, sr.top + sr.height / 2] : null,
                        target: tr ? [tr.left + tr.width / 2, tr.top + tr.height / 2] : null
                    };
                }))()"""
                )

            async def mouse_click(x, y):
                await cdp.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
                await cdp.send(
                    "Input.dispatchMouseEvent",
                    {"type": "mousePressed", "x": x, "y": y, "button": "left", "buttons": 1, "clickCount": 1},
                )
                await cdp.send(
                    "Input.dispatchMouseEvent",
                    {"type": "mouseReleased", "x": x, "y": y, "button": "left", "buttons": 0, "clickCount": 1},
                )
                await asyncio.sleep(0.25)

            async def mouse_drag(x1, y1, x2, y2, steps=12):
                await cdp.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x1, "y": y1})
                await cdp.send(
                    "Input.dispatchMouseEvent",
                    {"type": "mousePressed", "x": x1, "y": y1, "button": "left", "buttons": 1, "clickCount": 1},
                )
                await asyncio.sleep(0.15)
                for i in range(1, steps + 1):
                    x = x1 + (x2 - x1) * i / steps
                    y = y1 + (y2 - y1) * i / steps
                    await cdp.send(
                        "Input.dispatchMouseEvent",
                        {"type": "mouseMoved", "x": x, "y": y, "button": "left", "buttons": 1},
                    )
                    await asyncio.sleep(0.03)
                await cdp.send(
                    "Input.dispatchMouseEvent",
                    {"type": "mouseReleased", "x": x2, "y": y2, "button": "left", "buttons": 0, "clickCount": 1},
                )
                await asyncio.sleep(0.6)

            async def pointer_drag(x1, y1, x2, y2, steps=18):
                await eval_js(
                    f"""(() => {{
                    const el = document.elementFromPoint({x1}, {y1});
                    if (!el) throw new Error('no element at pointer start');
                    const doc = document;
                    const events = [];
                    function fire(target, type, x, y) {{
                        const ev = new PointerEvent(type, {{
                            bubbles: true,
                            cancelable: true,
                            pointerId: 1,
                            pointerType: 'mouse',
                            isPrimary: true,
                            clientX: x,
                            clientY: y,
                            button: type === 'pointerup' ? 0 : 0,
                            buttons: type === 'pointerup' ? 0 : 1,
                        }});
                        target.dispatchEvent(ev);
                        events.push(type + ':' + target.className);
                    }}
                    fire(el, 'pointerover', {x1}, {y1});
                    fire(el, 'pointerenter', {x1}, {y1});
                    fire(el, 'pointerdown', {x1}, {y1});
                    for (let i = 1; i <= {steps}; i++) {{
                        const x = {x1} + ({x2} - {x1}) * i / {steps};
                        const y = {y1} + ({y2} - {y1}) * i / {steps};
                        fire(doc, 'pointermove', x, y);
                    }}
                    const end = document.elementFromPoint({x2}, {y2}) || doc;
                    fire(end, 'pointerup', {x2}, {y2});
                    return {{ startClass: el.className, endClass: end.className, events }};
                }})()"""
                )
                await asyncio.sleep(0.8)

            async def press_key(key, code, vk, modifiers=0):
                await cdp.send(
                    "Input.dispatchKeyEvent",
                    {"type": "keyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk, "modifiers": modifiers},
                )
                await cdp.send(
                    "Input.dispatchKeyEvent",
                    {"type": "keyUp", "key": key, "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk, "modifiers": modifiers},
                )
                await asyncio.sleep(0.35)

            async def press_delete():
                await press_key("Delete", "Delete", 46)

            async def press_ctrl_d():
                await cdp.send(
                    "Input.dispatchKeyEvent",
                    {"type": "keyDown", "key": "Control", "code": "ControlLeft", "windowsVirtualKeyCode": 17, "nativeVirtualKeyCode": 17, "modifiers": 2},
                )
                await cdp.send(
                    "Input.dispatchKeyEvent",
                    {"type": "keyDown", "key": "d", "code": "KeyD", "windowsVirtualKeyCode": 68, "nativeVirtualKeyCode": 68, "modifiers": 2},
                )
                await cdp.send(
                    "Input.dispatchKeyEvent",
                    {"type": "keyUp", "key": "d", "code": "KeyD", "windowsVirtualKeyCode": 68, "nativeVirtualKeyCode": 68, "modifiers": 2},
                )
                await cdp.send(
                    "Input.dispatchKeyEvent",
                    {"type": "keyUp", "key": "Control", "code": "ControlLeft", "windowsVirtualKeyCode": 17, "nativeVirtualKeyCode": 17, "modifiers": 0},
                )
                await asyncio.sleep(0.5)

            await wait_for("!!document.querySelector('.react-flow__pane')", timeout=15, label="react flow pane")
            await assert_counts("initial empty canvas", 0, 0)

            await drop_node("input", 260, 160)
            await wait_for("document.querySelectorAll('.react-flow__node').length === 1", label="first dropped node")
            await drop_node("agent", 540, 300)
            await wait_for("document.querySelectorAll('.react-flow__node').length === 2", label="second dropped node")
            await assert_counts("drag-add two nodes", 2, 0)

            info = await nodes_info()
            print("HANDLE_INFO", json.dumps(info, ensure_ascii=False))
            await mouse_drag(info[0]["source"][0], info[0]["source"][1], info[1]["target"][0], info[1]["target"][1], steps=30)
            if not await eval_js("document.querySelectorAll('.react-flow__edge').length === 1"):
                await pointer_drag(info[0]["source"][0], info[0]["source"][1], info[1]["target"][0], info[1]["target"][1], steps=30)
            await wait_for("document.querySelectorAll('.react-flow__edge').length === 1", timeout=8, label="edge created")
            await assert_counts("connect nodes", 2, 1)

            info = await nodes_info()
            before = info[0]["center"]
            await mouse_drag(before[0], before[1], before[0] + 60, before[1] + 40, steps=12)
            moved = await nodes_info()
            if abs(moved[0]["center"][0] - before[0]) < 10 and abs(moved[0]["center"][1] - before[1]) < 10:
                raise RuntimeError("node move did not change DOM position")
            print("OK move node", {"before": before, "after": moved[0]["center"]})

            moved = await nodes_info()
            await mouse_click(moved[0]["center"][0], moved[0]["center"][1])
            await wait_for("!!document.querySelector('[data-testid=canvas-toolbar]')", label="toolbar after node select")
            await press_ctrl_d()
            await wait_for("document.querySelectorAll('.react-flow__node').length === 3", label="ctrl d duplicate")
            await assert_counts("duplicate via keyboard", 3, 1)

            # Ctrl+D keeps the original node selected. Pressing Delete now
            # should delete that connected node and its edge, which is the
            # required delete-node behavior.
            await press_delete()
            await wait_for("document.querySelectorAll('.react-flow__node').length === 2 && document.querySelectorAll('.react-flow__edge').length === 0", label="delete connected node via key")
            await assert_counts("delete connected node via keyboard", 2, 0)

            # Re-connect the two remaining nodes, then verify edge-only delete.
            info = await nodes_info()
            print("RECONNECT_INFO", json.dumps(info, ensure_ascii=False))
            await mouse_drag(info[0]["source"][0], info[0]["source"][1], info[1]["target"][0], info[1]["target"][1], steps=30)
            if not await eval_js("document.querySelectorAll('.react-flow__edge').length === 1"):
                await pointer_drag(info[0]["source"][0], info[0]["source"][1], info[1]["target"][0], info[1]["target"][1], steps=30)
            await wait_for("document.querySelectorAll('.react-flow__edge').length === 1", timeout=8, label="edge recreated")

            edge_box = await eval_js(
                """(() => {
                const p = document.querySelector('.react-flow__edge-path');
                if (!p) return null;
                const r = p.getBoundingClientRect();
                return [r.left + r.width / 2, r.top + r.height / 2];
            })()"""
            )
            if not edge_box:
                raise RuntimeError("edge path not found")
            await mouse_click(edge_box[0], edge_box[1])
            await press_delete()
            await wait_for("document.querySelectorAll('.react-flow__edge').length === 0", label="delete edge via key")
            await assert_counts("delete edge via keyboard", 2, 0)

            info = await nodes_info()
            await mouse_click(info[1]["center"][0], info[1]["center"][1])
            await wait_for("!!document.querySelector('aside button[title=\\\"Ctrl+D\\\"]')", label="right duplicate button")
            await eval_js("document.querySelector('aside button[title=\\\"Ctrl+D\\\"]').click(); true")
            await wait_for("document.querySelectorAll('.react-flow__node').length === 3", label="right duplicate")
            await assert_counts("duplicate via right panel", 3, 0)
            await eval_js("document.querySelector('aside button[title=\\\"Delete\\\"]').click(); true")
            await wait_for("document.querySelectorAll('.react-flow__node').length === 2", label="right delete")
            await assert_counts("delete via right panel", 2, 0)

            info = await nodes_info()
            await mouse_click(info[-1]["center"][0], info[-1]["center"][1])
            await wait_for("!!document.querySelector('[data-testid=canvas-toolbar] button[title*=\\\"Ctrl+D\\\"]')", label="overlay duplicate button")
            await eval_js("document.querySelector('[data-testid=canvas-toolbar] button[title*=\\\"Ctrl+D\\\"]').click(); true")
            await wait_for("document.querySelectorAll('.react-flow__node').length === 3", label="overlay duplicate")
            await assert_counts("duplicate via overlay", 3, 0)
            info = await nodes_info()
            await mouse_click(info[-1]["center"][0], info[-1]["center"][1])
            await eval_js("document.querySelector('[data-testid=canvas-toolbar] button[title*=\\\"Delete\\\"]').click(); true")
            await wait_for("document.querySelectorAll('.react-flow__node').length === 2", label="overlay delete")
            await assert_counts("delete via overlay", 2, 0)

            await wait_for(
                """(() => {
                const b=[...document.querySelectorAll('button')].find(x => String(x.className).includes('bg-brand'));
                return b && !b.disabled;
            })()""",
                timeout=8,
                label="save enabled",
            )
            await eval_js(
                """(() => {
                const b=[...document.querySelectorAll('button')].find(x => String(x.className).includes('bg-brand'));
                b.click();
                return true;
            })()"""
            )
            await wait_for(
                """(() => {
                const b=[...document.querySelectorAll('button')].find(x => String(x.className).includes('bg-brand'));
                return b && b.disabled;
            })()""",
                timeout=10,
                label="save completed",
            )

            async with httpx.AsyncClient(timeout=10) as client:
                saved = (await client.get(API_URL)).json()
            if len(saved.get("nodes", [])) != 2:
                raise RuntimeError(f"backend saved node count mismatch: {len(saved.get('nodes', []))}")
            if not all("position" in n and isinstance(n["position"].get("x"), (int, float)) for n in saved["nodes"]):
                raise RuntimeError("saved nodes missing positions")
            print("OK backend save", {"nodes": len(saved["nodes"]), "edges": len(saved.get("edges", [])), "version": saved.get("version")})

            await cdp.send("Page.reload", {"ignoreCache": True})
            await wait_for("document.querySelectorAll('.react-flow__node').length === 2", timeout=12, label="reload persisted nodes")
            await assert_counts("reload persisted canvas", 2, 0)

            shot = await cdp.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})
            SCREENSHOT.write_bytes(base64.b64decode(shot["data"]))
            print("SCREENSHOT", str(SCREENSHOT))
            recv_task.cancel()
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        print("FAIL", repr(exc))
        sys.exit(1)