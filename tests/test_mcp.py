import asyncio
import base64
import json
import socket
import threading
from pathlib import Path

import anyio
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from klayout_live_bridge.protocol import Response, encode_response
from klayout_live_mcp.server import MCPServer


def test_server_registers_only_named_initial_tools():
    server = MCPServer(records=[])
    tools = asyncio.run(server.mcp.list_tools())
    assert {tool.name for tool in tools} == {
        "list_sessions",
        "connect_session",
        "get_request_status",
        "capture_viewport",
        "set_viewport",
        "get_context",
        "get_selection",
        "list_documents",
        "bind_document",
        "list_cells",
        "list_layers",
        "query_shapes",
        "add_box",
        "add_polygon",
        "add_path",
        "add_text",
        "undo",
        "redo",
        "transform_selection",
        "delete_selection",
        "new_document",
        "open_document",
        "save_document",
        "create_cell",
        "place_cell",
        "set_layer_style",
        "list_layer_entries",
        "run_python",
        "boolean_layers",
    }


def test_connect_session_does_not_return_token():
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)

    def run():
        conn, _ = listener.accept()
        with conn:
            req = json.loads(conn.makefile("rb").readline())
            conn.sendall(
                encode_response(
                    Response(req["id"], True, {"version": 1, "session_id": "s"})
                ).encode()
            )
        listener.close()

    threading.Thread(target=run, daemon=True).start()
    server = MCPServer(
        records=[
            {
                "session_id": "s",
                "host": "127.0.0.1",
                "port": listener.getsockname()[1],
                "token": "secret",
            }
        ]
    )
    result = asyncio.run(
        server.mcp.call_tool(
            "connect_session",
            {"session_id": "s"},
        )
    )
    assert "token" not in str(result)


def test_real_mcp_stdio_initialize_list_and_call():
    async def exercise():
        params = StdioServerParameters(
            command=str(Path(__file__).parents[1] / ".venv/bin/python"),
            args=["-m", "klayout_live_mcp"],
            cwd=Path(__file__).parents[1],
        )
        async with stdio_client(params) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert {tool.name for tool in tools.tools} == {
                    "list_sessions",
                    "connect_session",
                    "get_request_status",
                    "capture_viewport",
                    "set_viewport",
                    "get_context",
                    "get_selection",
                    "list_documents",
                    "bind_document",
                    "list_cells",
                    "list_layers",
                    "query_shapes",
                    "add_box",
                    "add_polygon",
                    "add_path",
                    "add_text",
                    "undo",
                    "redo",
                    "transform_selection",
                    "delete_selection",
                    "new_document",
                    "open_document",
                    "save_document",
                    "create_cell",
                    "place_cell",
                    "set_layer_style",
                    "list_layer_entries",
                    "run_python",
                    "boolean_layers",
                }
                result = await session.call_tool("list_sessions", {})
                assert result.isError is False

    anyio.run(exercise)


def test_capture_tool_returns_mcp_image_content():
    server = MCPServer(records=[])
    server._clients["s"] = object()
    server._forward = lambda session_id, method, params, binding_id=None: {
        "png_base64": base64.b64encode(b"\x89PNG\r\n\x1a\n").decode()
    }
    result = asyncio.run(
        server.mcp.call_tool(
            "capture_viewport", {"session_id": "s", "binding_id": "b", "width": 10, "height": 10}
        )
    )
    assert result and result[0].type == "image"


def test_add_box_forwards_only_typed_geometry_params():
    server = MCPServer(records=[])
    seen = {}
    server._clients["s"] = object()

    def forward(session_id, method, params, binding_id=None):
        seen.update(params)
        return {"ok": True}

    server._forward = forward
    asyncio.run(
        server.mcp.call_tool(
            "add_box",
            {
                "session_id": "s",
                "binding_id": "b",
                "x1": 0,
                "y1": 0,
                "x2": 1,
                "y2": 2,
                "layer": 3,
                "datatype": 4,
            },
        )
    )
    assert seen == {
        "binding_id": "b",
        "x1": 0,
        "y1": 0,
        "x2": 1,
        "y2": 2,
        "layer": 3,
        "datatype": 4,
    }
