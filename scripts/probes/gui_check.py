"""Real viewport proof; run through scripts/gui_check.py."""
import base64
import os
import sys
import tempfile

import pya

from klayout_live_bridge.viewport import capture_viewport, set_viewport

app = pya.Application.instance()
app.set_config("tip-window-hidden", "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers")
mw = app.main_window()
cv = mw.create_layout(1)
view = cv.view()
layout = cv.layout()
cell = layout.create_cell("TOP")
layer = layout.layer(1, 0)
cell.shapes(layer).insert(pya.Box(0, 0, 10000, 10000))
cv.set_cell(cell.cell_index())
set_viewport(view, cv, {"bbox_um": [0, 0, 10, 10]})
result = capture_viewport(view, {"width": 320, "height": 240})
png = base64.b64decode(result["png_base64"])
print("PNG", result["width"], result["height"], len(png), png[:8], flush=True)
assert png[:8] == b"\x89PNG\r\n\x1a\n"
app.quit()
sys.exit(0)
