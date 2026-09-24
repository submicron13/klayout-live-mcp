"""GUI-thread viewport operations for a resolved bound KLayout view."""

from __future__ import annotations

import base64
import os
import tempfile
from typing import Any

from .runtime import BridgeError

MAX_IMAGE_DIMENSION = 2048
DEFAULT_WIDTH = 1024
DEFAULT_HEIGHT = 768


def _dimensions(params: dict[str, Any]) -> tuple[int, int]:
    width = params.get("width", DEFAULT_WIDTH)
    height = params.get("height", DEFAULT_HEIGHT)
    if (
        type(width) is not int
        or type(height) is not int
        or not (1 <= width <= MAX_IMAGE_DIMENSION and 1 <= height <= MAX_IMAGE_DIMENSION)
    ):
        raise BridgeError(
            "invalid_params", "image width and height must be integers from 1 to 2048"
        )
    return width, height


def capture_viewport(view: Any, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """Capture the currently displayed bound view, including unsaved geometry."""
    width, height = _dimensions(params or {})
    try:
        image = view.get_image(width, height)
    except Exception as exc:
        raise BridgeError("capture_failed", "unable to render the bound viewport") from exc
    temporary = None
    try:
        fd, temporary = tempfile.mkstemp(prefix="klayout-live-", suffix=".png")
        os.close(fd)
        if not image.save(temporary):
            raise BridgeError("capture_failed", "unable to encode viewport PNG")
        with open(temporary, "rb") as stream:
            encoded = base64.b64encode(stream.read()).decode("ascii")
    except BridgeError:
        raise
    except OSError as exc:
        raise BridgeError("capture_failed", "unable to read viewport PNG") from exc
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass
    return {"mime_type": "image/png", "width": width, "height": height, "png_base64": encoded}


def set_viewport(view: Any, cellview: Any, params: dict[str, Any]) -> dict[str, Any]:
    """Navigate a bound view in micrometres or fit its bound cell."""
    fit = params.get("fit", False)
    bbox = params.get("bbox_um")
    if fit and bbox is not None:
        raise BridgeError("invalid_params", "specify fit or bbox_um, not both")
    try:
        if fit:
            bbox_obj = cellview.cell.bbox()
            layout = cellview.layout
            layout = layout() if callable(layout) else layout
            dbu = float(layout.dbu)
            pya = _pya_from_view(view)
            view.zoom_box(
                pya.DBox(
                    bbox_obj.left * dbu,
                    bbox_obj.bottom * dbu,
                    bbox_obj.right * dbu,
                    bbox_obj.top * dbu,
                )
            )
        else:
            if not (
                isinstance(bbox, (list, tuple))
                and len(bbox) == 4
                and all(
                    isinstance(value, (int, float)) and not isinstance(value, bool)
                    for value in bbox
                )
            ):
                raise BridgeError("invalid_params", "bbox_um must contain four finite numbers")
            xmin, ymin, xmax, ymax = (float(value) for value in bbox)
            if not all(
                value == value and abs(value) != float("inf") for value in (xmin, ymin, xmax, ymax)
            ):
                raise BridgeError("invalid_params", "bbox_um must contain finite numbers")
            if xmax <= xmin or ymax <= ymin:
                raise BridgeError("invalid_params", "bbox_um must have positive dimensions")
            pya = _pya_from_view(view)
            view.zoom_box(pya.DBox(xmin, ymin, xmax, ymax))
    except BridgeError:
        raise
    except Exception as exc:
        raise BridgeError("viewport_failed", "unable to navigate the bound viewport") from exc
    return {"fit": bool(fit), "bbox_um": list(bbox) if bbox is not None else None}


def register(handler: Any) -> None:
    """Register viewport callbacks on an ApplicationHandler-like dispatcher."""
    handler.register(
        "capture_viewport", lambda params: capture_viewport(handler.target(params).view, params)
    )
    handler.register("set_viewport", lambda params: _set_bound_viewport(handler, params))


def _set_bound_viewport(handler: Any, params: dict[str, Any]) -> dict[str, Any]:
    target = handler.target(params)
    return set_viewport(target.view, target, params)


def _pya_from_view(view: Any) -> Any:
    module = getattr(view, "_pya_module", None)
    if module is not None:
        return module
    # KLayout injects pya in the embedded interpreter; this import is intentionally
    # delayed so the external MCP package remains KLayout independent.
    try:
        import pya
    except ImportError as exc:
        raise BridgeError("viewer_unavailable", "KLayout geometry types are unavailable") from exc
    return pya


__all__ = [
    "capture_viewport",
    "set_viewport",
    "register",
    "DEFAULT_WIDTH",
    "DEFAULT_HEIGHT",
    "MAX_IMAGE_DIMENSION",
]
