"""Explicit, unsandboxed GUI-thread Python execution."""

from __future__ import annotations

import contextlib
import io
import json
import traceback
from typing import Any

from .operations_geometry import _pya
from .runtime import BridgeError

MAX_CODE, MAX_OUTPUT = 1024 * 1024, 64 * 1024


class CappedWriter(io.TextIOBase):
    def __init__(self) -> None:
        self._data = bytearray()
        self.truncated = False

    def write(self, text: str) -> int:
        raw = str(text).encode("utf-8", errors="replace")
        room = max(0, MAX_OUTPUT - len(self._data))
        self._data.extend(raw[:room])
        self.truncated |= len(raw) > room
        return len(text)

    def getvalue(self) -> str:
        return bytes(self._data).decode("utf-8", errors="ignore")


def _jsonable(value: Any) -> Any:
    try:
        encoded = json.dumps(value, allow_nan=False)
        if len(encoded.encode()) > MAX_CODE:
            raise ValueError("result exceeds size limit")
        return json.loads(encoded)
    except (TypeError, ValueError, RecursionError) as exc:
        raise BridgeError("script_result_error", "script result is not JSON-compatible") from exc


def run_python(handler: Any, params: dict[str, Any]) -> dict[str, Any]:
    code = params.get("code")
    if not isinstance(code, str) or not code:
        raise BridgeError("invalid_params", "code must be a non-empty string")
    if len(code.encode()) > MAX_CODE:
        raise BridgeError("invalid_params", "code exceeds 1 MiB")
    target = handler.target(params)
    label = params.get("label", "Python edit")
    if not isinstance(label, str) or not label:
        raise BridgeError("invalid_params", "label must be non-empty")
    if not bool(target.layout.is_editable()):
        raise BridgeError("viewer_mode", "document is not editable")
    namespace = {
        "pya": _pya(target),
        "view": target.view,
        "cellview": target.cellview,
        "layout": target.layout,
        "cell": target.cell,
    }
    stdout, stderr = CappedWriter(), CappedWriter()
    transaction = target.view.transaction(label)
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exec(compile(code, "<klayout-live-python>", "exec"), namespace, namespace)
    except BaseException as exc:
        details = {
            "stdout": stdout.getvalue(),
            "stderr": stderr.getvalue(),
            "stdout_truncated": stdout.truncated,
            "stderr_truncated": stderr.truncated,
            "traceback": traceback.format_exc(),
            "partial_mutation": True,
        }
        if isinstance(exc, SystemExit):
            details["system_exit"] = repr(exc.code)
        try:
            transaction.commit()
        except Exception as close_exc:
            details["transaction_close_error"] = str(close_exc)
        raise BridgeError(
            "script_error", "Python script failed", details=details, outcome="uncertain"
        ) from exc
    try:
        transaction.commit()
    except Exception as exc:
        raise BridgeError(
            "partial_mutation",
            "Python transaction could not close",
            details={"partial_mutation": True},
            outcome="uncertain",
        ) from exc
    try:
        result = _jsonable(namespace["result"]) if "result" in namespace else None
    except BridgeError as exc:
        raise BridgeError(
            "script_result_error",
            "script result is not JSON-compatible",
            details={
                "stdout": stdout.getvalue(),
                "stderr": stderr.getvalue(),
                "stdout_truncated": stdout.truncated,
                "stderr_truncated": stderr.truncated,
                "partial_mutation": True,
            },
            outcome="uncertain",
        ) from exc
    return {
        "result": result,
        "stdout": stdout.getvalue(),
        "stderr": stderr.getvalue(),
        "stdout_truncated": stdout.truncated,
        "stderr_truncated": stderr.truncated,
    }


def register(handler: Any) -> None:
    handler.register("run_python", lambda params: run_python(handler, params))
