"""Typed MCP wrapper for source-preserving layer booleans."""

from __future__ import annotations

from typing import Any


def register(server: Any) -> None:
    @server.mcp.tool()
    def boolean_layers(
        session_id: str,
        binding_id: str,
        operation: str,
        layer_a: int,
        datatype_a: int,
        layer_b: int,
        datatype_b: int,
        output_layer: int,
        output_datatype: int = 0,
    ) -> Any:
        params = {
            "operation": operation,
            "layer_a": layer_a,
            "datatype_a": datatype_a,
            "layer_b": layer_b,
            "datatype_b": datatype_b,
            "output_layer": output_layer,
            "output_datatype": output_datatype,
        }
        try:
            return server._forward(session_id, "boolean_layers", params, binding_id=binding_id)
        except Exception as exc:
            return server.tool_error(exc)
