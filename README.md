# KLayout Live MCP

Control a running KLayout editor through MCP. The embedded bridge operates on
open, unsaved layouts; the external server does not keep a second layout database.

Initial supported configuration: macOS, KLayout **0.30.5**, Python 3.11+ for the
external server. The bridge uses KLayout's bundled Python and standard library.

## Install

From this repository, with [uv](https://docs.astral.sh/uv/) installed:

```sh
uv sync --locked
uv run klayout-live-mcp-install install-bridge --klayout-home ~/.klayout
```

`--klayout-home` is the exact KLayout configuration directory, not its parent.
The installer adds a package under `python/` and an autorun macro under
`pymacros/`. It preserves unrelated and locally modified files.

Restart KLayout when convenient, in **editor mode**. The bridge starts
automatically. The **Tools** menu contains **KLayout Live: Status**, **Stop**, and
**Restart**. Restart changes session identity; rediscover and reconnect.

Configure your MCP client to launch the external server over stdio. Replace the
example path with your actual checkout path:

```json
{
  "mcpServers": {
    "klayout-live": {
      "command": "/absolute/path/klayout-live-mcp/.venv/bin/python",
      "args": ["-m", "klayout_live_mcp"]
    }
  }
}
```

After package installation, `klayout-live-mcp` is also a console command. Client
configuration formats vary; the command and arguments remain the same.
Credentials are discovered privately, never supplied as tool arguments.

## Live workflow

1. `list_sessions`, then `connect_session(session_id)`.
2. `list_documents`, then `bind_document(document_id, cell_name)`; retain the
   binding ID. Or use `new_document` / `open_document` to get one.
3. Inspect with `get_context`, `list_cells`, `list_layers`, `query_shapes`, and
   `get_selection`. `capture_viewport` returns an image to the client.
4. Draw with `add_box`, `add_polygon`, `add_path`, or `add_text`; use `create_cell`
   and `place_cell` for hierarchy. Selection edits require a fresh snapshot token.
5. Use `undo` / `redo` or KLayout's native history. Save explicitly with
   `save_document`; ordinary edits do not write files.

Geometry uses micrometers in the bound cell's coordinates and snaps to its
database grid. Each typed geometry operation is one native Undo transaction.
Tab changes do not retarget a binding. Reloaded or closed documents require a
new binding. Selection edits target direct objects; descendant and edit-in-place
contexts are rejected.

`list_layer_entries` identifies display entries for `set_layer_style`.
Presentation settings are not geometry Undo operations. `boolean_layers`
combines two cell-local layers into a distinct output layer, preserving sources.
`run_python` supports advanced operations with the live `pya`, `view`, `cellview`,
`layout`, and `cell` objects.

Python executes with full application access and a fresh namespace per call.
Every Python call opens a native transaction, including inspection scripts, and
therefore clears pending Redo history. Long scripts can block KLayout. A timeout or lost connection does **not** cancel
an edit: inspect `get_request_status` using the returned request ID. The client
does not automatically retry edits. Failed scripts may leave partial edits
available to Undo; arbitrary Python can also act outside geometry history.

## Troubleshooting

- **No sessions:** restart KLayout after installation; check its macro console
  and Tools → KLayout Live: Status.
- **Viewer mode:** launch KLayout with `-e` or enable editing in its settings.
- **Stale target/selection:** rebind the document or read the selection again.
- **Stopped bridge:** use Tools → KLayout Live: Restart, then rediscover.
- **Uncertain outcome:** inspect the layout and retained request status;
  restarting discards the bridge's recent request history.

Private discovery records live in
`~/Library/Application Support/klayout-live-mcp/sessions`. Tests can override this
with `KLAYOUT_LIVE_MCP_SESSION_DIR`. Networking is IPv4 loopback only.

```sh
uv run klayout-live-mcp-install uninstall-bridge --klayout-home ~/.klayout
```

The running bridge stops when KLayout exits or via its Stop action. Uninstall
preserves files modified since installation.

## Development and validation

```sh
uv run pytest
uv run ruff check .
uv build
uv run python scripts/prove_installed_autorun.py
uv run python scripts/prove_end_to_end.py
```

GUI probes use disposable profiles and suppress startup tips. Never use a
working document as a test fixture. See [PLAN.md](PLAN.md), the
[review ledger](docs/implementation-status.md), [wire protocol](docs/protocol.md),
and [verified KLayout APIs](docs/klayout-api.md).

Linux/Windows validation, remote access, background notifications, and dedicated
DRC/PCell tools are outside this release.
