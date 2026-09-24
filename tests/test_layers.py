from types import SimpleNamespace

import pytest

from klayout_live_bridge.operations_layers import list_layer_entries, set_layer_style
from klayout_live_bridge.runtime import BridgeError


class Node:
    def __init__(self):
        self.layer = 1
        self.datatype = 0
        self.source_layer = 1
        self.source_datatype = 0
        self.name = "M1"
        self.visible = True
        self.fill_color = 0

    def id(self):
        return 1


class Iterator:
    def __init__(self, node):
        self.node, self.done = node, False

    def at_end(self):
        return self.done

    def current(self):
        return self.node

    def next(self):
        self.done = True


class View:
    def __init__(self, node):
        self.node = node

    def begin_layers(self, _list_index=0):
        return Iterator(self.node)


class Pya:
    class Color:
        def __init__(self, r, g, b):
            self.r, self.g, self.b = r, g, b


def handler():
    node = Node()
    target = SimpleNamespace(view=View(node))
    return SimpleNamespace(pya=Pya(), target=lambda _: target), node


def test_layer_entry_identity_and_style_preserves_other_values():
    h, node = handler()
    listed = list_layer_entries(h, {})
    entry = listed["layers"][0]["layer_entry_id"]
    result = set_layer_style(
        h, {"layer_entry_id": entry, "visible": False, "fill_color": "#102030"}
    )
    assert result["geometry_undo"] is False
    assert node.visible is False
    assert node.fill_color == 0x102030
    assert node.layer == 1


@pytest.mark.parametrize("params", [{"fill_color": "red"}, {"stipple": 32}, {"line_style": -2}])
def test_style_validation(params):
    h, node = handler()
    entry = list_layer_entries(h, {})["layers"][0]["layer_entry_id"]
    with pytest.raises(BridgeError):
        set_layer_style(h, {"layer_entry_id": entry, **params})
