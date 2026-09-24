"""Bound-target geometry and native history operations."""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from .runtime import BridgeError


def _finite(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise BridgeError("invalid_geometry", "coordinates must be finite numbers")
    return float(value)


def _dbu(value: float, dbu: float) -> int:
    return int(round(_finite(value) / dbu))


def _layer(target: Any, params: dict[str, Any]) -> int:
    layer, datatype = params.get("layer"), params.get("datatype", 0)
    if type(layer) is not int or type(datatype) is not int or layer < 0 or datatype < 0:
        raise BridgeError("invalid_geometry", "layer and datatype must be non-negative integers")
    index = target.layout.layer(layer, datatype)
    return index


def _refresh_layers(target: Any) -> None:
    refresh = getattr(target.view, "add_missing_layers", None)
    if callable(refresh):
        try:
            refresh()
        except Exception:
            pass


@contextmanager
def transaction(target: Any, label: str) -> Iterator[None]:
    if not bool(target.layout.is_editable()):
        raise BridgeError("viewer_mode", "document is not editable")
    view = target.view
    tx = view.transaction(label)
    try:
        yield
    except BridgeError:
        try:
            tx.commit()
        except Exception:
            pass
        raise
    except Exception as exc:
        try:
            tx.commit()
        except Exception:
            pass
        raise BridgeError(
            "partial_mutation",
            "geometry mutation failed after dispatch",
            details={"partial_mutation": True},
            outcome="uncertain",
        ) from exc
    else:
        tx.commit()


def add_box(target: Any, params: dict[str, Any]) -> dict[str, Any]:
    x1, y1, x2, y2 = (_finite(params.get(key)) for key in ("x1", "y1", "x2", "y2"))
    if x2 <= x1 or y2 <= y1:
        raise BridgeError("invalid_geometry", "box must have positive dimensions")
    dbu = float(target.layout.dbu)
    box = _pya(target).Box(_dbu(x1, dbu), _dbu(y1, dbu), _dbu(x2, dbu), _dbu(y2, dbu))
    if box.left >= box.right or box.bottom >= box.top:
        raise BridgeError("invalid_geometry", "box collapses on the database grid")
    with transaction(target, "Add box"):
        layer = _layer(target, params)
        target.cell.shapes(layer).insert(box)
        _refresh_layers(target)
    return {
        "x1": box.left * dbu,
        "y1": box.bottom * dbu,
        "x2": box.right * dbu,
        "y2": box.top * dbu,
        "layer": params["layer"],
        "datatype": params.get("datatype", 0),
    }


def add_polygon(target: Any, params: dict[str, Any]) -> dict[str, Any]:
    points = params.get("points")
    if not isinstance(points, list) or len(points) < 3:
        raise BridgeError("invalid_geometry", "polygon requires at least three points")
    dbu = float(target.layout.dbu)
    coords = [
        _pya(target).Point(_dbu(_finite(p[0]), dbu), _dbu(_finite(p[1]), dbu))
        for p in points
        if isinstance(p, (list, tuple)) and len(p) == 2
    ]
    if len(coords) != len(points) or len(set((p.x, p.y) for p in coords)) < 3:
        raise BridgeError("invalid_geometry", "polygon points are invalid or collapse on the grid")
    twice_area = sum(
        coords[i].x * coords[(i + 1) % len(coords)].y
        - coords[(i + 1) % len(coords)].x * coords[i].y
        for i in range(len(coords))
    )
    if twice_area == 0:
        raise BridgeError("invalid_geometry", "polygon has zero area")
    polygon = _pya(target).Polygon(coords)
    with transaction(target, "Add polygon"):
        layer = _layer(target, params)
        target.cell.shapes(layer).insert(polygon)
        _refresh_layers(target)
    return {
        "points": [[p.x * dbu, p.y * dbu] for p in coords],
        "layer": params["layer"],
        "datatype": params.get("datatype", 0),
    }


def add_path(target: Any, params: dict[str, Any]) -> dict[str, Any]:
    points = params.get("points")
    width = _finite(params.get("width"))
    if not isinstance(points, list) or len(points) < 2 or width <= 0:
        raise BridgeError("invalid_geometry", "path requires two points and positive width")
    dbu = float(target.layout.dbu)
    coords = [
        _pya(target).Point(_dbu(_finite(p[0]), dbu), _dbu(_finite(p[1]), dbu))
        for p in points
        if isinstance(p, (list, tuple)) and len(p) == 2
    ]
    if len(coords) != len(points) or len(set((p.x, p.y) for p in coords)) < 2:
        raise BridgeError("invalid_geometry", "path points are invalid or collapse on the grid")
    rounded_width = _dbu(width, dbu)
    if rounded_width <= 0:
        raise BridgeError("invalid_geometry", "path width collapses on the database grid")
    path = _pya(target).Path(coords, rounded_width)
    with transaction(target, "Add path"):
        layer = _layer(target, params)
        target.cell.shapes(layer).insert(path)
        _refresh_layers(target)
    return {
        "points": [[p.x * dbu, p.y * dbu] for p in coords],
        "width": rounded_width * dbu,
        "layer": params["layer"],
        "datatype": params.get("datatype", 0),
    }


def add_text(target: Any, params: dict[str, Any]) -> dict[str, Any]:
    text = params.get("text")
    x = _finite(params.get("x"))
    y = _finite(params.get("y"))
    if not isinstance(text, str) or not text:
        raise BridgeError("invalid_geometry", "text must be non-empty")
    dbu = float(target.layout.dbu)
    shape = _pya(target).Text(text, _pya(target).Trans(_dbu(x, dbu), _dbu(y, dbu)))
    with transaction(target, "Add text"):
        layer = _layer(target, params)
        target.cell.shapes(layer).insert(shape)
        _refresh_layers(target)
    return {
        "text": text,
        "x": _dbu(x, dbu) * dbu,
        "y": _dbu(y, dbu) * dbu,
        "layer": params["layer"],
        "datatype": params.get("datatype", 0),
    }


def undo(target: Any, params: dict[str, Any]) -> dict[str, Any]:
    return _history(target, "cm_undo")


def redo(target: Any, params: dict[str, Any]) -> dict[str, Any]:
    return _history(target, "cm_redo")


def _history(target: Any, command: str) -> dict[str, Any]:
    mw = _pya(target).Application.instance().main_window()
    old = getattr(mw, "current_view_index", 0)
    try:
        for index in range(int(mw.views())):
            if mw.view(index) == target.view:
                mw.select_view(index)
                break
        if not hasattr(mw, command):
            raise BridgeError("history_unavailable", "native history command is unavailable")
        getattr(mw, command)()
    finally:
        try:
            mw.select_view(old)
        except Exception:
            pass
    return {"ok": True, "operation": command}


def _snapshot(target: Any, params: dict[str, Any]) -> list[Any]:
    if "_validated_selection" in params:
        return list(params["_validated_selection"])
    token = params.get("snapshot_token")
    if not isinstance(token, str) or token not in target.selection_snapshots:
        raise BridgeError("stale_selection", "selection snapshot is missing or stale")
    selected = list(_value(getattr(target.view, "object_selection", ())))
    expected = target.selection_snapshots[token]
    if expected and isinstance(expected[0], dict):
        expected = [entry["native"] for entry in expected]
    if len(selected) != len(expected) or any(
        not any(_same_object(item, old) for old in expected) for item in selected
    ):
        raise BridgeError("stale_selection", "selection changed since snapshot")
    for item in expected:
        path = _value(getattr(item, "path", None))
        if path not in (None, (), []) and len(path) > 0:
            raise BridgeError("invalid_selection", "descendant selections are not supported")
    return expected


def _same_object(left: Any, right: Any) -> bool:
    try:
        return bool(left == right)
    except Exception:
        return left is right


def _value(value: Any) -> Any:
    return value() if callable(value) else value


def _native_selection_item(obj: Any) -> Any:
    if _value(getattr(obj, "is_cell_inst", False)):
        return _value(getattr(obj, "inst", None))
    shape = _value(getattr(obj, "shape", None))
    if shape is not None:
        return shape
    return None


def delete_selection(target: Any, params: dict[str, Any]) -> dict[str, Any]:
    selected = _snapshot(target, params)
    target.view.clear_object_selection()
    with transaction(target, "Delete selection"):
        for obj in selected:
            shape = _native_selection_item(obj)
            if shape is None or not bool(_value(getattr(shape, "is_valid", True))):
                raise BridgeError("stale_selection", "selected shape is stale")
            if _value(getattr(obj, "is_cell_inst", False)):
                shape.delete()
            else:
                layer = _value(getattr(obj, "layer", None))
                # ObjectInstPath.shape can be a const wrapper; erase accepts it directly.
                target.cell.shapes(layer).erase(shape)
    return {"deleted": len(selected)}


def transform_selection(target: Any, params: dict[str, Any]) -> dict[str, Any]:
    selected = _snapshot(target, params)
    origin = params.get("origin_um")
    if not isinstance(origin, (list, tuple)) or len(origin) != 2:
        raise BridgeError("invalid_params", "origin_um is required")
    ox, oy = (_finite(value) for value in origin)
    dx, dy = _finite(params.get("dx", 0)), _finite(params.get("dy", 0))
    rotation = params.get("rotation", 0)
    mirror = params.get("mirror", False)
    if type(rotation) is not int or rotation not in (0, 90, 180, 270) or type(mirror) is not bool:
        raise BridgeError("invalid_params", "rotation must be 0, 90, 180, or 270")
    dbu = float(target.layout.dbu)
    to_origin = _pya(target).Trans(0, False, -_dbu(ox, dbu), -_dbu(oy, dbu))
    rotate = _pya(target).Trans({0: 0, 90: 1, 180: 2, 270: 3}[rotation], mirror)
    back = _pya(target).Trans(0, False, _dbu(ox + dx, dbu), _dbu(oy + dy, dbu))
    combined = back * rotate * to_origin
    target.view.clear_object_selection()
    with transaction(target, "Transform selection"):
        for obj in selected:
            shape = _native_selection_item(obj)
            if shape is None:
                raise BridgeError("stale_selection", "selected shape is stale")
            shape.transform(combined)
    return {
        "transformed": len(selected),
        "origin_um": [ox, oy],
        "dx": dx,
        "dy": dy,
        "rotation": rotation,
        "mirror": mirror,
    }


def register(handler: Any) -> None:
    for name, callback in (
        ("add_box", add_box),
        ("add_polygon", add_polygon),
        ("add_path", add_path),
        ("add_text", add_text),
        ("undo", undo),
        ("redo", redo),
        ("delete_selection", delete_selection),
        ("transform_selection", transform_selection),
    ):
        if name in ("delete_selection", "transform_selection"):
            handler.register(
                name,
                lambda params, _callback=callback: _selection_callback(handler, _callback, params),
            )
        else:
            handler.register(
                name, lambda params, _callback=callback: _callback(handler.target(params), params)
            )


def _selection_callback(handler: Any, callback: Any, params: dict[str, Any]) -> Any:
    target, selected = handler.validate_selection(params)
    internal = dict(params)
    internal["_validated_selection"] = selected
    return callback(target, internal)


def _pya(target: Any) -> Any:
    try:
        import pya

        return pya
    except ImportError as exc:
        raise BridgeError("viewer_unavailable", "KLayout geometry types are unavailable") from exc


__all__ = [
    "register",
    "add_box",
    "add_polygon",
    "add_path",
    "add_text",
    "undo",
    "redo",
    "delete_selection",
    "transform_selection",
    "transaction",
]
