"""All primitives, new-layer visibility and single-step history in real KLayout."""
import pya
from klayout_live_bridge.application import ApplicationHandler

cv = pya.Application.instance().main_window().create_layout(1)
layout = cv.layout()
cell = layout.create_cell("TOP")
cv.set_cell(cell.cell_index())
handler = ApplicationHandler(pya)
doc = handler.list_documents({})["documents"][0]
binding = handler.bind_document({"document_id": doc["document_id"]})

for number, (method, params) in enumerate([
    ("add_box", dict(x1=0, y1=0, x2=2, y2=1)),
    ("add_polygon", dict(points=[[0, 0], [2, 0], [1, 1]])),
    ("add_path", dict(points=[[0, 0], [2, 1]], width=0.1)),
    ("add_text", dict(text="test", x=1, y=2)),
], 1):
    handler._registered[method]({**binding, **params, "layer": number})
    index = layout.find_layer(number, 0)
    assert cell.shapes(index).size() == 1
    assert any(entry.source_layer == number for entry in cv.view().each_layer())
    handler._registered["undo"](binding)
    index = layout.find_layer(number, 0)
    assert index is None or cell.shapes(index).size() == 0
    handler._registered["redo"](binding)
    assert cell.shapes(layout.find_layer(number, 0)).size() == 1
print("GEOMETRY_PROOF_OK: all primitives, layer display, one-step Undo/Redo", flush=True)
