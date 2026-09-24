# Contributor guidelines

Read `PLAN.md` before implementing changes. Read `docs/protocol.md` before changing either wire endpoint. Document API behavior changes.

KLayout access belongs on its GUI thread. The embedded bridge may import only standard-library and bundled KLayout modules. Test real application behavior separately from mocks. Preserve unrelated user layouts; use isolated application homes and disposable fixtures for GUI tests.

Run GUI assertion scripts only through `.venv/bin/python scripts/gui_check.py SCRIPT`. It uses hidden native views, a private `-c` config loaded before startup, an outer exception guard, and a process timeout. Direct KLayout launches with `-nc` or unguarded `-r` are prohibited for tests: they have repeatedly opened blocking Tips and error dialogs. Long-lived integration launchers must use `private_config` and `guarded_script` from that module and terminate their own child in `finally`. Never ask the user to dismiss test dialogs or close their working KLayout session.

Report changed behavior, exact checks and results, and remaining limitations when handing work back. A passed mock test is not evidence of GUI acceptance.
