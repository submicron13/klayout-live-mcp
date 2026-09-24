import os
import sys
import tempfile
import pya

app = pya.Application.instance()
try: app.set_config("tip-window-hidden", "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers")
except Exception: pass
mw = app.main_window()
print("version", app.version(), flush=True)
print("pya timers", [x for x in dir(pya) if "timer" in x.lower()], flush=True)
print("app lifecycle", [x for x in dir(app) if any(k in x.lower() for k in ("timer", "quit", "version"))], flush=True)
print("mw views", [x for x in dir(mw) if x in ("views", "view", "current_view", "create_view", "create_layout", "select_view", "close_current_view", "load_layout")], flush=True)

lv = mw.create_layout(1)
view = lv.view()
layout = lv.layout()
print("objects", type(lv), type(view), type(layout), flush=True)
for name, obj in (("cellview", lv), ("view", view), ("layout", layout)):
    print(name, [x for x in dir(obj) if any(k in x.lower() for k in ("cell", "select", "undo", "transaction", "save", "image", "png", "screenshot", "viewport", "zoom", "reload", "index", "id"))], flush=True)

cell = layout.create_cell("TOP")
layer = layout.layer(1, 0)
cell.shapes(layer).insert(pya.Box(0, 0, 1000, 2000))
lv.set_cell(cell.cell_index())
print("cell", cell.cell_index(), cell.name, "cv ids", id(lv), id(lv.view()), id(lv.layout()), flush=True)
print("layout dbu", layout.dbu, "bbox", cell.bbox().to_s(), flush=True)
print("view methods", [x for x in dir(view) if any(k in x.lower() for k in ("save", "image", "png", "selection", "select", "transaction", "undo", "viewport", "zoom", "cellview"))], flush=True)
print("view props", [(x, getattr(view, x)) for x in ("active_cellview_index", "cellview_count") if hasattr(view, x)], flush=True)

tmpdir = tempfile.mkdtemp(prefix="klayout-probe-")
path = os.path.join(tmpdir, "one.gds")
print("save", path, flush=True)
print("save result", layout.write(path), flush=True)
print("exists", os.path.exists(path), os.path.getsize(path), flush=True)

# Native view selection and image APIs
try:
    view.select_all()
    print("selected", view.has_object_selection(), view.selection_size(), list(view.each_object_selected()), flush=True)
except Exception as e:
    print("selection ERROR", type(e).__name__, str(e), flush=True)
try:
    img = view.get_image(300, 200)
    png = os.path.join(tmpdir, "shot.png")
    print("image", type(img), [x for x in dir(img) if "save" in x.lower() or "png" in x.lower()], flush=True)
    print("image save", img.save(png), os.path.exists(png), os.path.getsize(png), flush=True)
except Exception as e:
    print("image ERROR", type(e).__name__, str(e), flush=True)

# View enumeration and close/reload identity observations.
print("mw views raw", mw.views(), flush=True)
try:
    print("mw view0", mw.view(0), "current", mw.current_view() is mw.view(0), flush=True)
except Exception as e:
    print("mw enumeration ERROR", type(e).__name__, str(e), flush=True)
print("current view is", mw.current_view() is view, "view index", mw.current_view_index, flush=True)
try:
    print("cv current", view.active_cellview_index, view.cellview(view.active_cellview_index) is lv, flush=True)
except Exception as e:
    print("active cv ERROR", type(e).__name__, str(e), flush=True)
try:
    print("reload methods lv", [x for x in dir(lv) if "reload" in x.lower()], flush=True)
except Exception:
    pass

try:
    print("reload result", view.reload_layout(), flush=True)
    print("post reload", lv.is_valid(), id(lv), id(view.cellview(0)), id(view.active_cellview), flush=True)
except Exception as e:
    print("reload ERROR", type(e).__name__, str(e), flush=True)
app.quit()
sys.exit(0)
