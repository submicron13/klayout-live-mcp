import base64

import pytest

from klayout_live_bridge.runtime import BridgeError
from klayout_live_bridge.viewport import capture_viewport, set_viewport


class _Image:
    def save(self, path):
        with open(path, "wb") as stream:
            stream.write(b"PNG")
        return True


class _View:
    def __init__(self):
        self.calls = []

    def get_image(self, width, height):
        self.calls.append(("image", width, height))
        return _Image()

    def zoom_fit(self):
        self.calls.append(("fit",))


def test_capture_is_bounded_and_base64_png():
    view = _View()
    result = capture_viewport(view, {"width": 20, "height": 10})
    assert base64.b64decode(result["png_base64"]) == b"PNG"
    assert view.calls == [("image", 20, 10)]


def test_capture_rejects_large_images():
    with pytest.raises(BridgeError):
        capture_viewport(_View(), {"width": 2049, "height": 10})


def test_set_fit():
    view = _View()

    class CellView:
        pass

    cellview = CellView()
    cellview.cell = type(
        "Cell",
        (),
        {"bbox": lambda self: type("B", (), {"left": 0, "bottom": 0, "right": 10, "top": 10})()},
    )()
    cellview.layout = lambda: type("Layout", (), {"dbu": 1.0})()
    view.zoom_box = lambda box: view.calls.append(("fit-box", box))
    assert set_viewport(view, cellview, {"fit": True}) == {"fit": True, "bbox_um": None}
    assert view.calls and view.calls[0][0] == "fit-box"
