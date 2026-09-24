"""Embedded KLayout bridge primitives.

This package intentionally depends only on Python's standard library.  The
protocol module is shared by the external client and the embedded bridge.
"""

from .application import ApplicationHandler, BoundTarget
from .protocol import (
    MAX_FRAME_BYTES,
    PROTOCOL_VERSION,
    Error,
    FrameTooLarge,
    ProtocolError,
    Request,
    Response,
    decode_request,
    decode_response,
    encode_request,
    encode_response,
)
from .runtime import BridgeError, BridgeServer, create_server

__all__ = [
    "MAX_FRAME_BYTES",
    "PROTOCOL_VERSION",
    "Error",
    "FrameTooLarge",
    "ProtocolError",
    "Request",
    "Response",
    "decode_request",
    "decode_response",
    "encode_request",
    "encode_response",
    "BridgeServer",
    "create_server",
    "BridgeError",
    "ApplicationHandler",
    "BoundTarget",
]
