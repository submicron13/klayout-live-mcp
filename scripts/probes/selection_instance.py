import sys, pya
app=pya.Application.instance(); app.set_config("tip-window-hidden", "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers")
mw=app.main_window(); cv=mw.create_layout(1); v=cv.view(); ly=cv.layout(); child=ly.create_cell("CH"); li=ly.layer(1,0); child.shapes(li).insert(pya.Box(0,0,100,100)); top=ly.create_cell("TOP"); top.insert(pya.CellInstArray(child.cell_index(),pya.Trans(0,False,1000,2000))); cv.set_cell(top.cell_index())
print("ObjectInstPath", [x for x in dir(pya.ObjectInstPath) if "path" in x.lower() or "cell" in x.lower() or "inst" in x.lower() or "shape" in x.lower()], flush=True)
print("select_object sig attrs", [x for x in dir(v) if "select" in x.lower()], flush=True)
try:
 o=pya.ObjectInstPath(); o.top=top.cell_index(); o.append_path(pya.Instance()); print("obj",o,[x for x in dir(o) if "path" in x.lower() or "cell" in x.lower() or "inst" in x.lower()])
except Exception as e: print("obj ERR",type(e).__name__,str(e),flush=True)
app.quit();sys.exit(0)
