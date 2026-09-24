import sys, pya
app=pya.Application.instance()
try: app.set_config("tip-window-hidden", "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers")
except Exception: pass
mw=app.main_window(); cv=mw.create_layout(1); view=cv.view(); ly=cv.layout(); cell=ly.create_cell("TOP"); li=ly.layer(1,0); cv.set_cell(cell.cell_index())
print("initial editable",ly.is_editable(),flush=True)
try:
    tx=view.transaction("named")
    print("tx return is view",tx is view,flush=True)
    ly.start_changes()
    cell.shapes(li).insert(pya.Box(0,0,1000,1000))
    print("inserted",cell.shapes(li).size(),"editable",ly.is_editable(),flush=True)
    ly.end_changes()
    print("end changes",flush=True)
    print("commit",view.commit(),flush=True)
except Exception as e: print("edit ERROR",type(e).__name__,str(e),flush=True)
try:
    if 'tx' in globals(): tx.cancel()
except Exception: pass
print("view hist",[x for x in dir(view) if any(k in x.lower() for k in ("undo","redo","transaction","commit","cancel"))],flush=True)
for n in ("undo","redo","undo_depth","redo_depth"):
    if hasattr(view,n):
        try: print(n,getattr(view,n)() if callable(getattr(view,n)) else getattr(view,n),flush=True)
        except Exception as e: print(n,"ERR",type(e).__name__,str(e),flush=True)
try:
    print("mw undo",mw.cm_undo(),"size",cell.shapes(li).size(),flush=True)
except Exception as e: print("mw undo ERR",type(e).__name__,str(e),flush=True)
app.quit();sys.exit(0)
