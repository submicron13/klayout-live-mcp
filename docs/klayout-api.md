# KLayout 0.30.5 API probe findings

These results are from the installed `/Applications/KLayout/klayout.app/Contents/MacOS/klayout` (0.30.5, macOS), using disposable `KLAYOUT_HOME` directories and temporary GDS/PNG files. Run GUI assertion scripts through `.venv/bin/python scripts/gui_check.py SCRIPT`.
The harness loads a private configuration before startup, uses `-e -z` for hidden
editable native views, and wraps scripts in an outer exception guard that prints
a traceback and exits. Errors cannot escape into KLayout's modal script dialog.

## Startup and GUI access

`pya.Application.instance()` returns the application and `app.version()` reports
KLayout 0.30.5. Batch mode `-b` has no main window, so it cannot validate GUI APIs.
The private configuration sets `tip-window-hidden` before startup using all five
known tip keys. Setting this from a later macro is insufficient: the tip can
already be open. Long-lived proofs share `private_config` and `guarded_script`
from the harness and terminate their own child processes in `finally`.

## Document and view identity

`mw.load_layout(path)` opens a new tab and returns a `pya.CellView`. The current view is `mw.current_view()` (a `pya.LayoutView`); `mw.views()` returns an integer count and `mw.view(i)` enumerates views. A view's `view.cellviews()` also returns an integer count; `view.cellview(i)` returns a cellview wrapper.

Wrapper identity is not Python identity. Two calls to `view.cellview(0)` returned distinct Python objects (`is False`) but equality was true (`== True`). However, `__gsi_id__` is a binding/class type ID, not an object identity: two independent views had the same view ID (1416), their cellviews the same ID (1395), and their layouts the same ID (93), while equality was false. Do not use `__gsi_id__` as a document key. Use native wrapper equality together with the owning view and a bridge-assigned binding record; revalidate `cv.is_valid()`, view equality, and an explicit reload/content generation. `CellView.index()` returned 0 but is only an index within its view.

`view.reload_layout(0)` returns the same `LayoutView` native object. In the probe, the cellview wrapper obtained after reload remained equal to the old wrapper. Replacing the on-disk GDS and reloading updated the existing cellview in place: old and new wrappers were still valid/equal and both saw the new `(0,0;2000,2000)` bbox. Reload is thus an in-place content change, not a reliable lifetime boundary by itself. The `on_cellviews_changed`, `on_cellview_changed`, `on_active_cellview_changed`, and `on_viewport_changed` signals were connectable and callbacks fired during reload; use the relevant signal to bump an explicit reload/content generation and invalidate bindings according to bridge policy.

## Editing and transactions

With `-e`, a file-loaded layout can be edited in a named view transaction:

```python
tx = view.transaction("edit loaded")
cell.shapes(layer).insert(pya.Box(...))
tx.commit()                 # returns the LayoutView
```

`view.transaction(name)` returned the `LayoutView` itself; that object exposes `commit()` and `cancel()`. `commit()` closes/records the transaction. In a probe, `cancel()` returned the view but did not undo an inserted shape, and a subsequent `commit()` still succeeded; treat `cancel()` as a UI cancellation operation rather than rollback/transaction closure. Ensure mutation code always reaches `commit()` and report partial mutation on exceptions. `mw.create_layout(mode)` creates a cellview whose `layout().is_editable()` was false without `-e`; direct `Shapes.insert` on this non-editable list raised `RuntimeError: No undo/redo support on non-editable shape lists in Shapes.insert`. Use `-e` for GUI acceptance and reject viewer-mode writes.

Native undo/redo commands are exposed on `MainWindow` (`cm_undo`, with related `cm_undo_list` and command methods visible in `dir(mw)`); `LayoutView` itself does not expose `undo()`/`redo()`. A committed transaction is therefore undone through the main-window command path, not by assuming `view.undo()` exists.

## Selection and direct-object targeting

`LayoutView` exposes `select_all`, `select_object`, `unselect_object`, `clear_object_selection`, `has_object_selection`, `selection_size`, `selection_bbox`, `each_object_selected`, and `object_selection`. In a newly-created empty view `select_all()` returned no selection (`has_selection() == False`, `selection_size() == 0`). Selection objects are native `ObjectInstPath`/shape targets and should be snapshotted through the direct object identity before mutation; descendant paths and edit-in-place contexts need explicit rejection by bridge policy.

## PNG capture and viewport

`view.get_image(width, height)` returned `pya.QImage_Native`. Calling `image.save(path)` wrote a valid PNG (the probe wrote a 300x200 image). `LayoutView` also exposes `get_image_with_options`, `get_screenshot`, `get_screenshot_pixels`, `save_image`, `save_image_with_options`, and `save_screenshot`. Navigation methods include `zoom_box`, `zoom_fit`, `zoom_fit_sel`, `zoom_in`, `zoom_out`; viewport dimensions/transforms are `viewport_width`, `viewport_height`, and `viewport_trans`.

## File save

`cv.layout().write(path)` wrote a valid temporary GDS and returned the `pya.Layout` object. For a bound view, `LayoutView.save_as`/`save_image*` are available; use explicit file-format options and overwrite policy in the bridge. `mw.load_layout(path)` preserves the existing unrelated tabs and creates a new view.

## Qt timer

The bundled `pya` namespace includes `QTimer` (`QTimer_Native`) with `singleShot`, `start`, and `stop`, plus the normal `timeout` signal surface. The application also exposes `startTimer`/`killTimer`. Timers must be created and driven on the GUI thread; the bridge's Qt timer should own its callback and be stopped before teardown.

## Probe caution

Aborting a script while a `view.transaction()` remains open can make KLayout terminate with an internal `layCellTreeModel` assertion during application teardown. Always `commit()` or `cancel()` in `finally`; never call `sys.exit` while a transaction is active.

## Selection and history corrections

Construct an instance selection with `ObjectInstPath.append_path(InstElement(inst))`.
`inst()` and `source()` are computed native accessors, not writable properties.
Assigning Python attributes with those names does not construct a valid native
selection. Direct shapes have an empty path; direct instances have one element.
Use `CellView.index()` for cellview identity and `cell_index` for cell identity.

Include `add_missing_layers()` inside the editing transaction. Calling it after
commit creates an extra Undo entry. Every `run_python` call starts a transaction,
so even a read-only script clears pending native Redo history.
