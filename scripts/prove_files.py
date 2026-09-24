"""Real GUI proof for document, hierarchy, and GDS/OASIS file operations."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from gui_check import private_config

ROOT = Path(__file__).resolve().parents[1]
KLAYOUT = Path("/Applications/KLayout/klayout.app/Contents/MacOS/klayout")


def call(info: dict[str, object], method: str, params: dict[str, object], ident: str) -> dict[str, object]:
    with socket.create_connection((str(info["host"]), int(info["port"])), timeout=5) as sock:
        sock.sendall((json.dumps({"v": 1, "id": ident, "token": info["token"],
                                  "method": method, "params": params}) + "\n").encode())
        return json.loads(sock.recv(8 * 1024 * 1024))


def main() -> int:
    sys_path = str(ROOT / "src")
    profile = Path(tempfile.mkdtemp(prefix="klayout-live-files-proof-"))
    process: subprocess.Popen[str] | None = None
    try:
        import sys
        sys.path.insert(0, sys_path)
        from klayout_live_mcp.installer import install_bridge
        install_bridge(profile)
        session_dir = profile / "sessions"
        env = dict(os.environ, KLAYOUT_HOME=str(profile),
                   KLAYOUT_LIVE_MCP_SESSION_DIR=str(session_dir))
        process = subprocess.Popen(
            [str(KLAYOUT), "-z", "-c", str(private_config(profile)), "-e"],
            cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        deadline = time.monotonic() + 20
        record = None
        while time.monotonic() < deadline:
            records = list(session_dir.glob("*.json")) if session_dir.exists() else []
            if records:
                record = records[0]
                break
            time.sleep(0.1)
        if record is None:
            raise RuntimeError("bridge did not publish discovery record")
        info = json.loads(record.read_text(encoding="utf-8"))
        created = call(info, "new_document", {"top_cell": "TOP", "dbu": 0.001}, "new")
        if not created.get("ok"):
            raise RuntimeError(created)
        result = created["result"]
        binding = str(result["binding_id"])
        call(info, "create_cell", {"binding_id": binding, "name": "CHILD"}, "cell")
        placed = call(info, "place_cell", {"binding_id": binding, "cell_name": "CHILD",
                                             "x": 2.5004, "y": 3.5004, "rotation": 90}, "place")
        if not placed.get("ok"):
            raise RuntimeError(placed)
        if placed["result"]["x"] != 2.5 or placed["result"]["y"] != 3.5:
            raise RuntimeError("placement coordinates were not preserved on the database grid")
        count = call(info, "run_python", {"binding_id": binding,
                                           "code": "result=sum(1 for _ in cell.each_inst())"}, "count")
        if not count.get("ok") or count["result"]["result"] != 1:
            raise RuntimeError(f"placement was not created: {count}")
        undone = call(info, "undo", {"binding_id": binding}, "undo-place")
        if not undone.get("ok"):
            raise RuntimeError(undone)
        after_undo = call(info, "run_python", {"binding_id": binding,
            "code": "result=sum(1 for _ in cell.each_inst())"}, "undo-count")
        assert after_undo["ok"] and after_undo["result"]["result"] == 0, after_undo
        # run_python opens a transaction, so even inspection clears native Redo.
        # Recreate a history entry and test uninterrupted Undo/Redo separately.
        assert call(info, "place_cell", {"binding_id": binding, "cell_name": "CHILD",
            "x": 2.5, "y": 3.5, "rotation": 90}, "place-redo")["ok"]
        assert call(info, "undo", {"binding_id": binding}, "undo-redo")["ok"]
        redone = call(info, "redo", {"binding_id": binding}, "redo-place")
        if not redone.get("ok"):
            raise RuntimeError(redone)
        after_redo = call(info, "run_python", {"binding_id": binding,
                                                "code": "result=sum(1 for _ in cell.each_inst())"}, "redo-count")
        if not after_redo.get("ok") or after_redo["result"]["result"] != 1:
            raise RuntimeError(f"Redo did not restore instance: {after_redo}")
        gds = profile / "fixture.gds"
        saved = call(info, "save_document", {"binding_id": binding, "path": str(gds)}, "save-gds")
        if not saved.get("ok") or not gds.exists():
            raise RuntimeError(saved)
        opened = call(info, "open_document", {"path": str(gds)}, "open-gds")
        if not opened.get("ok"):
            raise RuntimeError(opened)
        reopened_count = call(info, "run_python", {"binding_id": str(opened["result"]["binding_id"]),
                                                   "code": "result=sum(1 for _ in cell.each_inst())"}, "reopen-count")
        if not reopened_count.get("ok") or reopened_count["result"]["result"] != 1:
            raise RuntimeError(f"GDS round trip lost instance: {reopened_count}")
        repeated = call(info, "save_document", {"binding_id": binding, "path": str(gds),
                                                  "overwrite": True}, "save-again")
        if not repeated.get("ok"):
            raise RuntimeError(repeated)
        oasis = profile / "fixture.oas"
        saved_oasis = call(info, "save_document", {"binding_id": str(opened["result"]["binding_id"]),
                                                     "path": str(oasis)}, "save-oasis")
        if not saved_oasis.get("ok") or not oasis.exists():
            raise RuntimeError(saved_oasis)
        reopened_oasis = call(info, "open_document", {"path": str(oasis)}, "open-oasis")
        assert reopened_oasis["ok"], reopened_oasis
        oasis_count = call(info, "run_python", {"binding_id": reopened_oasis["result"]["binding_id"],
            "code": "result=sum(1 for _ in cell.each_inst())"}, "oasis-count")
        assert oasis_count["ok"] and oasis_count["result"]["result"] == 1, oasis_count
        docs = call(info, "list_documents", {}, "documents")
        assert docs["ok"] and docs["result"]["total"] == 3, docs
        print(json.dumps({"ok": True, "tabs_preserved": True, "gds": True,
                          "oasis": True, "placed_and_undo_redo": True}))
        return 0
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
