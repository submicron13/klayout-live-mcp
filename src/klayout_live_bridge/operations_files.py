"""GUI-thread document, cell, and file operations."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from .application import BoundTarget, _Document, _index, _valid
from .operations_geometry import transaction
from .runtime import BridgeError

_SUFFIXES = {".gds", ".oas", ".oasis"}


def _text(params: dict[str, Any], key: str) -> str:
    value = params.get(key)
    if not isinstance(value, str) or not value.strip():
        raise BridgeError("invalid_params", f"{key} must be a non-empty string")
    return value.strip()


def _number(value: Any, key: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise BridgeError("invalid_params", f"{key} must be finite")
    return float(value)


def _document_for(handler: Any, cv: Any) -> _Document:
    for doc in handler._refresh():
        if handler._same(doc.cellview, cv):
            return doc
    raise BridgeError("viewer_unavailable", "new document was not attached to a view")


def _bind(handler: Any, doc: _Document, cell: Any) -> dict[str, Any]:
    if cell is None or not _valid(cell):
        raise BridgeError("invalid_params", "cell does not exist")
    binding_id = "bind-" + __import__("secrets").token_urlsafe(12)
    target = BoundTarget(
        binding_id,
        doc.document_id,
        doc.view,
        doc.cellview,
        doc.cellview.layout(),
        cell,
        doc.generation,
    )
    handler._bindings[binding_id] = target
    return {
        "binding_id": binding_id,
        "document_id": doc.document_id,
        "cell_name": cell.name,
        "cell_index": _index(cell),
    }


def _new_binding(handler: Any, cv: Any, cell: Any) -> dict[str, Any]:
    return _bind(handler, _document_for(handler, cv), cell)


def new_document(handler: Any, params: dict[str, Any]) -> dict[str, Any]:
    top_name = params.get("top_cell", "TOP")
    if not isinstance(top_name, str) or not top_name.strip():
        raise BridgeError("invalid_params", "top_cell must be a non-empty string")
    dbu = _number(params.get("dbu", 0.001), "dbu")
    if dbu <= 0:
        raise BridgeError("invalid_params", "dbu must be positive")
    mw = handler._mw()
    try:
        cv = mw.create_layout(1)
        layout = cv.layout()
        layout.dbu = dbu
        cell = layout.create_cell(top_name.strip())
        cv.set_cell(_index(cell))
    except Exception as exc:
        raise BridgeError("file_error", "unable to create document") from exc
    result = _new_binding(handler, cv, cell)
    result.update({"dbu": float(layout.dbu), "top_cell": cell.name, "path": None})
    return result


def open_document(handler: Any, params: dict[str, Any]) -> dict[str, Any]:
    raw = _text(params, "path")
    path = Path(raw).expanduser()
    if path.suffix.lower() not in _SUFFIXES:
        raise BridgeError("invalid_params", "only GDS and OASIS files are supported")
    if not path.is_file():
        raise BridgeError("file_not_found", "layout file does not exist")
    preserved = [(doc, doc.generation) for doc in handler._documents.values() if doc.valid]
    try:
        cv = handler._mw().load_layout(str(path))
        layout = cv.layout()
        cell = layout.cell(_index(cv))
        if cell is None:
            cell = next(iter(layout.each_cell()), None)
    except Exception as exc:
        raise BridgeError("file_error", "unable to open layout") from exc
    # Opening a new tab can broadcast a broad cellview signal. Existing tabs
    # remain valid and their bindings must survive that notification.
    for doc, generation in preserved:
        try:
            if any(
                handler._same(doc.view, handler._mw().view(i))
                for i in range(int(handler._mw().views()))
            ):
                doc.valid, doc.generation = True, generation
        except Exception:
            pass
    result = _new_binding(handler, cv, cell)
    result.update({"dbu": float(layout.dbu), "top_cell": cell.name, "path": str(path)})
    return result


def _filename(target: BoundTarget) -> str | None:
    for obj in (target.cellview, target.view):
        value = getattr(obj, "filename", None)
        if value is not None:
            try:
                value = value() if callable(value) else value
            except Exception:
                continue
            if isinstance(value, str) and value:
                return value
    return None


def _cellview_index(cellview: Any) -> int:
    value = getattr(cellview, "index", None)
    value = value() if callable(value) else value
    if type(value) is int and value >= 0:
        return value
    return 0


def save_document(handler: Any, params: dict[str, Any]) -> dict[str, Any]:
    target = handler.target(params)
    path_value = params.get("path")
    path = Path(path_value).expanduser() if isinstance(path_value, str) and path_value else None
    overwrite = params.get("overwrite", False)
    if not isinstance(overwrite, bool):
        raise BridgeError("invalid_params", "overwrite must be boolean")
    current = _filename(target)
    if path is not None:
        if path.suffix.lower() not in _SUFFIXES:
            raise BridgeError("invalid_params", "only GDS and OASIS files are supported")
        same = current is not None and Path(current).expanduser().resolve() == path.resolve()
        if path.exists() and not same and not overwrite:
            raise BridgeError("file_exists", "destination exists; set overwrite=true")
    elif current is None:
        raise BridgeError("invalid_params", "path is required for an unsaved document")
    destination = str(path) if path is not None else None
    try:
        saver = getattr(target.view, "save_as", None)
        if not callable(saver):
            raise RuntimeError("save_as unavailable")
        destination = destination or current
        options = __import__("pya").SaveLayoutOptions()
        options.set_format_from_filename(destination)
        handler._suppress_events += 1
        try:
            saver(_cellview_index(target.cellview), destination, options)
        finally:
            handler._suppress_events -= 1
    except Exception as exc:
        raise BridgeError("file_error", "unable to save layout") from exc
    return {
        "path": destination or _filename(target),
        "dbu": float(target.layout.dbu),
        "saved": True,
    }


def create_cell(handler: Any, params: dict[str, Any]) -> dict[str, Any]:
    target = handler.target(params)
    name = _text(params, "name")
    if target.layout.cell(name) is not None:
        raise BridgeError("invalid_params", "cell already exists")
    with transaction(target, "Create cell"):
        cell = target.layout.create_cell(name)
    return {"cell_name": cell.name, "cell_index": _index(cell)}


def _contains(layout: Any, root: Any, wanted: Any) -> bool:
    """Return whether ``wanted`` is in root's child subtree."""
    pending, seen = [root], set()
    while pending:
        cell = pending.pop()
        try:
            index = _index(cell)
        except Exception:
            index = id(cell)
        if index in seen:
            continue
        seen.add(index)
        if cell is wanted or cell == wanted:
            return True
        each = getattr(cell, "each_child_cell", None)
        if not callable(each):
            continue
        try:
            for child in each():
                if isinstance(child, int):
                    child = layout.cell(child)
                if child is not None:
                    pending.append(child)
        except Exception:
            continue
    return False


