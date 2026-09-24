"""Exercise the installed bridge through an actual MCP stdio client."""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from klayout_live_mcp.installer import install_bridge
from gui_check import private_config


async def exercise(env, directory):
    parameters = StdioServerParameters(
        command=sys.executable, args=["-m", "klayout_live_mcp"], env=env, cwd=str(ROOT)
    )
    async with stdio_client(parameters) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()

            async def call(name, **params):
                result = await session.call_tool(name, params)
                assert not result.isError, (name, result)
                texts = [json.loads(item.text) for item in result.content if item.type == "text"]
                value = result.structuredContent
                if value is None:
                    value = texts[0] if len(texts) == 1 else texts
                if isinstance(value, dict) and set(value) == {"result"}:
                    value = value["result"]
                assert not (isinstance(value, dict) and value.get("ok") is False), (name, value)
                print("PASS", name, flush=True)
                return value

            sessions = await call("list_sessions")
            if isinstance(sessions, dict):
                sessions = sessions.get("result", sessions.get("sessions", []))
            assert len(sessions) == 1, sessions
            sid = sessions[0]["session_id"]
            await call("connect_session", session_id=sid)
            first = await call("new_document", session_id=sid, top_cell="TOP", dbu=.001)
            bid = first["binding_id"]
            bound = dict(session_id=sid, binding_id=bid)
            await call("add_box", **bound, layer=1, x1=0, y1=0, x2=10, y2=20)
            shapes = await call("query_shapes", **bound, layer=1)
            assert shapes["total"] == 1 and shapes["shapes"][0]["bbox"] == [0, 0, 10, 20]
            await call("new_document", session_id=sid, top_cell="OTHER")
            await call("add_box", **bound, layer=1, x1=30, y1=0, x2=40, y2=10)
            assert (await call("query_shapes", **bound, layer=1))["total"] == 2
            await call("undo", **bound)
            assert (await call("query_shapes", **bound, layer=1))["total"] == 1
            await call("redo", **bound)
            assert (await call("query_shapes", **bound, layer=1))["total"] == 2
            await call("set_viewport", **bound, fit=True)
            capture = await session.call_tool("capture_viewport", {**bound, "width": 320, "height": 240})
            images = [item for item in capture.content if item.type == "image"]
            assert len(images) == 1 and base64.b64decode(images[0].data).startswith(b"\x89PNG\r\n\x1a\n")
            print("PASS MCP image", flush=True)
            for extension in ("gds", "oas"):
                path = str(directory / ("roundtrip." + extension))
                await call("save_document", **bound, path=path)
                reopened = await call("open_document", session_id=sid, path=path)
                check = await call("query_shapes", session_id=sid,
                                   binding_id=reopened["binding_id"], layer=1)
                assert check["total"] == 2
            boolean_doc = await call("new_document", session_id=sid, top_cell="BOOLEANS")
            boolean_bound = dict(session_id=sid, binding_id=boolean_doc["binding_id"])
            await call("add_box", **boolean_bound, layer=1, x1=0, y1=0, x2=2, y2=2)
            await call("add_box", **boolean_bound, layer=2, x1=1, y1=1, x2=3, y2=3)
            for operation, expected in (("union", 7), ("intersection", 1),
                                        ("subtraction", 3), ("xor", 6)):
                combined = await call("boolean_layers", **boolean_bound, operation=operation,
                                      layer_a=1, datatype_a=0, layer_b=2, datatype_b=0,
                                      output_layer=3)
                assert abs(combined["area_um2"] - expected) < 1e-9, combined
            entries = await call("list_layer_entries", **boolean_bound)
            entry = next(x for x in entries["layers"] if x["layer"] == 1)
            await call("set_layer_style", **boolean_bound,
                       layer_entry_id=entry["layer_entry_id"], visible=False)
            await call("set_layer_style", **boolean_bound,
                       layer_entry_id=entry["layer_entry_id"], visible=True, fill_color="#00FF00")
            scripted = await call("run_python", **boolean_bound,
                                  code="print('live Python'); result = {'cell': cell.name}")
            assert scripted["result"] == {"cell": "BOOLEANS"}
            assert "live Python" in scripted["stdout"]
            print("END_TO_END_OK", flush=True)


def main():
    with tempfile.TemporaryDirectory(prefix="klayout-live-e2e-") as temporary:
        directory = Path(temporary)
        install_bridge(directory)
        env = dict(os.environ, KLAYOUT_HOME=temporary,
                   KLAYOUT_LIVE_MCP_SESSION_DIR=str(directory / "sessions"))
        executable = env.get("KLAYOUT_EXECUTABLE", "/Applications/KLayout/klayout.app/Contents/MacOS/klayout")
        with (directory / "gui.log").open("w+") as log:
            process = subprocess.Popen([executable, "-e", "-z", "-c",
                                        str(private_config(directory))],
                                       env=env, stdout=log, stderr=log)
            try:
                deadline = time.monotonic() + 20
                while not list((directory / "sessions").glob("*.json")):
                    if process.poll() is not None or time.monotonic() > deadline:
                        log.seek(0)
                        raise RuntimeError("KLayout startup failed: " + log.read())
                    time.sleep(.1)
                anyio.run(exercise, env, directory)
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    main()
