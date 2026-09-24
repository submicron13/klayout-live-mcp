"""Synchronous authenticated client for the local KLayout bridge."""

from __future__ import annotations

import itertools
import socket
import threading
import uuid
from dataclasses import dataclass
from typing import Any

from klayout_live_bridge.protocol import (
    Error,
    ProtocolError,
    Request,
    decode_response,
    encode_request,
)


class BridgeClientError(RuntimeError):
    """Base class for transport and bridge failures."""


class BridgeTimeout(BridgeClientError):
    """The request may have reached KLayout; callers must inspect its status."""

    def __init__(self, request_id: str | int, timeout: float):
        super().__init__(f"bridge request {request_id!r} timed out; outcome is uncertain")
        self.request_id, self.outcome, self.retriable = request_id, "uncertain", False
        self.timeout = timeout


class BridgeProtocolError(BridgeClientError):
    """The bridge returned an invalid or mismatched response."""


class BridgeRemoteError(BridgeClientError):
    """The bridge returned a structured failed response."""

    def __init__(self, request_id: str | int, error: Error):
        super().__init__(error.message)
        self.request_id, self.error = request_id, error
        self.code, self.outcome, self.retriable = error.code, error.outcome, error.retriable


@dataclass(frozen=True)
class BridgeSession:
    host: str
    port: int
    token: str
    session_id: str | None = None
    version: int = 1


class BridgeClient:
    """One-request-per-connection client; safe for synchronous MCP handlers."""

    def __init__(
        self,
        host: str,
        port: int,
        token: str,
        *,
        session_id: str | None = None,
        timeout: float = 10.0,
        max_frame_bytes: int = 8 * 1024 * 1024,
    ):
        if host != "127.0.0.1":
            raise ValueError("bridge host must be 127.0.0.1")
        if not isinstance(port, int) or not 0 < port < 65536:
            raise ValueError("invalid bridge port")
        if not isinstance(token, str) or not token:
            raise ValueError("token must be a non-empty string")
        self.session = BridgeSession(host, port, token, session_id)
        self.timeout = float(timeout)
        self.max_frame_bytes = int(max_frame_bytes)
        self._counter = itertools.count(1)
        self._lock = threading.Lock()

    @property
    def session_id(self) -> str | None:
        return self.session.session_id

    def request(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        *,
        request_id: str | int | None = None,
    ) -> Any:
        if not isinstance(method, str) or not method:
            raise ValueError("method must be a non-empty string")
        params = {} if params is None else params
        if not isinstance(params, dict):
            raise ValueError("params must be an object")
        rid: str | int = (
            request_id
            if request_id is not None
            else f"mcp-{next(self._counter)}-{uuid.uuid4().hex[:8]}"
        )
        payload = encode_request(Request(rid, self.session.token, method, params)).encode("utf-8")
        sent = False
        with self._lock:
            try:
                with socket.create_connection(
                    (self.session.host, self.session.port), self.timeout
                ) as sock:
                    sock.settimeout(self.timeout)
                    sock.sendall(payload)
                    sent = True
                    line = _read_frame(sock, self.max_frame_bytes)
            except TimeoutError as exc:
                raise BridgeTimeout(rid, self.timeout) from exc
            except ProtocolError as exc:
                raise BridgeProtocolError(f"invalid bridge response: {exc}") from exc
            except (OSError, ConnectionError) as exc:
                if sent:
                    raise BridgeTimeout(rid, self.timeout) from exc
                raise BridgeClientError(f"bridge connection failed: {exc}") from exc
        try:
            response = decode_response(line)
        except (ProtocolError, ValueError) as exc:
            raise BridgeProtocolError(f"invalid bridge response: {exc}") from exc
        if type(response.request_id) is not type(rid) or response.request_id != rid:
            raise BridgeProtocolError("bridge response ID does not match request")
        if not response.ok:
            assert response.error is not None
            raise BridgeRemoteError(rid, response.error)
        return response.result

    def ping(self) -> dict[str, Any]:
        result = self.request("ping")
        if not isinstance(result, dict) or result.get("version") != 1:
            raise BridgeProtocolError("bridge ping returned an incompatible version")
        if self.session_id is not None and result.get("session_id") != self.session_id:
            raise BridgeProtocolError("bridge session identity changed")
        return result

    def get_request_status(self, request_id: str | int) -> Any:
        return self.request("get_request_status", {"id": request_id})


def _read_frame(sock: socket.socket, maximum: int) -> bytes:
    data = bytearray()
    while True:
        chunk = sock.recv(min(65536, maximum + 1 - len(data)))
        if not chunk:
            raise ConnectionError("bridge closed connection before response")
        data.extend(chunk)
        newline = data.find(b"\n")
        if newline >= 0:
            if newline > maximum:
                raise ProtocolError("bridge response frame is too large")
            return bytes(data[:newline])
        if len(data) > maximum:
            raise ProtocolError("bridge response frame is too large")


__all__ = [
    "BridgeClient",
    "BridgeClientError",
    "BridgeProtocolError",
    "BridgeRemoteError",
    "BridgeSession",
    "BridgeTimeout",
]
