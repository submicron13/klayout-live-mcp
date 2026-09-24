"""Manually load the embedded proof bridge with KLayout's ``-r`` option.

Example (from the repository root)::

    .venv/bin/python scripts/prove_bridge.py

The process remains interactive; the bridge is stopped when KLayout exits.
The printed JSON line is intended for a local proof client, not discovery.
"""

from __future__ import annotations

import os
import sys

import pya

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT + "/src" not in sys.path:
    sys.path.insert(0, _ROOT + "/src")

from klayout_live_bridge.runtime import BridgeServer  # noqa: E402


def _handler(request):
    if request.method == "bridge_info":
        return {"version": 1, "application": pya.Application.instance().version()}
    raise ValueError("unknown method")


_server = BridgeServer(handler=_handler, pya_module=pya)
# Exercise the lifecycle path on every manual proof load. The second start
# must retain one timer and one listener after the idempotent stop/restart.
_server.start()
_server.stop()
_session = _server.start()
record_path = os.environ.get("KLAYOUT_LIVE_BRIDGE_RECORD")
if record_path:
    payload = dict(_session)
    record_fd = os.open(record_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(record_fd, "w") as record:
        import json
        json.dump(payload, record, separators=(",", ":"))
        record.write("\n")
    print("KLAYOUT_LIVE_BRIDGE_READY " + record_path, flush=True)
