import pya
import sys

app = pya.Application.instance()
app.set_config("tip-window-hidden", "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers")
mw = app.main_window()
cv = mw.create_layout(1)
view = mw.current_view()
print("cv", [x for x in dir(cv) if "index" in x or "valid" in x or "layout" in x], flush=True)
print("view", [x for x in dir(view) if "cellview" in x or "select" in x or "reload" in x], flush=True)
layout = cv.layout()
cell = layout.create_cell("TOP")
print("cell", [x for x in dir(cell) if "index" in x or "valid" in x or x == "name"], flush=True)
app.quit()
sys.exit(0)
