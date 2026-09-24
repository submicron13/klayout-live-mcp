from __future__ import annotations

from typing import Any


def register(server: Any) -> None:
    @server.mcp.tool()
    def run_python(session_id: str, binding_id: str, code: str, label: str = "Python edit") -> Any:
        try:
            return server._forward(
                session_id,
                "run_python",
                {"binding_id": binding_id, "code": code, "label": label},
                binding_id=binding_id,
            )
        except Exception as exc:
            return server.tool_error(exc)
