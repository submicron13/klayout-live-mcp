# Implementation status

All twelve milestones in [PLAN.md](../PLAN.md) are implemented. The checks
below were run against KLayout 0.30.5 on macOS.

| Task | Status | Evidence |
|---|---|---|
| 1. Scaffold/contracts | Accepted | Locked dependencies, protocol tests, Ruff, wheel and sdist |
| 2. Embedded proof | Accepted | Real loopback ping; authentication, pipelines, EOF, reentrancy regressions |
| 3. Discovery/lifecycle | Accepted | Installed autorun, menu Status/Stop/Restart; two independent sessions and stale-process filtering |
| 4. MCP transport | Accepted | Actual MCP stdio initialize, tool calls, JSON and image results |
| 5. Targeting/reads | Accepted | Real tab switch/hierarchy navigation, reload and close invalidation; immutable selection snapshots |
| 6. Viewport | Accepted | PNG through MCP; layer visibility changes rendered pixels without changing geometry |
| 7. Geometry/history | Accepted | All four primitives and one-step Undo/Redo; direct shape and instance transform/delete/Undo |
| 8. Cells/files | Accepted | New/open/create/place; instance counts, native history, GDS/OAS reopen and preserved tabs |
| 9. Layer presentation | Accepted | Native display entries, visibility/color changes, rendered-image comparison |
| 10. Booleans | Accepted | Four operation areas through MCP; visible output, source preservation, Undo/Redo |
| 11. Python execution | Accepted | Output/result, namespace reset, exception recovery, timed-out request status and subsequent execution |
| 12. Release validation | Accepted | Unit suite, lint, package build, production-only import, installation docs and live proofs |

## Reproducible checks

```sh
uv run pytest -q
uv run ruff check .
uv build
uv run python scripts/prove_installed_autorun.py
uv run python scripts/prove_two_sessions.py
uv run python scripts/prove_end_to_end.py
uv run python scripts/prove_files.py
uv run python scripts/prove_python.py
uv run python scripts/gui_check.py scripts/prove_application.py
uv run python scripts/gui_check.py scripts/prove_geometry.py
uv run python scripts/gui_check.py scripts/prove_selection.py
uv run python scripts/gui_check.py scripts/prove_layers.py
uv run python scripts/gui_check.py scripts/prove_boolean.py
```

The unit suite has 50 passing tests. The built wheel was installed into a fresh
production-only environment: external server and installer imports succeeded
without the KLayout package, and the embedded autorun macro was present.

All GUI tests use disposable profiles with startup configuration loaded before
the GUI opens, hidden native views, bounded process lifetimes, and exception
guards. A deliberately failing GUI script was verified to return status 1 with a
traceback instead of showing a modal script error. No user document is a fixture.

The GUI checks inspect geometry, file contents, layer rendering, and native
history in addition to bridge responses.

## Practical limits

- macOS / KLayout 0.30.5 is the validated GUI configuration.
- Python calls have full application access and may block; a timeout does not
  cancel them. Every Python call opens a transaction and clears pending Redo.
- Mutations do not promise rollback on failure. Native Undo may recover geometry;
  Python can also perform actions outside native geometry history.
- GUI proofs use hidden views; routine interactive testing remains useful.
- No GitHub/PyPI publication or automatic MCP client registration is included.

See the [README](../README.md) for installation and MCP client setup.
