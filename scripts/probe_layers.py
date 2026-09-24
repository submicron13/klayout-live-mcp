import pya, sys
app=pya.Application.instance(); app.set_config("tip-window-hidden", "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers")
mw=app.main_window(); cv=mw.create_layout(1); v=cv.view(); l=cv.layout(); c=l.create_cell("TOP"); c.shapes(l.layer(1,0)).insert(pya.Box(0,0,100,100)); cv.set_cell(c.cell_index())
print([x for x in dir(v) if "layer" in x.lower() or "prop" in x.lower()], flush=True)
print([x for x in dir(pya.LayerProperties) if "color" in x.lower() or "line" in x.lower() or "stipple" in x.lower() or "visible" in x.lower() or "name" in x.lower()], flush=True)
try:
    print("each", list(v.each_layer()), flush=True)
except Exception as e: print("each error", type(e).__name__, str(e), flush=True)
for meth in ("begin_layers", "current_layer_list"):
    try:
        result = getattr(v,meth)()
        print(meth, result, [x for x in dir(result) if "next" in x or "at" in x or "current" in x or "index" in x], flush=True)
    except Exception as e: print(meth, type(e).__name__, str(e), flush=True)
it=v.begin_layers(0)
print("iter props", it.at_end(), it.current(), dir(it.current()), flush=True)
app.quit(); sys.exit(0)
