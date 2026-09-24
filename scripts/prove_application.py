"""Isolated GUI proof for Task 5 application targeting.

Run through scripts/gui_check.py in an isolated KLayout profile.
The script exercises two tabs, binding, tab switching, selection, reload, and
close invalidation, then exits with a machine-readable success line.
"""
import os
import sys
import tempfile
import traceback

import pya


def _uncaught(exc_type, exc_value, exc_traceback):
    traceback.print_exception(exc_type, exc_value, exc_traceback, file=sys.stderr)
    os._exit(1)
sys.excepthook = _uncaught

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from klayout_live_bridge.application import ApplicationHandler  # noqa: E402
from klayout_live_bridge.protocol import Request  # noqa: E402
from klayout_live_bridge.runtime import BridgeError  # noqa: E402

app = pya.Application.instance()
app.set_config(
    "tip-window-hidden",
    "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers",
)
mw = app.main_window()
print("GUI_READY", flush=True)
temporary = tempfile.mkdtemp(prefix="application-proof-")
paths = []
for name, size in (("a", 1000), ("b", 2000)):
    layout = pya.Layout()
    cell = layout.create_cell("TOP_A" if name == "a" else "TOP_B")
    if name == "a":
        layout.create_cell("CHILD_A")
    cell.shapes(layout.layer(1, 0)).insert(pya.Box(0, 0, size, size))
    path = os.path.join(temporary, name + ".gds")
    layout.write(path)
    paths.append(path)
cv_a = mw.load_layout(paths[0])
cv_b = mw.load_layout(paths[1])
view_a = cv_a.view()
view_b = cv_b.view()
layout_a = cv_a.layout()
handler = ApplicationHandler(pya)
docs = handler(Request("1", "proof", "list_documents", {}))
print("DOCS", docs["total"], flush=True)
assert docs["total"] == 2
binding = None
for document in docs["documents"]:
    try:
        binding = handler(Request("2", "proof", "bind_document", {
            "document_id": document["document_id"], "cell_name": "TOP_A"
        }))
        break
    except Exception:
        continue
assert binding is not None
print("BOUND", flush=True)
context = handler(Request("3", "proof", "get_context", binding))
assert context["cell_name"] == "TOP_A"
mw.select_view(1)
print("SWITCHED", flush=True)
assert handler(Request("4", "proof", "get_context", binding))["cell_name"] == "TOP_A"
child = layout_a.cell("CHILD_A")
cv_a.set_cell(child.cell_index())
assert handler(Request("4b", "proof", "get_context", binding))["cell_name"] == "TOP_A"
view_a.select_all()
selection = handler(Request("5", "proof", "get_selection", binding))
assert "snapshot_token" in selection
view_a.reload_layout(0)
try:
    handler(Request("6", "proof", "get_context", binding))
except BridgeError as exc:
    assert exc.code == "stale_target"
else:
    raise AssertionError("reload must invalidate the binding")
close_method = next((name for name in ("close_view", "close_current_view", "close")
                     if hasattr(mw, name)), None)
assert close_method is not None
getattr(mw, close_method)(0) if close_method == "close_view" else getattr(mw, close_method)()
try:
    handler(Request("7", "proof", "get_context", binding))
except BridgeError as exc:
    assert exc.code == "stale_target"
else:
    raise AssertionError("closed view must invalidate binding")
print("APPLICATION_PROOF_OK", flush=True)
app.quit()
os._exit(0)
