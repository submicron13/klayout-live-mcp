"""Embedded, GUI-thread bridge transport.

This module intentionally imports only the standard library at import time.
KLayout's ``pya`` module is supplied to :class:`BridgeServer` (or imported by
``create_server``) when the bridge is loaded inside KLayout.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import socket
import time
import uuid
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .protocol import (
    Error,
    FrameTooLarge,
    ProtocolError,
    Request,
    Response,
    decode_request,
    encode_response,
)

DEFAULT_MAX_CLIENTS = 16
DEFAULT_POLL_MS = 10
DEFAULT_HISTORY_SIZE = 256
HISTORY_TTL_SECONDS = 10 * 60
MAX_OUTPUT_BYTES = 8 * 1024 * 1024
MAX_BYTES_PER_TICK = 256 * 1024


@dataclass
class _Client:
    sock: socket.socket
    buffer: bytearray
    output: bytearray
    closing: bool = False


class BridgeError(Exception):
    """An intentional, safe error returned by a dispatch handler."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        details: Any = None,
        retriable: bool = False,
        outcome: str = "failed",
    ):
        super().__init__(message)
        self.code, self.message = code, message
        self.details, self.retriable, self.outcome = details, retriable, outcome


class BridgeServer:
    """Authenticated loopback server pumped by a KLayout ``pya.QTimer``.

    ``handler`` is called as ``handler(request)`` on the GUI thread. It may
    return any JSON-compatible value, or raise an exception which is reported
    as ``handler_error``. Built-in ``ping`` and ``get_request_status`` do not
    reach the handler. ``start`` and ``stop`` are idempotent.
    """

    def __init__(
        self,
        handler: Callable[[Request], Any] | None = None,
        *,
        pya_module: Any = None,
        host: str = "127.0.0.1",
        token: str | None = None,
        poll_ms: int = DEFAULT_POLL_MS,
        max_clients: int = DEFAULT_MAX_CLIENTS,
        history_size: int = DEFAULT_HISTORY_SIZE,
    ):
        self.handler = handler
        self._pya = pya_module
        if host != "127.0.0.1":
            raise ValueError("bridge host must be 127.0.0.1")
        self.host = host
        self.token = token or secrets.token_urlsafe(32)
        self.poll_ms = max(1, int(poll_ms))
        self.max_clients = max(1, int(max_clients))
        self.history_size = max(256, int(history_size))
        self.session_id = uuid.uuid4().hex
        self._listener: socket.socket | None = None
        self._clients: dict[int, _Client] = {}
        self._timer: Any = None
        self._started = False
        self._poll_running = False
        self._history: OrderedDict[tuple[str, str | int], tuple[float, str, Response]] = (
            OrderedDict()
        )

    @property
    def is_running(self) -> bool:
        return self._started

    @property
    def port(self) -> int | None:
        return self._listener.getsockname()[1] if self._listener is not None else None

    @property
    def session_info(self) -> dict[str, Any]:
        """Local connection information for discovery publishers.

        The token is intentionally available only to the embedded owner of
        this object; it is never sent over the wire or included in responses.
        """
        return {
            "host": self.host,
            "port": self.port,
            "token": self.token,
            "session_id": self.session_id,
            "version": 1,
        }

    def start(self) -> dict[str, Any]:
        if self._started:
            return self.session_info
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((self.host, 0))
        listener.listen(self.max_clients)
        listener.setblocking(False)
        self._listener = listener
        try:
            timer_class = getattr(self._pya, "QTimer", None) if self._pya is not None else None
            if timer_class is None:
                raise RuntimeError("pya_module with QTimer is required")
            timer = timer_class()
            timeout = getattr(timer, "timeout")
            if hasattr(timeout, "connect"):
                timeout.connect(self._poll)
            else:
                timeout(self._poll)
            timer.start(self.poll_ms)
            self._timer = timer
            self._started = True
            return self.session_info
        except Exception:
            listener.close()
            self._listener = None
            raise

    def stop(self) -> None:
        if self._timer is not None:
            try:
                self._timer.stop()
            finally:
                self._timer = None
        for client in list(self._clients.values()):
            try:
                client.sock.close()
            except OSError:
                pass
        self._clients.clear()
        if self._listener is not None:
            try:
                self._listener.close()
            except OSError:
                pass
            self._listener = None
        self._started = False

    def _poll(self) -> None:
        # User Python can process Qt events. Never dispatch a nested edit while
        # a previous operation still owns a transaction.
        if self._poll_running:
            return
        self._poll_running = True
        try:
            self._poll_once()
        finally:
            self._poll_running = False

    def _poll_once(self) -> None:
        listener = self._listener
        if listener is None:
            return
        while len(self._clients) < self.max_clients:
            try:
                sock, _ = listener.accept()
            except BlockingIOError:
                break
            except OSError:
                break
            sock.setblocking(False)
            self._clients[sock.fileno()] = _Client(sock, bytearray(), bytearray())
        for fileno, client in list(self._clients.items()):
            try:
                self._read_client(fileno, client)
                self._flush_client(fileno, client)
                if client.closing and not client.output and b"\n" not in client.buffer:
                    self._drop(fileno)
            except (OSError, ConnectionError):
                self._drop(fileno)
        self._prune_history()

    def _read_client(self, fileno: int, client: _Client) -> None:
        would_block = False
        try:
            data = client.sock.recv(65536)
        except BlockingIOError:
            data = b""
            would_block = True
        if data:
            client.buffer.extend(data)
        elif not would_block:
            client.closing = True
            if not client.buffer and not client.output:
                self._drop(fileno)
                return
        if len(client.buffer) > 8 * 1024 * 1024 + 1 and b"\n" not in client.buffer:
            self._drop(fileno)
            return
        dispatched = 0
        while b"\n" in client.buffer and dispatched < 64:
            line, _, rest = client.buffer.partition(b"\n")
            client.buffer = bytearray(rest)
            if not line:
                dispatched += 1
                continue
            try:
                request = decode_request(line)
            except FrameTooLarge:
                self._queue(
                    client,
                    Response(
                        "unknown", False, error=Error("frame_too_large", "frame exceeds maximum")
                    ),
                )
                self._drop(fileno)
                return
            except ProtocolError as exc:
                self._queue(
                    client, Response("unknown", False, error=Error("protocol_error", str(exc)))
                )
                dispatched += 1
                continue
            response = self._handle(request)
            self._queue(client, response)
            dispatched += 1
            if len(client.output) > MAX_OUTPUT_BYTES:
                self._drop(fileno)
                return
        if len(client.buffer) > 8 * 1024 * 1024:
            self._drop(fileno)

    def _handle(self, request: Request) -> Response:
        try:
            authenticated = hmac.compare_digest(
                request.token.encode("utf-8"), self.token.encode("utf-8")
            )
        except (TypeError, UnicodeError):
            authenticated = False
        if not authenticated:
            return Response(
                request.request_id, False, error=Error("auth_failed", "authentication failed")
            )
        fingerprint = hashlib.sha256(
            json.dumps(
                {"method": request.method, "params": request.params},
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode()
        ).hexdigest()
        key = (type(request.request_id).__name__, request.request_id)
        self._prune_history()
        prior = self._history.get(key)
        if prior is not None:
            _, old_fingerprint, old_response = prior
            if hmac.compare_digest(old_fingerprint, fingerprint):
                return old_response
            return Response(
                request.request_id,
                False,
                error=Error("request_id_reuse", "request ID was already used"),
            )
        if request.method == "ping":
            response = Response(
                request.request_id, True, {"version": 1, "session_id": self.session_id}
            )
        elif request.method == "get_request_status":
            response = self._status(request)
        elif self.handler is None:
            response = Response(
                request.request_id, False, error=Error("method_not_found", "unknown method")
            )
        else:
            try:
                response = Response(request.request_id, True, self.handler(request))
            except BridgeError as exc:
                response = Response(
                    request.request_id,
                    False,
                    error=Error(exc.code, exc.message, exc.details, exc.retriable, exc.outcome),
                )
            except Exception:
                response = Response(
                    request.request_id, False, error=Error("handler_error", "bridge handler failed")
                )
        try:
            encode_response(response)
        except Exception:
            response = Response(
                request.request_id,
                False,
                error=Error("output_error", "handler returned an invalid result"),
            )
        self._history[key] = (time.monotonic(), fingerprint, response)
        self._history.move_to_end(key)
        while len(self._history) > self.history_size:
            self._history.popitem(last=False)
        return response

    def _status(self, request: Request) -> Response:
        requested = request.params.get("id")
        if isinstance(requested, bool) or not isinstance(requested, (str, int)):
            return Response(
                request.request_id,
                False,
                error=Error("invalid_params", "id must be a string or integer"),
            )
        prior = self._history.get((type(requested).__name__, requested))
        if prior is None:
            return Response(
                request.request_id,
                False,
                error=Error("request_outcome_unknown", "request outcome is unknown"),
            )
        outcome = prior[2]
        if outcome.ok:
            return Response(
                request.request_id,
                True,
                {"id": requested, "outcome": "completed", "result": outcome.result},
            )
        assert outcome.error is not None
        return Response(
            request.request_id,
            True,
            {"id": requested, "outcome": outcome.error.outcome, "error": outcome.error.as_dict()},
        )

    @staticmethod
    def _queue(client: _Client, response: Response) -> None:
        try:
            frame = encode_response(response).encode("utf-8")
        except Exception:
            frame = encode_response(
                Response(
                    response.request_id,
                    False,
                    error=Error("output_too_large", "response exceeds maximum"),
                )
            ).encode("utf-8")
        client.output.extend(frame)

    def _flush_client(self, fileno: int, client: _Client) -> None:
        sent_this_tick = 0
        while client.output and sent_this_tick < MAX_BYTES_PER_TICK:
            try:
                sent = client.sock.send(client.output[: MAX_BYTES_PER_TICK - sent_this_tick])
            except BlockingIOError:
                return
            if sent <= 0:
                self._drop(fileno)
                return
            del client.output[:sent]
            sent_this_tick += sent

    def _drop(self, fileno: int) -> None:
        client = self._clients.pop(fileno, None)
        if client is not None:
            try:
                client.sock.close()
            except OSError:
                pass

    def _prune_history(self) -> None:
        cutoff = time.monotonic() - HISTORY_TTL_SECONDS
        while self._history and (
            len(self._history) > self.history_size or next(iter(self._history.values()))[0] < cutoff
        ):
            self._history.popitem(last=False)


def create_server(handler: Callable[[Request], Any] | None = None, **kwargs: Any) -> BridgeServer:
    """Create a server using the embedded interpreter's :mod:`pya`."""
    import pya

    kwargs.setdefault("pya_module", pya)
    return BridgeServer(handler, **kwargs)
