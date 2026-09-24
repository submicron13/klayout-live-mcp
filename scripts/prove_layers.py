"""Isolated GUI proof of presentation-only layer edits."""
import os
import sys
import tempfile
import traceback

import pya

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from klayout_live_bridge.application import ApplicationHandler  # noqa: E402
from klayout_live_bridge.protocol import Request  # noqa: E402


def fail(exc_type, exc_value, tb):
    traceback.print_exception(exc_type, exc_value, tb, file=sys.stderr)
    os._exit(1)


sys.excepthook = fail
app = pya.Application.instance()
app.set_config(
    "tip-window-hidden",
    "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers",
)
root = tempfile.mkdtemp(prefix="layers-proof-")
layout = pya.Layout()
cell = layout.create_cell("TOP")
layer = layout.layer(1, 0)
cell.shapes(layer).insert(pya.Box(0, 0, 1000, 1000))
path = os.path.join(root, "fixture.gds")
layout.write(path)
cv = app.main_window().load_layout(path)
handler = ApplicationHandler(pya)
docs = handler(Request("1", "proof", "list_documents", {}))
doc = docs["documents"][0]["document_id"]
binding = handler(Request("2", "proof", "bind_document", {"document_id": doc}))
layers = handler(Request("3", "proof", "list_layer_entries", binding))
assert layers["total"] >= 1
entry = layers["layers"][0]["layer_entry_id"]
before = cv.layout().cell("TOP").shapes(cv.layout().find_layer(1, 0)).size()
changed = handler(Request("4", "proof", "set_layer_style", {
    **binding, "layer_entry_id": entry, "visible": False, "fill_color": "#102030",
}))
assert changed["geometry_undo"] is False
after = cv.layout().cell("TOP").shapes(cv.layout().find_layer(1, 0)).size()
assert before == after == 1
current = handler(Request("5", "proof", "list_layer_entries", binding))
assert current["layers"][0]["visible"] is False
handler(Request("6", "proof", "set_viewport", {**binding, "bbox_um": [-0.5, -0.5, 1.5, 1.5]}))
hidden = handler(Request("7", "proof", "capture_viewport", {**binding, "width": 320, "height": 240}))
handler(Request("8", "proof", "set_layer_style", {**binding, "layer_entry_id": entry, "visible": True}))
visible = handler(Request("9", "proof", "capture_viewport", {**binding, "width": 320, "height": 240}))
assert hidden["png_base64"] != visible["png_base64"], "visibility must alter rendered geometry"
assert cv.layout().cell("TOP").shapes(cv.layout().find_layer(1, 0)).size() == 1
print("LAYERS_PROOF_OK: rendered visibility changes; geometry preserved", flush=True)
app.quit()
os._exit(0)
