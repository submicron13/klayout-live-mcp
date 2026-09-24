# External MCP transport

`klayout_live_mcp.client.BridgeClient` is a synchronous, authenticated client for the loopback bridge. Each request opens one TCP connection, sends one protocol request, reads one bounded response frame, and closes the connection. Calls are serialized per client instance so MCP handlers cannot overwrite request state. Tokens stay inside the client and are never returned by MCP tools.

`BridgeClient.ping()` verifies the bridge protocol `version` and, when supplied, the expected `session_id`. `get_request_status(id)` uses the bridge protocol's `params.id` field. A timeout or disconnect after the request was sent raises `BridgeTimeout` with `outcome="uncertain"` and the request ID; callers must inspect status and must not retry automatically. A structured bridge error raises `BridgeRemoteError` with its safe code/outcome/retriable fields.

The stdio MCP server registers the discovery, inspection, viewport, geometry, selection, hierarchy, file, layer presentation, boolean, history, and Python tools listed in PLAN.md. `list_sessions` reads local discovery records, pings each candidate, and returns only verified session metadata. `connect_session(session_id)` resolves credentials from the private discovery record and stores the client by bridge session identity; credentials are never tool arguments or results. Typed tools call the server's private `_forward(session_id, method, params, binding_id=...)` seam. There is intentionally no public arbitrary-dispatch tool.

`capture_viewport` asks the bound GUI view for a PNG at 1024×768 by default (each dimension is bounded at 2048), then returns FastMCP image content. `set_viewport` accepts a four-number `bbox_um` or `fit=true`; the embedded implementation runs on the GUI thread and uses the resolved bound view, so it does not redirect geometry edits when the user changes tabs.

The package imports no KLayout module. Run the server with `python -m klayout_live_mcp`; the project console entrypoint is configured separately in packaging metadata.
