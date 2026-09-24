"""GUI-thread application targeting and bounded read operations."""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from typing import Any

from .operations_boolean import register as register_boolean
from .operations_geometry import register as register_geometry
from .operations_layers import register as register_layers
from .runtime import BridgeError
from .viewport import register as register_viewport


def _value(value: Any) -> Any:
    return value() if callable(value) else value


def _index(value: Any) -> int:
    for name in ("cell_index", "index"):
        attr = getattr(value, name, None)
        if attr is not None:
            result = _value(attr)
            if isinstance(result, int):
                return result
    raise RuntimeError("native object has no integer index")


def _valid(value: Any) -> bool:
    try:
        return bool(_value(getattr(value, "is_valid")))
    except (AttributeError, RuntimeError, TypeError):
        return value is not None


def _default_cell(layout: Any) -> Any:
    top = getattr(layout, "top_cell", None)
    if top is not None:
        try:
            cell = _value(top)
            if cell is not None and _valid(cell):
                return cell
        except RuntimeError:
            pass
    for index in range(int(layout.cells())):
        cell = layout.cell(index)
        if cell is not None and _valid(cell):
            return cell
    return None


@dataclass
class BoundTarget:
    binding_id: str
    document_id: str
    view: Any
    cellview: Any
    layout: Any
    cell: Any
    generation: int
    selection_tokens: set[str] = field(default_factory=set)
    selection_snapshots: dict[str, list[Any]] = field(default_factory=dict)


@dataclass
class _Document:
    document_id: str
    view: Any
    cellview: Any
    generation: int = 0
    valid: bool = True
    hooks: list[Any] = field(default_factory=list)
    active_cell_index: int | None = None


