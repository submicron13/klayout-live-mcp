import pya

app = pya.Application.instance()
try: app.set_config("tip-window-hidden", "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers")
except Exception: pass
mw = app.main_window()
print("app", type(app), app.version())
print("mw", type(mw), mw is None)
for obj_name, obj in (("app", app), ("mw", mw)):
    print(obj_name, [x for x in dir(obj) if any(k in x.lower() for k in ("layout", "view", "cell", "timer", "undo", "save", "open", "quit"))])
try:
    lv = mw.create_layout(1)
    print("create_layout", type(lv), lv)
    print("lv methods", [x for x in dir(lv) if any(k in x.lower() for k in ("cell", "view", "select", "save", "undo", "image", "png", "viewport", "zoom"))])
    print("lv count", lv.cellview_count())
except Exception as e:
    print("create_layout ERROR", type(e).__name__, str(e))
app.quit()
