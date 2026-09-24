"""Typed MCP wrappers for layer presentation controls."""

from __future__ import annotations

from typing import Any


def register(server: Any) -> None:
    @server.mcp.tool()
    def list_layer_entries(
        session_id: str, binding_id: str, offset: int = 0, limit: int = 100
    ) -> Any:
        try:
            return server._forward(
                session_id,
                "list_layer_entries",
                {"offset": offset, "limit": limit},
                binding_id=binding_id,
            )
        except Exception as exc:
            return server.tool_error(exc)

    @server.mcp.tool()
    def set_layer_style(
        session_id: str,
        binding_id: str,
        layer_entry_id: str,
        visible: bool | None = None,
        fill_color: str | None = None,
        frame_color: str | None = None,
        stipple: int | None = None,
        line_style: int | None = None,
    ) -> Any:
        params = {"layer_entry_id": layer_entry_id}
        for key, value in (
            ("visible", visible),
            ("fill_color", fill_color),
            ("frame_color", frame_color),
            ("stipple", stipple),
            ("line_style", line_style),
        ):
            if value is not None:
                params[key] = value
        try:
            return server._forward(session_id, "set_layer_style", params, binding_id=binding_id)
        except Exception as exc:
            return server.tool_error(exc)
