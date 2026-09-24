"""MCP stdio facade for authenticated KLayout bridge sessions."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from mcp.server.fastmcp import FastMCP

from .client import BridgeClient, BridgeClientError


class MCPServer:
    """Typed discovery/session surface and private forwarding seam for later tools."""

    def __init__(self, *, records: Callable[[], Any] | Any = None, name: str = "KLayout Live MCP"):
        self.mcp = FastMCP(name)
        self._records = records if records is not None else _default_records
        self._clients: dict[str, BridgeClient] = {}
        self._register_tools()
        from .tools_reads import register

        register(self)
        from .tools_geometry import register as register_geometry

        register_geometry(self)
        from .tools_files import register as register_files

        register_files(self)
        from .tools_python import register as register_python

        register_python(self)
        from .tools_layers import register as register_layers

        register_layers(self)
        from .tools_boolean import register as register_boolean

        register_boolean(self)

    def _register_tools(self) -> None:
        @self.mcp.tool()
        def list_sessions() -> list[dict[str, Any]]:
            """List live local sessions after verifying each bridge identity."""
            raw = self._records() if callable(self._records) else self._records
            result: list[dict[str, Any]] = []
            for item in raw or ():
                if not isinstance(item, Mapping):
                    continue
                try:
                    client = BridgeClient(
                        str(item["host"]),
                        int(item["port"]),
                        str(item["token"]),
                        session_id=item.get("session_id"),
                        timeout=2.0,
                    )
                    ping = client.ping()
                except (KeyError, ValueError, BridgeClientError, OSError):
                    continue
                session_id = ping.get("session_id")
                if not isinstance(session_id, str):
                    continue
                result.append(
                    {
                        "session_id": session_id,
                        "host": client.session.host,
                        "port": client.session.port,
                        "version": ping.get("version", 1),
                        "running": True,
                    }
                )
            return result

        @self.mcp.tool()
        def connect_session(session_id: str) -> dict[str, Any]:
            """Authenticate and bind this MCP process to one bridge session."""
            record = self._record(session_id)
            if record is None:
                return _tool_error("session_not_found", "session was not found")
            try:
                client = BridgeClient(
                    str(record["host"]),
                    int(record["port"]),
                    str(record["token"]),
                    session_id=session_id,
                )
                ping = client.ping()
            except (KeyError, ValueError, BridgeClientError) as exc:
                return _tool_error("session_unavailable", str(exc), exc)
            actual = ping.get("session_id")
            if not isinstance(actual, str) or ping.get("version") != 1:
                return _tool_error(
                    "protocol_error", "bridge ping did not provide a session identity"
                )
            self._clients[actual] = client
            return {"session_id": actual, "version": ping.get("version", 1), "connected": True}

        @self.mcp.tool()
        def get_request_status(session_id: str, request_id: str | int) -> Any:
            """Inspect a retained bridge outcome by request ID."""
            try:
                return self._client(session_id).get_request_status(request_id)
            except (ValueError, BridgeClientError) as exc:
                return _tool_error(getattr(exc, "code", "bridge_error"), str(exc), exc)

    def _client(self, session_id: str) -> BridgeClient:
        try:
            return self._clients[session_id]
        except KeyError as exc:
            raise ValueError("session is not connected") from exc

    def _record(self, session_id: str) -> Mapping[str, Any] | None:
        raw = self._records() if callable(self._records) else self._records
        for record in raw or ():
            if isinstance(record, Mapping) and record.get("session_id") == session_id:
                return record
        return None

    def _forward(
        self, session_id: str, method: str, params: dict[str, Any], *, binding_id: str | None = None
    ) -> Any:
        """Private typed-tool seam; callers must register named wrappers explicitly."""
        payload = dict(params)
        if binding_id is not None:
            payload["binding_id"] = binding_id
        return self._client(session_id).request(method, payload)

    def tool_error(self, exc: Exception) -> dict[str, Any]:
        return _tool_error(getattr(exc, "code", "bridge_error"), str(exc), exc)

    def run(self) -> None:
        self.mcp.run("stdio")


def _default_records() -> list[dict[str, Any]]:
    """Read optional JSON discovery records without exposing credentials in output."""
    # Discovery owns the exact on-disk format; importing it lazily keeps server import
    # independent and allows the lifecycle agent to provide the implementation.
    try:
        from klayout_live_bridge.discovery import list_records
    except ImportError:
        return []
    try:
        records = list_records()
    except (OSError, ValueError):
        return []
    return list(records)


def create_server(*, records: Callable[[], Any] | Any = None) -> MCPServer:
    return MCPServer(records=records)


def main() -> None:
    create_server().run()


__all__ = ["MCPServer", "create_server", "main"]


def _tool_error(code: str, message: str, exc: Exception | None = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if exc is not None and hasattr(exc, "request_id"):
        error["request_id"] = exc.request_id
        error["outcome"] = getattr(exc, "outcome", "failed")
        error["retriable"] = getattr(exc, "retriable", False)
        remote = getattr(exc, "error", None)
        if remote is not None:
            error["details"] = remote.details
    return {"ok": False, "error": error}
