"""Typed MCP wrappers for documents and hierarchy operations."""

from __future__ import annotations

from typing import Any


def register(server: Any) -> None:
    @server.mcp.tool()
    def new_document(session_id: str, top_cell: str = "TOP", dbu: float = 0.001) -> Any:
        return _call(server, session_id, "new_document", {"top_cell": top_cell, "dbu": dbu})

    @server.mcp.tool()
    def open_document(session_id: str, path: str) -> Any:
        return _call(server, session_id, "open_document", {"path": path})

    @server.mcp.tool()
    def save_document(
        session_id: str, binding_id: str, path: str | None = None, overwrite: bool = False
    ) -> Any:
        return _call(
            server,
            session_id,
            "save_document",
            {"binding_id": binding_id, "path": path, "overwrite": overwrite},
            binding_id,
        )

    @server.mcp.tool()
    def create_cell(session_id: str, binding_id: str, name: str) -> Any:
        return _call(
            server, session_id, "create_cell", {"binding_id": binding_id, "name": name}, binding_id
        )

    @server.mcp.tool()
    def place_cell(
        session_id: str,
        binding_id: str,
        cell_name: str,
        x: float = 0,
        y: float = 0,
        rotation: int = 0,
        mirror: bool = False,
    ) -> Any:
        return _call(
            server,
            session_id,
            "place_cell",
            {
                "binding_id": binding_id,
                "cell_name": cell_name,
                "x": x,
                "y": y,
                "rotation": rotation,
                "mirror": mirror,
            },
            binding_id,
        )


def _call(
    server: Any, session_id: str, method: str, params: dict[str, Any], binding_id: str | None = None
) -> Any:
    try:
        return server._forward(session_id, method, params, binding_id=binding_id)
    except Exception as exc:
        return server.tool_error(exc)
