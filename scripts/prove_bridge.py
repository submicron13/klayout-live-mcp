"""Run the isolated macOS KLayout bridge proof and clean up its process."""
import json
import os
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path
from gui_check import private_config, guarded_script

root = Path(__file__).resolve().parents[1]
home = Path(tempfile.mkdtemp(prefix="klayout-live-proof-"))
record = home / "session.json"
env = dict(os.environ, KLAYOUT_HOME=str(home), KLAYOUT_LIVE_BRIDGE_RECORD=str(record))
exe = "/Applications/KLayout/klayout.app/Contents/MacOS/klayout"
cmd = [exe, "-c", str(private_config(home)), "-rx", "-z",
       "-e", "-rr", str(guarded_script(home, root / "scripts/launch_bridge.py", exit_after=False))]
proc = subprocess.Popen(cmd, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        text=True)
try:
    import time
    deadline = time.time() + 15
    while not record.exists() and time.time() < deadline:
        time.sleep(.1)
    info = json.loads(record.read_text())
    with socket.create_connection((info["host"], info["port"]), timeout=3) as conn:
        conn.sendall((json.dumps({"v": 1, "id": "proof", "token": info["token"],
                                  "method": "ping", "params": {}}) + "\n").encode())
        response = json.loads(conn.recv(65536))
    print({"ok": response["ok"], "version": response["result"]["version"]})
finally:
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    shutil.rmtree(home, ignore_errors=True)
