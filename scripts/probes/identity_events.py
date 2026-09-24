import os, sys, tempfile, pya

app=pya.Application.instance()
try: app.set_config("tip-window-hidden", "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers")
except Exception: pass
mw=app.main_window()
td=tempfile.mkdtemp(prefix="klayout-events-")
paths=[]
for j, size in enumerate((1000, 2000)):
    p=os.path.join(td, f"{j}.gds"); x=pya.Layout(); x.dbu=.001; c=x.create_cell("TOP"); c.shapes(x.layer(1,0)).insert(pya.Box(0,0,size,size)); x.write(p); paths.append(p)

cv1=mw.load_layout(paths[0]); v1=cv1.view(); cv1a=v1.cellview(0); cv1b=v1.cellview(0)
cv2=mw.load_layout(paths[1]); v2=cv2.view(); cv2a=v2.cellview(0)
print("views", mw.views(), "v ids", getattr(v1,'__gsi_id__',None), getattr(v2,'__gsi_id__',None), "equal", v1==v2, flush=True)
print("cv ids", getattr(cv1a,'__gsi_id__',None), getattr(cv2a,'__gsi_id__',None), "equal", cv1a==cv2a, flush=True)
print("lay ids", getattr(cv1a.layout(),'__gsi_id__',None), getattr(cv2a.layout(),'__gsi_id__',None), "equal", cv1a.layout()==cv2a.layout(), flush=True)
print("cv same wrappers", getattr(cv1a,'__gsi_id__',None), getattr(cv1b,'__gsi_id__',None), cv1a is cv1b, cv1a==cv1b, flush=True)

events=[]
def mark(*args): events.append((len(args), tuple(type(x).__name__ for x in args)))
for obj,name in ((v1,"on_cellviews_changed"),(v1,"on_cellview_changed"),(v1,"on_active_cellview_changed"),(v1,"on_viewport_changed")):
    try:
        getattr(obj,name).connect(mark)
        print("connected", name, flush=True)
    except Exception as e: print("connect ERROR",name,type(e).__name__,str(e),flush=True)
try:
    print("reload", v1.reload_layout(0), "events", events, flush=True)
except Exception as e: print("reload ERROR",type(e).__name__,str(e),flush=True)

v3=mw.create_layout(1); l3=v3.layout(); c3=l3.create_cell("T"); li=l3.layer(1,0); v3.set_cell(c3.cell_index())
print("new editable", l3.is_editable(), flush=True)
tx=v3.view().transaction("cancel probe")
try:
    c3.shapes(li).insert(pya.Box(0,0,10,10)); print("before cancel",c3.shapes(li).size(),flush=True)
except Exception as e: print("insert ERROR",type(e).__name__,str(e),flush=True)
try: print("cancel ret",tx.cancel(),"after",c3.shapes(li).size(),flush=True)
except Exception as e: print("cancel ERROR",type(e).__name__,str(e),flush=True)
try: print("second commit",tx.commit(),flush=True)
except Exception as e: print("second commit ERROR",type(e).__name__,str(e),flush=True)

app.quit(); sys.exit(0)
