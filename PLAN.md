# KLayout Live MCP — macOS v1

## Accepted design

Fresh repository with an external Python MCP stdio server and an autorun Python bridge inside KLayout. Target installed KLayout 0.30.5 on macOS; Python 3.11+, uv, pytest, Ruff. No GitHub/package publication in scope.

The bridge uses standard library plus bundled KLayout APIs, a Qt timer and nonblocking loopback sockets. All application access occurs on the GUI thread. Versioned newline-delimited JSON carries authenticated requests with IDs. Ephemeral ports, random per-session tokens, user-private discovery records, explicit stop/restart/status menu actions, stale-record filtering, and protocol checks are required. MCP dependencies remain outside KLayout.

Opaque session/document identities follow object lifetime, never tab index or filename. Bind to a view/cellview/cell; tab switches and hierarchy navigation cannot redirect edits. Close/reload invalidates binding. Read on demand, serialize commands, support multiple clients without background change notifications.

Geometry uses micrometers converted consistently to the database grid. Typed edits prevalidate and create one named Undo transaction, always closed even on exceptions. Report partial mutation rather than claiming automatic rollback. Selection edits require a snapshot token and only operate on direct objects in the bound cell; reject descendant/edit-in-place contexts. Long scripts may block UI: timeouts never imply cancellation or automatic retry. Retain request outcomes for reconnect/status queries.

## Tool surface

- Discovery: list_sessions, connect_session, list_documents, bind_document, get_context.
- Inspection: list_cells, list_layers, get_selection, query_shapes; bounded/paginated output.
- Viewport: capture_viewport as MCP PNG; set_viewport bounding box or fit-to-cell.
- Files: new_document/open_document in new tabs; explicit save_document for GDS/OASIS; no autosave. Explicit overwrite argument for an existing different destination.
- Drawing: add_box, add_polygon, add_path, add_text with layer/datatype.
- Cells: create_cell, place_cell; single instances, translation, orthogonal rotation and mirroring.
- Selection: transform_selection (explicit origin), delete_selection with snapshot verification.
- Display: set_layer_style visibility, fill/frame colors and built-in stipple/line indexes; presentation changes are not promised geometry Undo.
- Booleans: boolean_layers union/intersection/subtraction/XOR of direct cell-owned polygonal shapes (boxes/paths converted; text excluded), preserve two source layers, replace a distinct output layer in one Undo transaction.
- Recovery: undo, redo (native document history including manual edits), get_request_status.
- Scripts: run_python exposes pya, view, cellview, layout, cell in a fresh namespace; captures stdout/stderr and JSON-compatible result. Named transaction with closure on failure; scripts have full application access and can perform non-undoable actions.

Structured errors distinguish missing bridge, auth, protocol mismatch, stale target/selection, viewer mode, invalid geometry, busy state and uncertain execution outcome.

Excluded: document closing/app shutdown tools, remote networking, dedicated DRC/PCell tooling, arrays, preview/apply lifecycle, Linux/Windows validation.

## Implementation milestones

1. Scaffold/contracts: packages, lockfile, protocol definitions, tests, architecture notes. Fixtures round-trip; server imports without KLayout.
2. Embedded proof: manually loadable macro, Qt timer, authenticated loopback ping/version. Real 0.30.5 responsive; repeated start/stop without duplicate timers.
3. Discovery/lifecycle: autorun installer/uninstaller, private records, menu/status, enumeration. Distinct sessions, restart/stale behavior.
4. MCP transport: stdio entry point, bridge client, errors, request/outcome IDs. Initialization works; no mutation retries.
5. Targeting/reads: document/cell binding, context/layers/cells/shapes/selection. Switch safe; close/reload invalidates.
6. Viewport: PNG and navigation. Images include unsaved geometry.
7. Geometry/history: primitives, selection edit/delete, transactions, undo/redo. One-step Undo.
8. Cells/files: creation/placement and new/open/save. Round-trip GDS/OASIS; unrelated tabs preserved.
9. Layer display: visibility/style controls reflected in captures without geometry changes.
10. Booleans: expected fixture areas, preserved sources, undoable output replacement.
11. Python: context/output/result/errors/transaction closure.
12. Release validation: installation, troubleshooting, generic MCP config, real GUI end-to-end tests.

## Acceptance

Unit tests cover protocol, discovery, transport and conversions; real KLayout database fixtures test geometry. Real GUI validation is mandatory for scheduling, rendering, selection and Undo (mocks alone insufficient).

Start/discover autorun bridge; bind unsaved document; inspect manual geometry; add/capture/select/transform; switch tabs without redirecting edits; native and MCP undo/redo; display changes and booleans preserve sources; save/reopen; restart rejects stale bindings. Also malformed/oversized requests, invalid tokens, two clients, changed selection, closed docs, viewer mode, script partial failure and disconnect during mutation.
