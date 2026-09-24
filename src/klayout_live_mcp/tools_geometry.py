"""Typed geometry/history MCP tools."""

from __future__ import annotations

from typing import Any


def register(server: Any) -> None:
    for name, method in (
        ("add_box", "add_box"),
        ("add_polygon", "add_polygon"),
        ("add_path", "add_path"),
        ("add_text", "add_text"),
        ("undo", "undo"),
        ("redo", "redo"),
        ("transform_selection", "transform_selection"),
        ("delete_selection", "delete_selection"),
    ):
        _register(server, name, method)


def _register(server: Any, name: str, method: str) -> None:
    if name == "add_box":

        @server.mcp.tool()
        def add_box(
            session_id: str,
            binding_id: str,
            x1: float,
            y1: float,
            x2: float,
            y2: float,
            layer: int,
            datatype: int = 0,
        ) -> Any:
            return _call(server, session_id, method, locals())
    elif name == "add_polygon":

        @server.mcp.tool()
        def add_polygon(
            session_id: str,
            binding_id: str,
            points: list[list[float]],
            layer: int,
            datatype: int = 0,
        ) -> Any:
            return _call(server, session_id, method, locals())
    elif name == "add_path":

        @server.mcp.tool()
        def add_path(
            session_id: str,
            binding_id: str,
            points: list[list[float]],
            width: float,
            layer: int,
            datatype: int = 0,
        ) -> Any:
            return _call(server, session_id, method, locals())
    elif name == "add_text":

        @server.mcp.tool()
        def add_text(
            session_id: str,
            binding_id: str,
            text: str,
            x: float,
            y: float,
            layer: int,
            datatype: int = 0,
        ) -> Any:
            return _call(server, session_id, method, locals())
    elif name in ("undo", "redo"):

        @server.mcp.tool(name=name)
        def history(session_id: str, binding_id: str) -> Any:
            return _call(server, session_id, method, {"binding_id": binding_id})
    elif name == "delete_selection":

        @server.mcp.tool()
        def delete_selection(session_id: str, binding_id: str, snapshot_token: str) -> Any:
            return _call(server, session_id, method, locals())
    elif name == "transform_selection":

        @server.mcp.tool()
        def transform_selection(
            session_id: str,
            binding_id: str,
            snapshot_token: str,
            origin_um: list[float],
            dx: float = 0,
            dy: float = 0,
            rotation: int = 0,
            mirror: bool = False,
        ) -> Any:
            return _call(server, session_id, method, locals())


def _call(server: Any, session_id: str, method: str, values: dict[str, Any]) -> Any:
    allowed = {
        "binding_id",
        "x1",
        "y1",
        "x2",
        "y2",
        "points",
        "width",
        "layer",
        "datatype",
        "text",
        "x",
        "y",
        "snapshot_token",
        "origin_um",
        "dx",
        "dy",
        "rotation",
        "mirror",
    }
    params = {key: value for key, value in values.items() if key in allowed}
    try:
        return server._forward(session_id, method, params, binding_id=params.get("binding_id"))
    except Exception as exc:
        return server.tool_error(exc)
