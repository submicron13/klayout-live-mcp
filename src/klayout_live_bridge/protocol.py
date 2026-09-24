"""Versioned, authenticated newline-delimited JSON protocol.

Only the standard library is used here: this module is safe to copy/run in
KLayout's embedded Python.  See ``docs/protocol.md`` for the wire contract.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

PROTOCOL_VERSION = 1
MAX_FRAME_BYTES = 8 * 1024 * 1024
VALID_OUTCOMES = frozenset(("completed", "failed", "pending", "uncertain"))


class ProtocolError(ValueError):
    """A malformed, unsupported, or invalid protocol message."""


class FrameTooLarge(ProtocolError):
    """A UTF-8 NDJSON frame exceeds :data:`MAX_FRAME_BYTES`."""


@dataclass(frozen=True)
class Error:
    code: str
    message: str
    details: Any = None
    retriable: bool = False
    outcome: str = "failed"

    def __post_init__(self) -> None:
        if self.outcome not in VALID_OUTCOMES:
            raise ValueError(f"invalid error outcome: {self.outcome!r}")

    def as_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "retriable": self.retriable,
            "outcome": self.outcome,
        }
        result["details"] = self.details
        return result


@dataclass(frozen=True)
class Request:
    request_id: str | int
    token: str
    method: str
    params: dict[str, Any]
    version: int = PROTOCOL_VERSION


@dataclass(frozen=True)
class Response:
    request_id: str | int
    ok: bool
    result: Any = None
    error: Error | None = None
    version: int = PROTOCOL_VERSION

    def __post_init__(self) -> None:
        _validate_version(self.version)
        _validate_id(self.request_id)
        if self.ok and self.error is not None:
            raise ValueError("successful responses cannot contain an error")
        if not self.ok and self.error is None:
            raise ValueError("failed responses require an error")


def _frame(payload: dict[str, Any]) -> str:
    try:
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        size = len(encoded.encode("utf-8"))
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise ProtocolError(f"message is not JSON serializable: {exc}") from exc
    if size > MAX_FRAME_BYTES:
        raise FrameTooLarge(f"frame is {size} bytes; maximum is {MAX_FRAME_BYTES}")
    return encoded + "\n"


def _parse(frame: str | bytes) -> dict[str, Any]:
    raw = frame.encode("utf-8") if isinstance(frame, str) else frame
    if len(raw.rstrip(b"\r\n")) > MAX_FRAME_BYTES:
        raise FrameTooLarge(f"frame exceeds {MAX_FRAME_BYTES} bytes")
    try:
        text = raw.decode("utf-8")
        value = json.loads(
            text,
            parse_constant=lambda value: (_ for _ in ()).throw(
                ValueError(f"non-finite JSON number: {value}")
            ),
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise ProtocolError(f"invalid NDJSON JSON frame: {exc}") from exc
    if not isinstance(value, dict):
        raise ProtocolError("message must be a JSON object")
    try:
        _ensure_finite(value)
    except RecursionError as exc:
        raise ProtocolError("JSON nesting is too deep") from exc
    return value


def _ensure_finite(value: Any) -> None:
    if isinstance(value, str):
        try:
            value.encode("utf-8")
        except UnicodeError as exc:
            raise ProtocolError("JSON strings must contain valid Unicode") from exc
    if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
        raise ProtocolError("non-finite JSON number")
    if isinstance(value, dict):
        for key, item in value.items():
            _ensure_finite(key)
            _ensure_finite(item)
    elif isinstance(value, list):
        for item in value:
            _ensure_finite(item)


def _validate_version(version: Any) -> None:
    if type(version) is not int or version != PROTOCOL_VERSION:
        raise ProtocolError(f"unsupported protocol version: {version!r}")


def _validate_id(request_id: Any) -> None:
    if isinstance(request_id, bool) or not isinstance(request_id, (str, int)):
        raise ProtocolError("id must be a string or integer")


def _common(data: dict[str, Any]) -> tuple[int, str | int]:
    version = data.get("v")
    _validate_version(version)
    request_id = data.get("id")
    _validate_id(request_id)
    return version, request_id


def encode_request(request: Request) -> str:
    _validate_version(request.version)
    _validate_id(request.request_id)
    if not request.token or not isinstance(request.token, str):
        raise ProtocolError("token must be a non-empty string")
    if not request.method or not isinstance(request.method, str):
        raise ProtocolError("method must be a non-empty string")
    if not isinstance(request.params, dict):
        raise ProtocolError("params must be an object")
    return _frame(
        {
            "v": request.version,
            "id": request.request_id,
            "token": request.token,
            "method": request.method,
            "params": request.params,
        }
    )


def decode_request(frame: str | bytes) -> Request:
    data = _parse(frame)
    version, request_id = _common(data)
    token, method, params = data.get("token"), data.get("method"), data.get("params", {})
    if not isinstance(token, str) or not token:
        raise ProtocolError("token must be a non-empty string")
    if not isinstance(method, str) or not method:
        raise ProtocolError("method must be a non-empty string")
    if not isinstance(params, dict):
        raise ProtocolError("params must be an object")
    return Request(request_id, token, method, params, version)


def encode_response(response: Response) -> str:
    _validate_version(response.version)
    _validate_id(response.request_id)
    payload: dict[str, Any] = {"v": response.version, "id": response.request_id, "ok": response.ok}
    if response.ok:
        payload["result"] = response.result
    else:
        assert response.error is not None
        payload["error"] = response.error.as_dict()
    return _frame(payload)


def decode_response(frame: str | bytes) -> Response:
    data = _parse(frame)
    version, request_id = _common(data)
    ok = data.get("ok")
    if not isinstance(ok, bool):
        raise ProtocolError("ok must be a boolean")
    if ok:
        if "error" in data:
            raise ProtocolError("successful response cannot contain error")
        return Response(request_id, True, data.get("result"), version=version)
    raw_error = data.get("error")
    if not isinstance(raw_error, dict):
        raise ProtocolError("failed response requires an error object")
    required = ("code", "message", "retriable", "outcome")
    if any(key not in raw_error for key in required):
        raise ProtocolError("error requires code, message, retriable, and outcome")
    if not isinstance(raw_error["code"], str) or not isinstance(raw_error["message"], str):
        raise ProtocolError("error code and message must be strings")
    if (
        not isinstance(raw_error["retriable"], bool)
        or not isinstance(raw_error["outcome"], str)
        or raw_error["outcome"] not in VALID_OUTCOMES
    ):
        raise ProtocolError("error retriable/outcome fields have invalid types")
    error = Error(
        raw_error["code"],
        raw_error["message"],
        raw_error.get("details"),
        raw_error["retriable"],
        raw_error["outcome"],
    )
    return Response(request_id, False, error=error, version=version)
