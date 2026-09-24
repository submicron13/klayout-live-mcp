# KLayout Live MCP

Connect an MCP-compatible AI assistant to a running KLayout editor. Inspect and
edit open layouts, including unsaved changes, and capture the current viewport.

The connection has two parts:

```text
MCP client → external Python server (stdio) → local bridge inside KLayout
```

The bridge edits KLayout's live database on its GUI thread. It does not maintain
a separate copy of your layout or save files automatically.

## Requirements

- **macOS with KLayout 0.30.5** — the validated application configuration.
- **Python 3.11 or newer** for the external MCP server.
- **uv** available in your terminal, or Python's `venv` and `pip` as an alternative.
- An MCP client that can launch a local **stdio** server and display image results.
- A local checkout of this repository. No published package or remote repository
  URL is assumed by these instructions.

KLayout uses its own bundled Python. Do not install MCP dependencies into
KLayout's Python environment. Linux and Windows GUI behavior is not yet validated.

## Installation

### 1. Install the external server

Open a terminal in the repository directory:

```sh
cd /absolute/path/to/klayout-live-mcp
uv sync --locked --no-dev
```

This creates `.venv` with the server and its runtime dependencies. Replace the
example directory with your checkout path.

If you are not using uv, create a virtual environment and install the project:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
```

The pip alternative does not use `uv.lock`.

### 2. Install the bridge into KLayout

From the repository directory:

```sh
.venv/bin/klayout-live-mcp-install install-bridge --klayout-home "$HOME/.klayout"
```

`--klayout-home` must be the configuration directory used by your KLayout
installation, not its parent. Use your custom profile path if you have one.
The default profile used for macOS testing is `~/.klayout`.

The installer creates:

| Location within the profile | Purpose |
|---|---|
| `python/klayout_live_bridge/` | Embedded bridge code |
| `pymacros/klayout_live_mcp_autorun.lym` | Startup macro |
| `klayout-live-mcp.manifest.json` | File ownership and hashes for updates/removal |

Existing unrelated files and locally modified bridge files are preserved.
The installer does not change your layout files or KLayout preferences.

### 3. Start KLayout in editor mode

Restart KLayout after installation so it loads the startup macro. To explicitly
launch the tested application in editor mode:

```sh
/Applications/KLayout/klayout.app/Contents/MacOS/klayout -e
```

Adjust that executable path if KLayout is installed elsewhere. The bridge starts
automatically; you do not need to run a macro manually each time.

In KLayout's **Tools** menu, look for:

- **KLayout Live: Status** — reports bridge status in the status area.
- **KLayout Live: Stop** — stops accepting requests.
- **KLayout Live: Restart** — starts a fresh bridge session.

Restarting the bridge changes its session identity and invalidates old bindings.

### 4. Configure your MCP client

Add a local stdio server using the virtual environment's absolute Python path.
For clients that use the `mcpServers` JSON format:

```json
{
  "mcpServers": {
    "klayout-live": {
      "command": "/absolute/path/to/klayout-live-mcp/.venv/bin/python",
      "args": ["-m", "klayout_live_mcp"]
    }
  }
}
```

Replace the placeholder with your checkout path before saving. Use an absolute path rather than `~`;
clients do not necessarily expand shell syntax.

If your client provides a configuration form instead of JSON, enter:

| Field | Value |
|---|---|
| Name | `klayout-live` |
| Transport | `stdio` |
| Command | Absolute path to `.venv/bin/python` |
| Arguments | `-m`, `klayout_live_mcp` |

Configuration file locations and formats depend on your client. Merge this entry
with existing servers, then reload the client's MCP connections as needed.
The installer does not configure your MCP client automatically.

The MCP client launches the external server. Running it directly in a terminal
will wait for MCP protocol input; it is not an interactive command prompt.
No URL, fixed port, API key, or manually copied bridge token is needed.

### 5. Verify the connection

With KLayout running, ask your assistant:

> Use klayout-live to list running KLayout sessions. Connect to my session and
> list its open documents without making changes.

The assistant should call `list_sessions`, `connect_session`, and
`list_documents`. An empty document list is normal if no layouts are open.
If multiple KLayout processes are running, choose the intended session before
editing. See [Troubleshooting](#troubleshooting) if no session appears.

## Using the MCP

### Start with an existing layout

Open a layout in KLayout, then ask:

> Connect to KLayout, list the open documents, and bind to cell TOP in the layout
> I am working on. Inspect its layers and capture the viewport. Do not save it.

Bindings identify a particular document and cell. Switching tabs or navigating
the hierarchy does not redirect edits to another target. Closing or reloading a
document requires a new binding.

The normal tool sequence is:

1. `list_sessions()` → choose a `session_id`.
2. `connect_session(session_id)`.
3. `list_documents(session_id)` → choose a `document_id`.
4. `bind_document(session_id, document_id, cell_name)` → retain `binding_id`.
5. Pass both `session_id` and `binding_id` to inspection and editing tools.

IDs are opaque values returned by the tools; do not invent or reuse IDs from a
previous bridge session. `new_document` and `open_document` return a binding
without a separate bind step.

### Create and edit a scratch layout

A useful first editing prompt is:

> Create a new document with top cell MCP_DEMO and a 0.001 micrometer database
> unit. On layer 1, datatype 0, draw a box from (0, 0) to (10, 20) micrometers.
> Fit the viewport and show me an image. Leave the document unsaved.

For a direct tool call, `add_box` takes arguments like these. Substitute the IDs
returned by your session and document tools:

```json
{
  "session_id": "<session_id>",
  "binding_id": "<binding_id>",
  "x1": 0,
  "y1": 0,
  "x2": 10,
  "y2": 20,
  "layer": 1,
  "datatype": 0
}
```

Coordinates and widths are in **micrometers**, in the bound cell's coordinate
system, and snap to its database grid. `dbu=0.001` means one database unit is
0.001 µm. Geometry that collapses on that grid is rejected.

### Edit selected objects

Select shapes or individual cell instances in KLayout, then ask:

> Read my current selection and move it 5 micrometers in X and 0 in Y, using
> origin (0, 0). Capture the result without saving.

The assistant must call `get_selection` first and supply its `snapshot_token` to
`transform_selection` or `delete_selection`. Changing the selection or its
geometry makes the snapshot stale; read it again before editing.

Only direct objects in the bound cell are supported. Descendant and
edit-in-place selections are rejected. Transform origins are explicit;
orthogonal rotations are 0, 90, 180, or 270 degrees.

### Undo, redo, and save

Each typed geometry edit creates one native Undo transaction. MCP `undo` and
`redo` use the document's native history, which also contains manual edits.
KLayout's ordinary Undo/Redo controls work too.

Saving is explicit:

> Save the bound scratch document to /absolute/path/MCP_DEMO.gds.

`save_document` supports GDS and OASIS (`.gds`, `.oas`, `.oasis`). An unsaved
document needs a path. Replacing an existing file at a different destination
requires `overwrite=true`. `open_document` and `new_document` create new tabs.

### Tool reference

| Purpose | Tools |
|---|---|
| Session discovery | `list_sessions`, `connect_session` |
| Documents and binding | `list_documents`, `bind_document`, `get_context` |
| Inspection | `list_cells`, `list_layers`, `query_shapes`, `get_selection` |
| Viewport | `set_viewport`, `capture_viewport` |
| Drawing | `add_box`, `add_polygon`, `add_path`, `add_text` |
| Hierarchy | `create_cell`, `place_cell` |
| Selection editing | `transform_selection`, `delete_selection` |
| Files | `new_document`, `open_document`, `save_document` |
| Layer appearance | `list_layer_entries`, `set_layer_style` |
| Boolean geometry | `boolean_layers` |
| History and recovery | `undo`, `redo`, `get_request_status` |
| Python execution | `run_python` |

Inspection lists use bounded pagination with `offset` and `limit` where exposed.
`capture_viewport` returns PNG image content, including unsaved geometry.
`set_viewport` accepts either `fit=true` or a `bbox_um` rectangle.

Use `list_layer_entries` to obtain the `layer_entry_id` for `set_layer_style`.
Visibility, fill/frame colors, and built-in stipple/line styles affect appearance;
presentation changes are not promised geometry Undo behavior.

`boolean_layers` supports `union`, `intersection`, `subtraction`, and `xor` on
direct cell-owned polygonal geometry. Boxes and paths are converted; text and
descendant geometry are excluded. Both input layers are preserved. The distinct
output layer's existing geometry is replaced in one Undo transaction.

### Advanced Python and timeout recovery

`run_python` executes inside KLayout with `pya`, `view`, `cellview`, `layout`, and
`cell` available. Each call gets a fresh namespace. Assign a JSON-compatible
value to `result` to return it; stdout and stderr are captured with size limits.
For example, pass this as the tool's `code`:

```python
print(cell.name)
result = {"cell_name": cell.name, "dbu_um": layout.dbu}
```

Python has full application access. Long scripts can block the GUI. Every call
opens a native transaction, including inspection scripts, and therefore clears
pending Redo history. Failed scripts can leave partial changes; arbitrary Python
can perform actions outside geometry Undo.

A timeout or lost connection **does not cancel execution**. Use the error's
request ID with `get_request_status(session_id, request_id)` and inspect the
layout before deciding what to do next. The client does not automatically retry
edits. Restarting the bridge discards its retained request history.

## Updating and uninstalling

After updating the repository, refresh dependencies and reinstall the bridge:

```sh
uv sync --locked --no-dev
.venv/bin/klayout-live-mcp-install install-bridge --klayout-home "$HOME/.klayout"
```

For the pip installation method, rerun `.venv/bin/python -m pip install .`
instead of `uv sync`. Fully restart KLayout to load updated Python modules;
the bridge's menu Restart action alone does not reload code. Restart the MCP
client's server connection as well.

The installer preserves bridge files you edited locally. If an update appears
not to take effect, compare those files with the checkout and reconcile your
changes before reinstalling.

To uninstall, stop the bridge using **Tools → KLayout Live: Stop**, then run:

```sh
.venv/bin/klayout-live-mcp-install uninstall-bridge --klayout-home "$HOME/.klayout"
```

Remove `klayout-live` from your MCP client's configuration. The uninstaller
removes unchanged files it owns and preserves modified or unrelated files.
Restart KLayout to clear the loaded modules and menu actions.

## Troubleshooting

| Symptom | What to check |
|---|---|
| MCP server will not launch | Use the absolute `.venv/bin/python` path and confirm installation completed. Check the MCP client's server log. |
| `list_sessions` returns no sessions | Start KLayout, verify the correct profile was used for installation, and check Tools → KLayout Live: Status. Restart KLayout after first installation. Check its macro console for startup errors. |
| Editing reports viewer mode | Launch KLayout with `-e` to enable editor mode. |
| Session unavailable after restart | Run `list_sessions` and `connect_session` again; old session IDs expire. |
| Stale document binding | List documents and bind again after a reload or close. |
| Stale selection | Re-read `get_selection` and use the new snapshot token. |
| Descendant or edit-in-place selection rejected | Select direct objects in the bound cell outside edit-in-place mode. |
| Capture shows another part of the hierarchy | Capture reflects the bound view's displayed contents; navigate that view to the intended cell. |
| Timeout or uncertain result | Inspect `get_request_status` and the layout before issuing another mutation. |
| Changes disappear after closing | Edits are not autosaved; use `save_document` explicitly. |

Private discovery records live at
`~/Library/Application Support/klayout-live-mcp/sessions`. The bridge uses a
random IPv4 loopback port and per-session credentials. No remote networking is
exposed. For a custom discovery directory, set `KLAYOUT_LIVE_MCP_SESSION_DIR` to
the same absolute path in both the KLayout process and MCP server environments.

## Development and validation

Install development dependencies and run the checks:

```sh
uv sync --locked
uv run pytest -q
uv run ruff check .
uv build
uv run python scripts/prove_installed_autorun.py
uv run python scripts/prove_end_to_end.py
```

Run individual GUI assertion scripts through the shared harness:

```sh
uv run python scripts/gui_check.py scripts/prove_selection.py
```

The harness uses disposable profiles and hidden native views. It loads tip
suppression before startup and catches script errors so they exit with a
traceback instead of opening blocking dialogs. Long-lived integration proofs
use the same private configuration and clean up their child processes.
Never use working layouts as test fixtures.

See the [implementation plan](PLAN.md), [verification record](docs/implementation-status.md),
[wire protocol](docs/protocol.md), [MCP transport notes](docs/mcp.md), and
[verified KLayout APIs](docs/klayout-api.md).