def place_cell(handler: Any, params: dict[str, Any]) -> dict[str, Any]:
    target = handler.target(params)
    name = _text(params, "cell_name")
    source = target.layout.cell(name)
    if source is None or not _valid(source):
        raise BridgeError("invalid_params", "cell does not exist")
    if _contains(target.layout, source, target.cell):
        raise BridgeError("invalid_params", "cell placement would create a hierarchy cycle")
    rotation = params.get("rotation", 0)
    if type(rotation) is not int or rotation not in (0, 90, 180, 270):
        raise BridgeError("invalid_params", "rotation must be 0, 90, 180, or 270")
    mirror = params.get("mirror", False)
    if not isinstance(mirror, bool):
        raise BridgeError("invalid_params", "mirror must be boolean")
    dbu = float(target.layout.dbu)
    x, y = _number(params.get("x", 0), "x"), _number(params.get("y", 0), "y")
    grid_x, grid_y = int(round(x / dbu)), int(round(y / dbu))
    pya = __import__("pya")
    trans = pya.Trans({0: 0, 90: 1, 180: 2, 270: 3}[rotation], mirror, grid_x, grid_y)
    try:
        with transaction(target, "Place cell"):
            target.cell.insert(pya.CellInstArray(_index(source), trans))
    except BridgeError:
        raise
    except Exception as exc:
        raise BridgeError(
            "partial_mutation",
            "cell placement failed",
            outcome="uncertain",
            details={"partial_mutation": True},
        ) from exc
    return {
        "cell_name": name,
        "x": grid_x * dbu,
        "y": grid_y * dbu,
        "rotation": rotation,
        "mirror": mirror,
    }


def register(handler: Any) -> None:
    handler.register("new_document", lambda params: new_document(handler, params))
    handler.register("open_document", lambda params: open_document(handler, params))
    handler.register("save_document", lambda params: save_document(handler, params))
    handler.register("create_cell", lambda params: create_cell(handler, params))
    handler.register("place_cell", lambda params: place_cell(handler, params))
