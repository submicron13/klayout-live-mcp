import pya
import sys

app = pya.Application.instance()
print("app", app.version(), flush=True)
mw = app.main_window()
print("mw", type(mw), flush=True)
print("mw_methods", [x for x in dir(mw) if any(k in x.lower() for k in ("layout", "view", "cell", "select", "save", "undo", "image", "png", "viewport", "zoom"))], flush=True)
try:
    lv = mw.create_layout(1)
    print("lv", type(lv), flush=True)
    print("lv_methods", [x for x in dir(lv) if any(k in x.lower() for k in ("cell", "view", "select", "save", "undo", "image", "png", "viewport", "zoom"))], flush=True)
except Exception as e:
    print("ERROR", type(e).__name__, str(e), flush=True)
app.quit()
sys.exit(0)
