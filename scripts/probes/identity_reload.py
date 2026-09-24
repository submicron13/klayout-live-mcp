import os
import sys
import tempfile
import pya

app = pya.Application.instance()
try: app.set_config("tip-window-hidden", "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers")
except Exception: pass
mw = app.main_window()
tmpdir = tempfile.mkdtemp(prefix="klayout-identity-")
path = os.path.join(tmpdir, "seed.gds")
seed = pya.Layout()
seed.dbu = 0.001
c = seed.create_cell("TOP")
l = seed.layer(1, 0)
c.shapes(l).insert(pya.Box(0, 0, 1000, 1000))
seed.write(path)
print("path", path, flush=True)

try:
    loaded = mw.load_layout(path)
    print("load result", type(loaded), loaded, flush=True)
except Exception as e:
    print("load ERROR", type(e).__name__, str(e), flush=True)
    app.quit(); sys.exit(1)
view = loaded if isinstance(loaded, pya.LayoutView) else mw.current_view()
print("view", type(view), "mw current", view is mw.current_view(), "views", mw.views(), flush=True)
print("view ids", getattr(view, "__gsi_id__", None), view.index if hasattr(view, "index") else None, flush=True)
print("cv count", view.cellviews(), flush=True)
cv1 = view.cellview(0)
cv2 = view.cellview(0)
print("cv wrappers", cv1, cv2, "is", cv1 is cv2, "eq", cv1 == cv2, "gsi", getattr(cv1,"__gsi_id__",None), getattr(cv2,"__gsi_id__",None), "index", cv1.index(), cv2.index(), "valid", cv1.is_valid(), cv2.is_valid(), flush=True)
lay1 = cv1.layout(); lay2 = cv2.layout()
print("layout wrappers", lay1 is lay2, lay1 == lay2, getattr(lay1,"__gsi_id__",None), getattr(lay2,"__gsi_id__",None), flush=True)
print("cells", cv1.cell_index, cv1.cell_name, cv2.cell_index, cv2.cell_name, flush=True)
try:
    tx = view.transaction("edit loaded")
    loaded_cell = cv1.cell
    loaded_layer = cv1.layout().layer(1, 0)
    loaded_cell.shapes(loaded_layer).insert(pya.Box(0, 0, 500, 500))
    print("edit loaded", loaded_cell.shapes(loaded_layer).size(), "commit", tx.commit(), flush=True)
except Exception as e:
    print("edit loaded ERROR", type(e).__name__, str(e), flush=True)

try:
    result = view.reload_layout(0)
    print("reload result", result, flush=True)
except Exception as e:
    print("reload ERROR", type(e).__name__, str(e), flush=True)
cv3 = view.cellview(0)
print("after reload cv", cv1.is_valid(), cv2.is_valid(), cv3, cv1 is cv3, cv1 == cv3, getattr(cv3,"__gsi_id__",None), cv3.is_valid(), flush=True)
print("after reload layout", cv1.layout() is cv3.layout(), getattr(cv3.layout(),"__gsi_id__",None), flush=True)

seed2 = pya.Layout(); seed2.dbu = 0.001; c2 = seed2.create_cell("TOP"); ll = seed2.layer(1,0); c2.shapes(ll).insert(pya.Box(0,0,2000,2000)); seed2.write(path)
try:
    result2 = view.reload_layout(0)
    print("reload2 result", result2, flush=True)
except Exception as e:
    print("reload2 ERROR", type(e).__name__, str(e), flush=True)
cv4 = view.cellview(0)
print("after reload2", "oldvalid", cv3.is_valid(), "newvalid", cv4.is_valid(), "oldbbox", cv3.cell.bbox().to_s() if cv3.is_valid() else "INVALID", "newbbox", cv4.cell.bbox().to_s(), "gsi", getattr(cv3,"__gsi_id__",None), getattr(cv4,"__gsi_id__",None), flush=True)

app.quit(); sys.exit(0)