class ApplicationHandler:
    """Dispatch read methods against opaque, explicitly-bound targets."""

    def __init__(self, pya_module: Any, *, max_page: int = 1000):
        self.pya = pya_module
        self.max_page = max(1, min(1000, int(max_page)))
        self._documents: dict[str, _Document] = {}
        self._bindings: dict[str, BoundTarget] = {}
        self._registered: dict[str, Any] = {}
        self._suppress_events = 0
        register_viewport(self)
        register_layers(self)
        register_boolean(self)
        register_geometry(self)
        from .operations_files import register as register_files

        register_files(self)
        from .operations_python import register as register_python

        register_python(self)

    def register(self, method: str, callback: Any) -> None:
        """Register an additional GUI-thread method for the bridge dispatcher."""
        if not isinstance(method, str) or not method or not callable(callback):
            raise ValueError("method must be non-empty and callback callable")
        self._registered[method] = callback

    def close(self) -> None:
        """Disconnect retained view callbacks before discarding the handler."""
        for doc in self._documents.values():
            for callback in doc.hooks:
                for name in ("on_cellviews_changed", "on_cellview_changed"):
                    signal = getattr(doc.view, name, None)
                    disconnect = getattr(signal, "disconnect", None)
                    if callable(disconnect):
                        try:
                            disconnect(callback)
                        except (RuntimeError, TypeError):
                            pass
            doc.hooks.clear()
        self._bindings.clear()
        self._documents.clear()

    def target(self, params: dict[str, Any]) -> BoundTarget:
        """Resolve and validate a binding for a later read or mutation."""
        return self._target(params)

    def __call__(self, request: Any) -> Any:
        handlers = {
            "list_documents": self.list_documents,
            "bind_document": self.bind_document,
            "get_context": self.get_context,
            "list_cells": self.list_cells,
            "list_layers": self.list_layers,
            "query_shapes": self.query_shapes,
            "get_selection": self.get_selection,
        }
        try:
            callback = self._registered.get(request.method)
            if callback is None:
                callback = handlers[request.method]
            return callback(request.params)
        except KeyError as exc:
            raise BridgeError("method_not_found", "unknown application method") from exc

    def _mw(self) -> Any:
        mw = self.pya.Application.instance().main_window()
        if mw is None:
            raise BridgeError("viewer_unavailable", "KLayout main window is unavailable")
        return mw

    @staticmethod
    def _same(left: Any, right: Any) -> bool:
        try:
            return bool(left == right)
        except Exception:
            return left is right

    def _refresh(self) -> list[_Document]:
        mw, live = self._mw(), []
        for vi in range(int(mw.views())):
            view = mw.view(vi)
            for ci in range(int(view.cellviews())):
                cv = view.cellview(ci)
                doc = next(
                    (
                        item
                        for item in self._documents.values()
                        if item.valid
                        and self._same(item.view, view)
                        and self._same(item.cellview, cv)
                    ),
                    None,
                )
                if doc is None:
                    doc = _Document("doc-" + secrets.token_urlsafe(12), view, cv)
                    doc._handler = self
                    self._documents[doc.document_id] = doc
                    try:
                        doc.active_cell_index = _index(cv)
                    except RuntimeError:
                        doc.active_cell_index = None
                    for name in ("on_cellviews_changed", "on_cellview_changed"):
                        signal = getattr(view, name, None)
                        if hasattr(signal, "connect"):

                            def callback(*args: Any, _doc: _Document = doc) -> None:
                                self._event(_doc)

                            signal.connect(callback)
                            doc.hooks.append(callback)
                doc.valid = True
                live.append(doc)
        live_ids = {doc.document_id for doc in live}
        for doc in self._documents.values():
            if doc.document_id not in live_ids:
                doc.valid = False
                doc.generation += 1
        return live

    @staticmethod
    def _changed(doc: _Document) -> None:
        doc.generation += 1

    @staticmethod
    def _event(doc: _Document) -> None:
        """Treat active-cell navigation as stable; other cellview changes reload."""
        owner = getattr(doc, "_handler", None)
        if owner is not None and owner._suppress_events:
            return
        try:
            current = _index(doc.cellview)
        except RuntimeError:
            current = doc.active_cell_index
        if doc.active_cell_index is not None and current != doc.active_cell_index:
            doc.active_cell_index = current
            return
        doc.valid = False
        doc.generation += 1

    def _doc(self, document_id: Any) -> _Document:
        self._refresh()
        doc = self._documents.get(document_id)
        if doc is None or not doc.valid or not _valid(doc.cellview):
            raise BridgeError("stale_target", "document binding is stale")
        return doc

    def _target(self, params: dict[str, Any]) -> BoundTarget:
        binding_id = params.get("binding_id")
        target = self._bindings.get(binding_id) if isinstance(binding_id, str) else None
        if target is None:
            raise BridgeError("stale_target", "binding is unknown")
        doc = self._doc(target.document_id)
        if target.generation != doc.generation or not _valid(target.cellview):
            raise BridgeError("stale_target", "binding is stale")
        try:
            cell = target.layout.cell(_index(target.cell))
            if cell is None or not _valid(cell):
                raise RuntimeError
        except Exception as exc:
            raise BridgeError("stale_target", "bound cell is stale") from exc
        target.cell = cell
        return target

    def _page(self, params: dict[str, Any]) -> tuple[int, int]:
        offset, limit = params.get("offset", 0), params.get("limit", 100)
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise BridgeError("invalid_params", "offset must be non-negative")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= self.max_page:
            raise BridgeError("invalid_params", "limit exceeds page bound")
        return offset, limit

    def list_documents(self, params: dict[str, Any]) -> dict[str, Any]:
        docs = self._refresh()
        offset, limit = self._page(params)
        selected = docs[offset : offset + limit]
        return {
            "documents": [
                {
                    "document_id": d.document_id,
                    "view_index": i,
                    "cell_name": getattr(_default_cell(d.cellview.layout()), "name", ""),
                }
                for i, d in enumerate(selected, offset)
            ],
            "offset": offset,
            "limit": limit,
            "total": len(docs),
        }

    def bind_document(self, params: dict[str, Any]) -> dict[str, Any]:
        doc = self._doc(params.get("document_id"))
        layout = doc.cellview.layout()
        name = params.get("cell_name")
        if isinstance(name, str):
            cell = layout.cell(name)
        else:
            try:
                cell = layout.cell(_index(doc.cellview))
            except RuntimeError:
                cell = _default_cell(layout)
        if cell is None or not _valid(cell):
            raise BridgeError("invalid_params", "cell does not exist")
        binding_id = "bind-" + secrets.token_urlsafe(12)
        target = BoundTarget(
            binding_id, doc.document_id, doc.view, doc.cellview, layout, cell, doc.generation
        )
        self._bindings[binding_id] = target
        return {
            "binding_id": binding_id,
            "document_id": doc.document_id,
            "cell_name": cell.name,
            "cell_index": _index(cell),
        }

    def get_context(self, params: dict[str, Any]) -> dict[str, Any]:
        target = self._target(params)
        return {
            "binding_id": target.binding_id,
            "document_id": target.document_id,
            "cell_name": target.cell.name,
            "cell_index": _index(target.cell),
            "dbu": target.layout.dbu,
            "editable": bool(target.layout.is_editable()),
        }

    def list_cells(self, params: dict[str, Any]) -> dict[str, Any]:
        target = self._target(params)
        cells = [
            {"cell_index": _index(cell), "name": cell.name} for cell in target.layout.each_cell()
        ]
        offset, limit = self._page(params)
        return {
            "cells": cells[offset : offset + limit],
            "offset": offset,
            "limit": limit,
            "total": len(cells),
        }

    def list_layers(self, params: dict[str, Any]) -> dict[str, Any]:
        target = self._target(params)
        layers = []
        for layer_index in target.layout.layer_indices():
            info = target.layout.get_info(layer_index)
            layers.append(
                {
                    "layer": info.layer,
                    "datatype": info.datatype,
                    "index": layer_index,
                    "name": info.name,
                }
            )
        offset, limit = self._page(params)
        return {
            "layers": layers[offset : offset + limit],
            "offset": offset,
            "limit": limit,
            "total": len(layers),
        }

    def query_shapes(self, params: dict[str, Any]) -> dict[str, Any]:
        target = self._target(params)
        layer = params.get("layer")
        if not isinstance(layer, int) or isinstance(layer, bool):
            raise BridgeError("invalid_params", "layer must be a layer number")
        datatype = params.get("datatype", 0)
        if not isinstance(datatype, int) or isinstance(datatype, bool):
            raise BridgeError("invalid_params", "datatype must be an integer")
        finder = getattr(target.layout, "find_layer", None)
        layer_index = finder(layer, datatype) if callable(finder) else -1
        if not isinstance(layer_index, int) or layer_index < 0:
            raise BridgeError("invalid_params", "layer does not exist")
        offset, limit = self._page(params)
        page, total = [], 0
        dbu = float(target.layout.dbu)
        for shape in target.cell.shapes(layer_index).each():
            if total >= offset and len(page) < limit:
                box = shape.bbox()
                page.append(
                    {
                        "shape_id": str(_value(getattr(shape, "shape_id", ""))),
                        "type": _value(getattr(shape, "shape_type", "unknown")),
                        "bbox": [box.left * dbu, box.bottom * dbu, box.right * dbu, box.top * dbu],
                    }
                )
            total += 1
        return {"shapes": page, "offset": offset, "limit": limit, "total": total}

    def get_selection(self, params: dict[str, Any]) -> dict[str, Any]:
        target = self._target(params)
        selection = _value(getattr(target.view, "object_selection", ()))
        selected = list(selection)
        if len(selected) > self.max_page:
            raise BridgeError("selection_too_large", "selection exceeds bridge bound")
        items, geometries = [], []
        dbu = float(target.layout.dbu)
        for obj in selected:
            self._check_direct_selection(target, obj)
            shape = self._selection_native(obj)
            box = shape.bbox() if shape is not None and _valid(shape) else None
            shape_id = _value(getattr(shape, "shape_id", None)) if shape is not None else None
            items.append(
                {
                    "shape_id": str(shape_id) if shape_id is not None else None,
                    "bbox": (
                        [box.left * dbu, box.bottom * dbu, box.right * dbu, box.top * dbu]
                        if box
                        else None
                    ),
                }
            )
            geometries.append(self._geometry(shape))
        token = secrets.token_urlsafe(24)
        target.selection_tokens.add(token)
        target.selection_snapshots[token] = [
            {"native": obj, "geometry": geometry} for obj, geometry in zip(selected, geometries)
        ]
        while len(target.selection_snapshots) > 256:
            oldest, _ = next(iter(target.selection_snapshots.items()))
            target.selection_snapshots.pop(oldest, None)
            target.selection_tokens.discard(oldest)
        return {"selection": items, "snapshot_token": token, "total": len(items)}

    @staticmethod
    def _selection_native(obj: Any) -> Any:
        name = "inst" if bool(_value(getattr(obj, "is_cell_inst", False))) else "shape"
        return _value(getattr(obj, name, None))

    @staticmethod
    def _geometry(shape: Any) -> str:
        if shape is None:
            return "none"
        instance = getattr(shape, "cell_inst", None)
        if instance is not None:
            return "instance:" + str(_value(instance))
        return str(shape.to_s())

    @staticmethod
    def _check_direct_selection(target: BoundTarget, obj: Any) -> None:
        cv_index = _value(getattr(obj, "cv_index", None))
        if cv_index != _value(getattr(target.cellview, "index", None)):
            raise BridgeError("invalid_selection", "selection belongs to another cellview")
        if _value(getattr(target.cellview, "context_path", ())):
            raise BridgeError("invalid_selection", "edit-in-place selection is not supported")
        bound_index = _index(target.cell)
        if _value(getattr(obj, "source", None)) != bound_index:
            raise BridgeError("invalid_selection", "selection belongs to another cell")
        if _value(getattr(obj, "top", None)) != bound_index:
            raise BridgeError("invalid_selection", "descendant selection is not supported")
        is_instance = bool(_value(getattr(obj, "is_cell_inst", False)))
        path = _value(getattr(obj, "path", ()))
        if len(path) != (1 if is_instance else 0):
            raise BridgeError("invalid_selection", "selection contains a descendant object")

    def validate_selection(self, params: dict[str, Any]) -> tuple[BoundTarget, list[Any]]:
        target = self._target(params)
        token = params.get("snapshot_token")
        entries = target.selection_snapshots.get(token) if isinstance(token, str) else None
        if entries is None:
            raise BridgeError("stale_selection", "selection snapshot is unknown")
        current = list(_value(getattr(target.view, "object_selection", ())))
        if len(current) != len(entries):
            raise BridgeError("stale_selection", "selection changed")
        for obj, entry in zip(current, entries):
            self._check_direct_selection(target, obj)
            shape = self._selection_native(obj)
            if not self._same(obj, entry["native"]) or self._geometry(shape) != entry["geometry"]:
                raise BridgeError("stale_selection", "selection changed")
        return target, current
