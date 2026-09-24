"""Isolated native KLayout proof for boolean layers and one-step undo."""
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
layout = pya.Layout()
layout.dbu = 0.001
cell = layout.create_cell("TOP")
for layer, box in ((1, pya.Box(0, 0, 2000, 2000)), (2, pya.Box(1000, 0, 3000, 2000))):
    cell.shapes(layout.layer(layer, 0)).insert(box)
cell.shapes(layout.layer(1, 0)).insert(pya.Text("ignored", pya.Trans(0, 0)))
path = os.path.join(tempfile.mkdtemp(prefix="boolean-proof-"), "fixture.gds")
layout.write(path)
cv = app.main_window().load_layout(path)
loaded_cell = cv.layout().cell("TOP")
print("LOADED", flush=True)
handler = ApplicationHandler(pya)
docs = handler(Request("1", "proof", "list_documents", {}))
binding = handler(Request("2", "proof", "bind_document", {
    "document_id": docs["documents"][0]["document_id"]
}))
print("BOUND", flush=True)
result = handler(Request("3", "proof", "boolean_layers", {
    **binding, "operation": "union", "layer_a": 1, "datatype_a": 0,
    "layer_b": 2, "datatype_b": 0, "output_layer": 3, "output_datatype": 0,
}))
print("RESULT", result, flush=True)
assert result["polygon_count"] == 1 and abs(result["area_um2"] - 6.0) < 1e-9
assert cv.layout().layer(1, 0) != cv.layout().layer(3, 0)
assert loaded_cell.shapes(cv.layout().layer(3, 0)).size() == 1
visible_layers = handler(Request("3b", "proof", "list_layer_entries", binding))
assert any(item["layer"] == 3 and item["datatype"] == 0
           for item in visible_layers["layers"])
handler(Request("4", "proof", "undo", binding))
print("UNDO_COUNT", loaded_cell.shapes(cv.layout().layer(3, 0)).size(), flush=True)
assert loaded_cell.shapes(cv.layout().layer(3, 0)).size() == 0
handler(Request("5", "proof", "redo", binding))
assert loaded_cell.shapes(cv.layout().layer(3, 0)).size() == 1
print("BOOLEAN_PROOF_OK", flush=True)
app.quit()
os._exit(0)
