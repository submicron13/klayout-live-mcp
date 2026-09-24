import pytest

from klayout_live_bridge.operations_geometry import add_box, add_path, add_polygon
from klayout_live_bridge.runtime import BridgeError

try:
    import klayout.db as db
except ImportError:  # pragma: no cover
    db = None


class _Tx:
    def __init__(self, view):
        self.view = view

    def commit(self):
        return self.view


class _View:
    def transaction(self, label):
        return _Tx(self)


class _Layout:
    def __init__(self, layout):
        self._layout = layout
        self.dbu = layout.dbu

    def is_editable(self):
        return True

    def layer(self, *args):
        return self._layout.layer(*args)


class _Target:
    def __init__(self):
        self._raw = db.Layout()
        self._raw.dbu = 0.001
        self.layout = _Layout(self._raw)
        self.cell = self._raw.create_cell("TOP")
        self.view = _View()


@pytest.mark.skipif(db is None, reason="klayout.db unavailable")
def test_primitives_round_to_grid_and_reject_collapsed_geometry():
    target = _Target()
    result = add_box(target, {"x1": 0.0004, "y1": 0.0004, "x2": 1.0014, "y2": 2.0014, "layer": 1})
    assert result["x1"] == 0.0 and result["x2"] == pytest.approx(1.001)
    before = target.cell.shapes(target.layout.layer(1, 0)).size()
    with pytest.raises(BridgeError):
        add_polygon(target, {"points": [[0, 0], [0.0001, 0], [0, 0.0001]], "layer": 2})
    assert target.cell.shapes(target.layout.layer(2, 0)).size() == 0
    with pytest.raises(BridgeError):
        add_path(target, {"points": [[0, 0], [0.0001, 0]], "width": 0.0001, "layer": 3})
    assert target.cell.shapes(target.layout.layer(1, 0)).size() == before
