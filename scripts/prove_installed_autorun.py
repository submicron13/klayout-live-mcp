"""Verify installed autorun and menu lifecycle using the quiet private GUI profile."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from gui_check import private_config, guarded_script


ROOT = Path(__file__).resolve().parents[1]
KLAYOUT = Path("/Applications/KLayout/klayout.app/Contents/MacOS/klayout")


def _request(info: dict[str, object], method: str, request_id: str) -> dict[str, object]:
    with socket.create_connection((str(info["host"]), int(info["port"])), timeout=3) as sock:
        payload = {"v": 1, "id": request_id, "token": info["token"],
                   "method": method, "params": {}}
        sock.sendall((json.dumps(payload) + "\n").encode())
        return json.loads(sock.recv(65536))


def main() -> int:
    if not KLAYOUT.exists():
        raise SystemExit(f"KLayout not found: {KLAYOUT}")
    sys.path.insert(0, str(ROOT / "src"))
    from klayout_live_mcp.installer import install_bridge

    profile = Path(tempfile.mkdtemp(prefix="klayout-live-autorun-proof-"))
    check_script = profile / "verify_menu.py"
    check_script.write_text(
        "import os, pya\n"
        "menu = pya.Application.instance().main_window().menu()\n"
        "actions = {name: menu.action('tools_menu.' + name) for name in (\n"
        "    'klayout_live_status', 'klayout_live_stop', 'klayout_live_restart')}\n"
        "if any(value is None for value in actions.values()):\n"
        "    raise RuntimeError('lifecycle menu action missing')\n"
        "actions['klayout_live_status'].trigger()\n"
        "actions['klayout_live_stop'].trigger()\n"
        "actions['klayout_live_restart'].trigger()\n"
        "open(os.environ['KLAYOUT_LIVE_MENU_CHECK'], 'w').write('status\\nstop\\nrestart\\n')\n",
        encoding="utf-8",
    )
    process: subprocess.Popen[str] | None = None
    try:
        install_bridge(profile)
        session_dir = profile / "sessions"
        env = dict(os.environ, KLAYOUT_HOME=str(profile),
                   KLAYOUT_LIVE_MCP_SESSION_DIR=str(session_dir),
                   KLAYOUT_LIVE_MENU_CHECK=str(profile / "menu.txt"))
        process = subprocess.Popen(
            [str(KLAYOUT), "-c", str(private_config(profile)), "-z",
             "-e", "-rr", str(guarded_script(profile, check_script, exit_after=False))],
            cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True,
        )
        deadline = time.monotonic() + 20
        record: Path | None = None
        while time.monotonic() < deadline:
            records = list(session_dir.glob("*.json")) if session_dir.exists() else []
            if records:
                record = records[0]
                break
            time.sleep(0.1)
        if record is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            output = process.stdout.read(4000) if process.stdout else ""
            raise RuntimeError(f"installed autorun did not publish discovery record: {output}")
        # The menu script intentionally rotates the record while this proof
        # is starting.  Read the current record and retry across that atomic
        # replacement so the ping proves the post-restart session.
        ping: dict[str, object] | None = None
        info: dict[str, object] = {}
        for _ in range(30):
            current = next(iter(session_dir.glob("*.json")), record)
            try:
                info = json.loads(current.read_text(encoding="utf-8"))
                ping = _request(info, "ping", "autorun-ping")
                break
            except (OSError, ValueError, ConnectionError):
                time.sleep(0.1)
        if ping is None:
            raise RuntimeError("authenticated ping failed after lifecycle restart")
        if not ping.get("ok"):
            raise RuntimeError(f"authenticated ping failed: {ping}")
        menu_file = profile / "menu.txt"
        menu_deadline = time.monotonic() + 5
        while time.monotonic() < menu_deadline and not menu_file.exists():
            time.sleep(0.1)
        menu_text = (profile / "menu.txt").read_text(encoding="utf-8") \
            if (profile / "menu.txt").exists() else ""
        if menu_text != "status\nstop\nrestart\n":
            raise RuntimeError(f"menu API unavailable for validation: {menu_text}")
        print(json.dumps({"ok": True, "session_id": ping["result"]["session_id"],
                          "menus": ["Status", "Stop", "Restart"]}))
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
