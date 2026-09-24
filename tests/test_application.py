from types import SimpleNamespace

from klayout_live_bridge.application import ApplicationHandler


class Native:
    def __init__(self, index=0):
        self.index = index

    def is_valid(self):
        return True


class Layout:
    dbu = 0.001

    def __init__(self):
        self.cells_data = [SimpleNamespace(name="TOP", index=0)]

    def cells(self):
        return len(self.cells_data)

    def each_cell(self):
        return iter(self.cells_data)

    def cell(self, value):
        if isinstance(value, str):
            return next((c for c in self.cells_data if c.name == value), None)
        return self.cells_data[value] if 0 <= value < len(self.cells_data) else None

    def is_editable(self):
        return True

    def layer_indices(self):
        return []


class CellView(Native):
    def __init__(self, layout):
        super().__init__(0)
        self._layout = layout

    def layout(self):
        return self._layout


class View:
    def __init__(self, cv):
        self.cv = cv
        self.on_cellviews_changed = None
        self.on_cellview_changed = None
        self.selection = []

    def cellviews(self):
        return 1

    def cellview(self, _):
        return self.cv

    def object_selection(self):
        return self.selection


class Box:
    shape_type = 1

    def __init__(self, points):
        self.points = points

    def is_valid(self):
        return True

    def bbox(self):
        return SimpleNamespace(left=0, bottom=0, right=10, top=10)

    def to_s(self):
        return self.points

    def shape_id(self):
        return 1


class Selected:
    cv_index = 0
    top = 0
    source = 0
    path = ()

    def __init__(self, shape):
        self.shape = shape


class Window:
    def __init__(self, view):
        self.view_ = view

    def views(self):
        return 1

    def view(self, _):
        return self.view_


class Pya:
    def __init__(self, window):
        self.window = window

    def main_window(self):
        return self.window

    class Application:
        instance_obj = None

        @classmethod
        def instance(cls):
            return cls.instance_obj


def make_handler():
    layout = Layout()
    cv = CellView(layout)
    view = View(cv)
    pya = Pya(Window(view))
    Pya.Application.instance_obj = pya
    handler = ApplicationHandler(Pya)
    handler._test_view = view
    return handler, layout


def test_bind_target_uses_native_index_and_registered_method():
    handler, _ = make_handler()
    docs = handler.list_documents({})
    binding = handler.bind_document({"document_id": docs["documents"][0]["document_id"]})
    target = handler.target(binding)
    assert target.cell.name == "TOP"
    handler.register("custom", lambda params: {"ok": params["x"]})
    request = SimpleNamespace(method="custom", params={"x": 3})
    assert handler(request) == {"ok": 3}


def test_pagination_rejects_oversized_limit():
    handler, _ = make_handler()
    try:
        handler.list_documents({"limit": 1001})
    except Exception as exc:
        assert exc.code == "invalid_params"
    else:
        raise AssertionError("expected bounded pagination error")


def test_selection_rejects_same_bbox_geometry_change_and_descendants():
    handler, _ = make_handler()
    view = handler._test_view
    docs = handler.list_documents({})
    binding = handler.bind_document({"document_id": docs["documents"][0]["document_id"]})
    view.selection = [Selected(Box("polygon-a"))]
    snapshot = handler.get_selection(binding)["snapshot_token"]
    view.selection[0].shape.points = "polygon-b"
    try:
        handler.validate_selection({**binding, "snapshot_token": snapshot})
    except Exception as exc:
        assert exc.code == "stale_selection"
    else:
        raise AssertionError("same-bbox geometry change must be stale")
    view.selection = [Selected(Box("polygon-a"))]
    view.selection[0].path = (1,)
    try:
        handler.get_selection(binding)
    except Exception as exc:
        assert exc.code == "invalid_selection"
    else:
        raise AssertionError("descendant selection must be rejected")
