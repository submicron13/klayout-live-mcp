"""Real direct-selection and history checks; run through scripts/gui_check.py."""
import pya
from klayout_live_bridge.application import ApplicationHandler
from klayout_live_bridge.runtime import BridgeError

mw = pya.Application.instance().main_window()
cv = mw.create_layout(1)
view, layout = cv.view(), cv.layout()
layout.dbu = 0.001
top, child = layout.create_cell("TOP"), layout.create_cell("CHILD")
layer = layout.layer(1, 0)
child.shapes(layer).insert(pya.Box(0, 0, 1000, 1000))
top.shapes(layer).insert(pya.Box(0, 0, 2000, 1000))
top.insert(pya.CellInstArray(child.cell_index(), pya.Trans(5000, 7000)))
cv.set_cell(top.cell_index())
handler = ApplicationHandler(pya)
document = handler.list_documents({})["documents"][0]
binding = handler.bind_document({"document_id": document["document_id"]})


def call(name, **arguments):
    return handler._registered[name]({**binding, **arguments})


def select_shape(shape):
    obj = pya.ObjectInstPath()
    obj.cv_index, obj.top, obj.layer, obj.shape = cv.index(), top.cell_index(), layer, shape
    view.object_selection = [obj]
    return handler.get_selection(binding)["snapshot_token"]


def select_instance():
    obj = pya.ObjectInstPath()
    obj.cv_index, obj.top = cv.index(), top.cell_index()
    obj.append_path(pya.InstElement(next(top.each_inst())))
    view.object_selection = [obj]
    return handler.get_selection(binding)["snapshot_token"]


token = select_shape(next(top.shapes(layer).each()))
call("transform_selection", snapshot_token=token, origin_um=[0.5, 0.5], rotation=90)
assert next(top.shapes(layer).each()).bbox() == pya.Box(0, 0, 1000, 2000)
call("undo")
assert next(top.shapes(layer).each()).bbox() == pya.Box(0, 0, 2000, 1000)
call("delete_selection", snapshot_token=select_shape(next(top.shapes(layer).each())))
assert top.shapes(layer).size() == 0
call("undo")
assert top.shapes(layer).size() == 1

call("transform_selection", snapshot_token=select_instance(), origin_um=[0, 0], dx=1)
assert next(top.each_inst()).trans.disp == pya.Vector(6000, 7000)
call("undo")
assert next(top.each_inst()).trans.disp == pya.Vector(5000, 7000)
call("delete_selection", snapshot_token=select_instance())
assert len(list(top.each_inst())) == 0
call("undo")
assert len(list(top.each_inst())) == 1
assert child.shapes(layer).size() == 1

view.clear_object_selection()
polygon = top.shapes(layer).insert(pya.Polygon([
    pya.Point(0, 0), pya.Point(1000, 0), pya.Point(1000, 1000), pya.Point(0, 1000)]))
token = select_shape(polygon)
polygon.polygon = pya.Polygon([pya.Point(0, 0), pya.Point(1000, 0), pya.Point(0, 1000)])
try:
    call("delete_selection", snapshot_token=token)
except BridgeError as exc:
    assert exc.code == "stale_selection"
else:
    raise AssertionError("changed polygon accepted")

obj = pya.ObjectInstPath()
obj.cv_index, obj.top = cv.index(), top.cell_index()
obj.append_path(pya.InstElement(next(top.each_inst())))
obj.layer, obj.shape = layer, next(child.shapes(layer).each())
view.object_selection = [obj]
try:
    handler.get_selection(binding)
except BridgeError as exc:
    assert exc.code == "invalid_selection"
else:
    raise AssertionError("descendant selection accepted")
print("SELECTION_PROOF_OK: shapes, instances, Undo, stale polygon, descendants", flush=True)
view.clear_object_selection()
cv.context_path = [pya.InstElement(next(top.each_inst()))]
child_binding = handler.bind_document({"document_id": document["document_id"], "cell_name": "CHILD"})
obj = pya.ObjectInstPath()
obj.cv_index, obj.top = cv.index(), child.cell_index()
obj.layer, obj.shape = layer, next(child.shapes(layer).each())
view.object_selection = [obj]
try:
    handler.get_selection(child_binding)
except BridgeError as exc:
    assert exc.code == "invalid_selection"
else:
    raise AssertionError("edit-in-place selection accepted")
print("EDIT_IN_PLACE_REJECTED", flush=True)
