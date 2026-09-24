"""Source-preserving boolean operations on direct cell-owned polygonal shapes."""

from __future__ import annotations

from typing import Any

from .operations_geometry import transaction
from .runtime import BridgeError

OPERATIONS = frozenset(("union", "intersection", "subtraction", "xor"))


def _value(value: Any) -> Any:
    return value() if callable(value) else value


def _layer_pair(params: dict[str, Any], prefix: str) -> tuple[int, int]:
    layer, datatype = params.get(f"layer_{prefix}"), params.get(f"datatype_{prefix}", 0)
    if type(layer) is not int or type(datatype) is not int or layer < 0 or datatype < 0:
        raise BridgeError(
            "invalid_params",
            f"layer_{prefix} and datatype_{prefix} must be non-negative integers",
        )
    return layer, datatype


def _region(pya: Any, cell: Any, layer_index: int) -> Any:
    region = pya.Region()
    if layer_index < 0:
        return region
    for shape in cell.shapes(layer_index).each():
        is_text = getattr(shape, "is_text", None)
        if is_text is not None and bool(is_text() if callable(is_text) else is_text):
            continue
        allowed = any(
            bool(_value(getattr(shape, name, False)))
            for name in ("is_box", "is_polygon", "is_path")
        )
        if not allowed:
            continue
        if bool(_value(getattr(shape, "is_box", False))):
            region.insert(_value(getattr(shape, "box")))
        elif bool(_value(getattr(shape, "is_polygon", False))):
            region.insert(_value(getattr(shape, "polygon")))
        else:
            region.insert(_value(getattr(shape, "path")))
    return region


def _find_layer(layout: Any, layer: int, datatype: int) -> int:
    finder = getattr(layout, "find_layer", None)
    if callable(finder):
        value = finder(layer, datatype)
        return -1 if value is None else int(value)
    return -1


def boolean_layers(target: Any, params: dict[str, Any]) -> dict[str, Any]:
    operation = params.get("operation")
    if operation not in OPERATIONS:
        raise BridgeError(
            "invalid_params", "operation must be union, intersection, subtraction, or xor"
        )
    a = _layer_pair(params, "a")
    b = _layer_pair(params, "b")
    output = (params.get("output_layer"), params.get("output_datatype", 0))
    if type(output[0]) is not int or type(output[1]) is not int or output[0] < 0 or output[1] < 0:
        raise BridgeError(
            "invalid_params", "output layer and datatype must be non-negative integers"
        )
    if output in (a, b):
        raise BridgeError("invalid_params", "output layer must be distinct from both sources")
    if not bool(target.layout.is_editable()):
        raise BridgeError("viewer_mode", "document is not editable")
    pya = _pya()
    a_index, b_index = _find_layer(target.layout, *a), _find_layer(target.layout, *b)
    # Compute before opening a transaction so malformed geometry cannot partially mutate.
    left, right = _region(pya, target.cell, a_index), _region(pya, target.cell, b_index)
    if operation == "union":
        result = left | right
    elif operation == "intersection":
        result = left & right
    elif operation == "subtraction":
        result = left - right
    else:
        result = left ^ right
    result.merge()
    polygons = list(result.each())
    area_dbu2 = int(result.area())
    with transaction(target, f"Boolean {operation}"):
        output_index = target.layout.layer(*output)
        target.cell.shapes(output_index).clear()
        for polygon in polygons:
            target.cell.shapes(output_index).insert(polygon)
        add_missing = getattr(target.view, "add_missing_layers", None)
        if callable(add_missing):
            add_missing()
    dbu = float(target.layout.dbu)
    return {
        "operation": operation,
        "layer": output[0],
        "datatype": output[1],
        "polygon_count": len(polygons),
        "area_um2": area_dbu2 * dbu * dbu,
        "sources_preserved": True,
    }


def _pya() -> Any:
    try:
        import pya

        return pya
    except ImportError as exc:
        raise BridgeError("viewer_unavailable", "KLayout geometry types are unavailable") from exc


def register(handler: Any) -> None:
    handler.register(
        "boolean_layers", lambda params: boolean_layers(handler.target(params), params)
    )
