"""Typed inspection and viewport MCP tools."""

from __future__ import annotations

import base64
from typing import Any

from mcp.server.fastmcp import Image


def register(server: Any) -> None:
    @server.mcp.tool()
    def list_documents(session_id: str, offset: int = 0, limit: int = 100) -> Any:
        return _call(server, session_id, "list_documents", {"offset": offset, "limit": limit})

    @server.mcp.tool()
    def bind_document(session_id: str, document_id: str, cell_name: str | None = None) -> Any:
        params: dict[str, Any] = {"document_id": document_id}
        if cell_name is not None:
            params["cell_name"] = cell_name
        return _call(server, session_id, "bind_document", params)

    @server.mcp.tool()
    def list_cells(session_id: str, binding_id: str, offset: int = 0, limit: int = 100) -> Any:
        return _call(
            server,
            session_id,
            "list_cells",
            {"binding_id": binding_id, "offset": offset, "limit": limit},
        )

    @server.mcp.tool()
    def list_layers(session_id: str, binding_id: str, offset: int = 0, limit: int = 100) -> Any:
        return _call(
            server,
            session_id,
            "list_layers",
            {"binding_id": binding_id, "offset": offset, "limit": limit},
        )

    @server.mcp.tool()
    def query_shapes(
        session_id: str,
        binding_id: str,
        layer: int,
        datatype: int = 0,
        offset: int = 0,
        limit: int = 100,
    ) -> Any:
        return _call(
            server,
            session_id,
            "query_shapes",
            {
                "binding_id": binding_id,
                "layer": layer,
                "datatype": datatype,
                "offset": offset,
                "limit": limit,
            },
        )

    @server.mcp.tool()
    def capture_viewport(
        session_id: str, binding_id: str, width: int = 1024, height: int = 768
    ) -> Any:
        result = _call(
            server,
            session_id,
            "capture_viewport",
            {
                "binding_id": binding_id,
                "width": width,
                "height": height,
            },
        )
        if isinstance(result, dict) and result.get("ok") is False:
            return result
        try:
            return Image(data=base64.b64decode(result["png_base64"], validate=True), format="png")
        except (KeyError, TypeError, ValueError) as exc:
            return {"ok": False, "error": {"code": "invalid_result", "message": str(exc)}}

    @server.mcp.tool()
    def set_viewport(
        session_id: str, binding_id: str, bbox_um: list[float] | None = None, fit: bool = False
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"binding_id": binding_id, "fit": fit}
        if bbox_um is not None:
            params["bbox_um"] = bbox_um
        return _call(server, session_id, "set_viewport", params)

    @server.mcp.tool()
    def get_context(session_id: str, binding_id: str) -> Any:
        return _call(server, session_id, "get_context", {"binding_id": binding_id})

    @server.mcp.tool()
    def get_selection(session_id: str, binding_id: str) -> Any:
        return _call(server, session_id, "get_selection", {"binding_id": binding_id})


def _call(server: Any, session_id: str, method: str, params: dict[str, Any]) -> Any:
    try:
        return server._forward(session_id, method, params, binding_id=params.get("binding_id"))
    except Exception as exc:
        return server.tool_error(exc)
