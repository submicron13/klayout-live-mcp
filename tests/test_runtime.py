import socket

from klayout_live_bridge.protocol import Request, decode_response, encode_request
from klayout_live_bridge.runtime import BridgeServer


class _Signal:
    def connect(self, callback):
        self.callback = callback


class _Timer:
    instances = []

    def __init__(self):
        self.timeout = _Signal()
        self.started = False
        _Timer.instances.append(self)

    def start(self, interval):
        self.interval = interval
        self.started = True

    def stop(self):
        self.started = False


class _Pya:
    QTimer = _Timer


def _exchange(server, request):
    client = socket.create_connection((server.host, server.port), timeout=1)
    client.sendall(encode_request(request).encode())
    for _ in range(40):
        _Timer.instances[-1].timeout.callback()
    data = client.recv(1 << 20)
    client.close()
    return decode_response(data)


def test_start_stop_is_idempotent_and_ping_is_authenticated():
    server = BridgeServer(pya_module=_Pya, token="secret")
    first = server.start()
    second = server.start()
    assert first == second and server.is_running
    good = _exchange(server, Request("p", "secret", "ping", {}))
    assert good.ok and good.result["version"] == 1
    assert good.result["session_id"] == server.session_id
    bad = _exchange(server, Request("bad", "wrong", "ping", {}))
    assert not bad.ok and bad.error.code == "auth_failed"
    server.stop()
    server.stop()
    assert not server.is_running and not _Timer.instances[-1].started


def test_handler_duplicate_and_status_do_not_execute_twice():
    calls = []
    server = BridgeServer(
        pya_module=_Pya, token="secret", handler=lambda req: calls.append(req.params) or {"ok": 1}
    )
    server.start()
    req = Request("one", "secret", "later_method", {"x": 2})
    assert _exchange(server, req).result == {"ok": 1}
    assert _exchange(server, req).result == {"ok": 1}
    assert calls == [{"x": 2}]
    status = _exchange(server, Request("status", "secret", "get_request_status", {"id": "one"}))
    assert status.ok and status.result["outcome"] == "completed"
    reuse = _exchange(server, Request("one", "secret", "later_method", {"x": 3}))
    assert not reuse.ok and reuse.error.code == "request_id_reuse"
    server.stop()


def test_auth_failures_do_not_poison_history_and_ids_are_typed():
    server = BridgeServer(pya_module=_Pya, token="秘密", handler=lambda req: req.params)
    server.start()
    assert not _exchange(server, Request(1, "wrong", "ping", {})).ok
    assert _exchange(server, Request(1, "秘密", "ping", {})).ok
    assert _exchange(server, Request("1", "秘密", "ping", {})).ok
    server.stop()


def test_pipelined_requests_are_drained_over_multiple_ticks():
    server = BridgeServer(pya_module=_Pya, token="secret", handler=lambda req: req.params)
    server.start()
    client = socket.create_connection((server.host, server.port), timeout=1)
    for i in range(70):
        client.sendall(encode_request(Request(f"r{i}", "secret", "echo", {"i": i})).encode())
    for _ in range(5):
        _Timer.instances[-1].timeout.callback()
    data = bytearray()
    while data.count(b"\n") < 70:
        data.extend(client.recv(1 << 20))
    assert data.count(b"\n") == 70
    client.close()
    server.stop()


def test_invalid_handler_output_is_retained_as_safe_failure():
    server = BridgeServer(pya_module=_Pya, token="secret", handler=lambda req: object())
    server.start()
    response = _exchange(server, Request("bad-output", "secret", "echo", {}))
    assert not response.ok and response.error.code == "output_error"
    server.stop()


def test_closed_clients_are_reclaimed():
    server = BridgeServer(pya_module=_Pya, token="secret", max_clients=2)
    server.start()
    for i in range(8):
        client = socket.create_connection((server.host, server.port), timeout=1)
        client.sendall(encode_request(Request(i, "secret", "ping", {})).encode())
        _Timer.instances[-1].timeout.callback()
        client.close()
        _Timer.instances[-1].timeout.callback()
    assert len(server._clients) < 2
    server.stop()


def test_wrong_token_cannot_read_previously_authenticated_result():
    server = BridgeServer(pya_module=_Pya, token="secret", handler=lambda req: "private")
    server.start()
    try:
        assert _exchange(server, Request("same", "secret", "read", {})).result == "private"
        rejected = _exchange(server, Request("same", "wrong", "read", {}))
        assert rejected.error.code == "auth_failed"
        assert rejected.result is None
    finally:
        server.stop()


def test_half_closed_pipeline_drains_across_tick_budget():
    server = BridgeServer(pya_module=_Pya, token="secret")
    server.start()
    try:
        with socket.create_connection((server.host, server.port), timeout=1) as client:
            client.sendall(
                b"".join(
                    encode_request(Request(i, "secret", "ping", {})).encode() for i in range(130)
                )
            )
            client.shutdown(socket.SHUT_WR)
            for _ in range(8):
                server._poll()
            data = bytearray()
            while chunk := client.recv(1 << 20):
                data.extend(chunk)
            assert data.count(b"\n") == 130
    finally:
        server.stop()


def test_poll_cannot_reenter_from_script_processing_qt_events():
    server = BridgeServer(pya_module=_Pya, token="secret")
    calls = []

    def dispatch_once():
        calls.append("dispatch")
        server._poll()

    server._poll_once = dispatch_once
    server._poll()
    assert calls == ["dispatch"]
