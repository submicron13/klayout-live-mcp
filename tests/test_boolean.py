from types import SimpleNamespace

import pytest

from klayout_live_bridge.operations_boolean import boolean_layers
from klayout_live_bridge.runtime import BridgeError


def test_boolean_prevalidates_distinct_output_without_pya(monkeypatch):
    target = SimpleNamespace(layout=SimpleNamespace(is_editable=lambda: True))
    with pytest.raises(BridgeError, match="distinct"):
        boolean_layers(
            target, {"operation": "union", "layer_a": 1, "layer_b": 2, "output_layer": 1}
        )


def test_boolean_rejects_unknown_operation():
    target = SimpleNamespace(layout=SimpleNamespace(is_editable=lambda: True))
    with pytest.raises(BridgeError, match="operation"):
        boolean_layers(target, {"operation": "bad", "layer_a": 1, "layer_b": 2, "output_layer": 3})
