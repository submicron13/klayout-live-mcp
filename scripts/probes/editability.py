import sys, pya
app=pya.Application.instance(); mw=app.main_window()
for args in ((1,), (0,), (1, ""), ()): 
    try:
        cv=mw.create_layout(*args); ly=cv.layout(); print("args",args,"cv",[x for x in dir(cv) if any(k in x.lower() for k in ("edit","mode","valid"))],"ly",[x for x in dir(ly) if any(k in x.lower() for k in ("edit","change","transaction","undo"))],flush=True)
        for n in ("is_editable","is_readonly","is_const_object","start_changes","start_changes"): 
            if hasattr(ly,n):
                try: print(n, getattr(ly,n)() if callable(getattr(ly,n)) else getattr(ly,n),flush=True)
                except Exception as e: print(n,"ERR",type(e).__name__,str(e),flush=True)
        app.main_window().close_current_view()
    except Exception as e: print("args ERROR",args,type(e).__name__,str(e),flush=True)
app.quit();sys.exit(0)
