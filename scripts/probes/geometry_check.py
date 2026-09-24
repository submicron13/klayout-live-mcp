import sys
import pya
def hook(t, v, tb):
    import traceback
    traceback.print_exception(t, v, tb)
    sys.stdout.flush(); sys.stderr.flush(); pya.Application.instance().quit()
sys.excepthook = hook
print("START", flush=True)
from klayout_live_bridge.operations_geometry import add_box, undo

app = pya.Application.instance()
app.set_config("tip-window-hidden", "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers")
mw = app.main_window(); cv = mw.create_layout(1); view = cv.view(); layout = cv.layout()
cell = layout.create_cell("TOP"); cv.set_cell(cell.cell_index());
target = type("Target", (), {"layout": layout, "cell": cell, "view": view})()
result = add_box(target, {"x1": 0.0, "y1": 0.0, "x2": 10.0, "y2": 20.0, "layer": 1, "datatype": 0})
count = cell.shapes(layout.layer(1, 0)).size()
undo(target, {})
after = cell.shapes(layout.layer(1, 0)).size()
print("GEOM", result, "count", count, "after_undo", after, flush=True)
assert count == 1 and after == 0
app.quit(); sys.exit(0)
