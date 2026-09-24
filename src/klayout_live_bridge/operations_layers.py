"""Presentation-only layer tree operations for a bound LayoutView."""

from __future__ import annotations

import re
from typing import Any

from .runtime import BridgeError

_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
MAX_STIPPLE = 32
MAX_LINE_STYLE = 32


def _value(value: Any) -> Any:
    return value() if callable(value) else value


def _entries(
    view: Any, document_id: str = "", list_index: int | None = None
) -> list[tuple[str, Any]]:
    if list_index is None:
        list_index = int(_value(getattr(view, "current_layer_list", 0)))
    iterator = view.begin_layers(list_index)
    result = []
    while not bool(_value(iterator.at_end)):
        node = iterator.current()
        native_id = _value(getattr(node, "id", None))
        if not isinstance(native_id, int):
            raise BridgeError("layer_style_failed", "layer entry has no stable native ID")
        key = f"layer-{document_id}-{list_index}-{native_id}"
        result.append((key, node))
        iterator.next()
    return result


def _color(pya: Any, value: str) -> Any:
    if not isinstance(value, str) or not _COLOR.fullmatch(value):
        raise BridgeError("invalid_params", "color must be #RRGGBB")
    return int(value[1:], 16)


def _find(handler: Any, target: Any, entry_id: str) -> Any:
    entries = dict(_entries(target.view, getattr(target, "document_id", "")))
    node = entries.get(entry_id)
    if node is None:
        raise BridgeError("stale_layer_entry", "layer entry is stale")
    return node


def list_layer_entries(handler: Any, params: dict[str, Any]) -> dict[str, Any]:
    target = handler.target(params)
    offset = params.get("offset", 0)
    limit = params.get("limit", 100)
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= 1000:
        raise BridgeError("invalid_params", "offset/limit must be bounded integers")
    entries = _entries(target.view, getattr(target, "document_id", ""))
    result = []
    for entry_id, node in entries:
        result.append(
            {
                "layer_entry_id": entry_id,
                "layer": _value(getattr(node, "source_layer", -1)),
                "datatype": _value(getattr(node, "source_datatype", 0)),
                "name": str(_value(getattr(node, "name", ""))),
                "visible": bool(_value(getattr(node, "visible", True))),
            }
        )
    return {
        "layers": result[offset : offset + limit],
        "total": len(result),
        "offset": offset,
        "limit": limit,
    }


def set_layer_style(handler: Any, params: dict[str, Any]) -> dict[str, Any]:
    target = handler.target(params)
    entry_id = params.get("layer_entry_id")
    if not isinstance(entry_id, str):
        raise BridgeError("invalid_params", "layer_entry_id is required")
    node = _find(handler, target, entry_id)
    pya = handler.pya
    changes = {}
    for key in ("visible", "fill_color", "frame_color", "stipple", "line_style"):
        if key in params:
            changes[key] = params[key]
    if "visible" in changes and not isinstance(changes["visible"], bool):
        raise BridgeError("invalid_params", "visible must be boolean")
    for key in ("stipple", "line_style"):
        maximum = MAX_STIPPLE if key == "stipple" else MAX_LINE_STYLE
        if key in changes and (type(changes[key]) is not int or not -1 <= changes[key] < maximum):
            raise BridgeError("invalid_params", f"{key} index is out of range")
    for key in ("fill_color", "frame_color"):
        if key in changes:
            changes[key] = _color(pya, changes[key])
    for key, value in changes.items():
        try:
            setattr(node, {"stipple": "dither_pattern"}.get(key, key), value)
        except (AttributeError, RuntimeError, TypeError) as exc:
            raise BridgeError("layer_style_failed", "unable to update layer presentation") from exc
    return {"layer_entry_id": entry_id, "changed": list(changes), "geometry_undo": False}


def register(handler: Any) -> None:
    handler.register("list_layer_entries", lambda params: list_layer_entries(handler, params))
    handler.register("set_layer_style", lambda params: set_layer_style(handler, params))
