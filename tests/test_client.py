import json
import socket
import threading
import time

import pytest

from klayout_live_bridge.protocol import Error, Response, encode_response
from klayout_live_bridge.runtime import BridgeServer
from klayout_live_mcp.client import BridgeClient, BridgeRemoteError, BridgeTimeout


class _Signal:
    def connect(self, callback):
        self.callback = callback


class _Timer:
    instances = []

    def __init__(self):
        self.timeout = _Signal()
        _Timer.instances.append(self)

    def start(self, interval):
        self.interval = interval

    def stop(self):
        pass


class _Pya:
    QTimer = _Timer


def _server(handler):
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)

    def run():
        conn, _ = listener.accept()
        with conn:
            line = conn.makefile("rb").readline()
            handler(conn, json.loads(line))
        listener.close()

    threading.Thread(target=run, daemon=True).start()
    return listener.getsockname()[1]


def test_request_round_trip_and_ping():
    def handle(conn, req):
        assert req["token"] == "secret"
        result = (
            {"version": 1, "session_id": "s1"} if req["method"] == "ping" else {"ok": req["params"]}
        )
        conn.sendall(encode_response(Response(req["id"], True, result)).encode())

    client = BridgeClient("127.0.0.1", _server(handle), "secret", session_id="s1")
    assert client.ping()["session_id"] == "s1"


def test_remote_error_is_structured():
    def handle(conn, req):
        conn.sendall(
            encode_response(
                Response(req["id"], False, error=Error("bad", "safe message", outcome="failed"))
            ).encode()
        )

    with pytest.raises(BridgeRemoteError) as caught:
        BridgeClient("127.0.0.1", _server(handle), "secret").request("x")
    assert caught.value.code == "bad"


def test_timeout_is_uncertain_and_does_not_retry():
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)

    def run():
        conn, _ = listener.accept()
        time.sleep(0.1)
        conn.close()
        listener.close()

    threading.Thread(target=run, daemon=True).start()
    with pytest.raises(BridgeTimeout) as caught:
        BridgeClient("127.0.0.1", listener.getsockname()[1], "secret", timeout=0.01).request(
            "mutate"
        )
    assert caught.value.outcome == "uncertain" and caught.value.retriable is False


def test_client_with_real_bridge_runtime_and_timer_pump():
    server = BridgeServer(pya_module=_Pya, token="secret", handler=lambda req: req.params)
    server.start()
    result = {}

    def call():
        result["value"] = BridgeClient(
            "127.0.0.1", server.port, "secret", session_id=server.session_id
        ).ping()

    thread = threading.Thread(target=call)
    thread.start()
    for _ in range(200):
        _Timer.instances[-1].timeout.callback()
        time.sleep(0.002)
        if not thread.is_alive():
            break
    thread.join(1)
    server.stop()
    assert result["value"]["version"] == 1
