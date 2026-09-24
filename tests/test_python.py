import math

import pytest

from klayout_live_bridge.operations_python import CappedWriter, _jsonable
from klayout_live_bridge.runtime import BridgeError


def test_output_is_bounded_with_flag():
    writer = CappedWriter()
    writer.write("x" * (64 * 1024 + 10))
    value, truncated = writer.getvalue(), writer.truncated
    assert len(value.encode()) <= 64 * 1024
    assert truncated


def test_nonfinite_result_is_rejected():
    with pytest.raises(BridgeError):
        _jsonable({"value": math.nan})
