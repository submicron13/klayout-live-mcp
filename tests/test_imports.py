import importlib
import sys


def test_bridge_protocol_import_does_not_need_klayout_or_mcp(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "pya", None)
    monkeypatch.setitem(sys.modules, "klayout", None)
    monkeypatch.setitem(sys.modules, "mcp", None)
    module = importlib.import_module("klayout_live_bridge.protocol")
    client = importlib.import_module("klayout_live_mcp.client")
    assert module.PROTOCOL_VERSION == 1
    assert client.Request is module.Request


def test_external_mcp_sdk_is_available() -> None:
    from mcp.server.fastmcp import FastMCP

    assert FastMCP is not None
