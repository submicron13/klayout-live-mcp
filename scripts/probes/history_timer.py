import sys
import pya

app = pya.Application.instance()
try: app.set_config("tip-window-hidden", "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers")
except Exception: pass
mw = app.main_window(); cv = mw.create_layout(1); view = cv.view(); ly = cv.layout(); cell = ly.create_cell("TOP"); li = ly.layer(1,0); cv.set_cell(cell.cell_index())
print("tx signatures", flush=True)
for args in (("named",), ("named", False), ()): 
    try:
        tx = view.transaction(*args)
        print("tx", args, type(tx), tx, [x for x in dir(tx) if any(k in x.lower() for k in ("commit", "cancel", "rollback", "close", "undo"))], flush=True)
        break
    except Exception as e:
        print("tx ERROR", args, type(e).__name__, str(e), flush=True)
try:
    # Transaction is active; mutate and inspect history methods.
    cell.shapes(li).insert(pya.Box(0,0,1000,1000))
    print("after insert count", cell.shapes(li).size(), flush=True)
    if hasattr(tx, "commit"): print("commit ret", tx.commit(), flush=True)
    print("post tx", [x for x in dir(view) if "undo" in x.lower() or "redo" in x.lower()], flush=True)
except Exception as e: print("mutate ERROR", type(e).__name__, str(e), flush=True)
try:
    if 'tx' in globals(): tx.cancel()
except Exception: pass
for name in ("undo", "redo", "undo_depth", "redo_depth", "transaction_count"):
    if hasattr(view, name):
        try: print(name, getattr(view,name)() if callable(getattr(view,name)) else getattr(view,name), flush=True)
        except Exception as e: print(name, "ERROR", type(e).__name__, str(e), flush=True)

try:
    print("undo call", view.undo(), "count", cell.shapes(li).size(), flush=True)
    print("redo call", view.redo(), "count", cell.shapes(li).size(), flush=True)
except Exception as e: print("undo/redo ERROR", type(e).__name__, str(e), flush=True)

print("selection methods", [x for x in dir(view) if "object" in x.lower() or "selection" in x.lower()], flush=True)
try:
    view.select_all(); print("selectall", view.has_selection(), view.selection_size(), list(view.each_object_selected()), flush=True)
except Exception as e: print("select ERROR", type(e).__name__, str(e), flush=True)

try:
    print("timer attrs", pya.QTimer.singleShot, pya.QTimer.start, pya.QTimer.stop, flush=True)
except Exception as e: print("timer attrs ERROR", type(e).__name__, str(e), flush=True)
app.quit(); sys.exit(0)
