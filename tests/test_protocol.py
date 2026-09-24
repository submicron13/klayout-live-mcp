import json

import pytest

from klayout_live_bridge.protocol import (
    MAX_FRAME_BYTES,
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


def test_escaped_unpaired_unicode_is_a_protocol_error():
    with pytest.raises(ProtocolError, match="Unicode"):
        decode_request(b'{"v":1,"id":"x","token":"t","method":"m","params":{"x":"\\ud800"}}')


def test_request_round_trip_is_ndjson_and_preserves_id() -> None:
    frame = encode_request(Request("abc", "secret", "get_context", {"depth": 2}))
    assert frame.endswith("\n") and frame.count("\n") == 1
    decoded = decode_request(frame)
    assert decoded == Request("abc", "secret", "get_context", {"depth": 2})


def test_response_round_trip_has_structured_error() -> None:
    response = Response("abc", False, error=Error("busy", "try later", {"wait_ms": 5}, True))
    assert decode_response(encode_response(response)) == response
    assert '"token"' not in encode_response(response)


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_nonfinite_numbers_are_rejected(value: str) -> None:
    with pytest.raises(ProtocolError, match="non-finite"):
        decode_response('{"v":1,"id":"x","ok":true,"result":' + value + "}\n")


def test_oversized_frames_are_rejected_before_json_parse() -> None:
    with pytest.raises(FrameTooLarge):
        decode_response(b"{" + b"x" * MAX_FRAME_BYTES + b"}\n")


def test_invalid_request_fields_and_version_are_rejected() -> None:
    for version in (True, 1.0, 2):
        with pytest.raises(ProtocolError):
            payload = {"v": version, "id": "x", "token": "t", "method": "m"}
            decode_request(json.dumps(payload) + "\n")
    with pytest.raises(ProtocolError):
        decode_request('{"v":1,"id":true,"token":"t","method":"m"}\n')
    with pytest.raises(ProtocolError):
        decode_request('{"v":1,"id":"x","token":"t","method":"m","params":[]}\n')


def test_error_details_is_present_and_nan_cannot_be_encoded() -> None:
    frame = encode_response(Response("x", False, error=Error("x", "bad")))
    assert json.loads(frame)["error"]["details"] is None
    with pytest.raises(ProtocolError):
        encode_response(Response("x", True, result=float("nan")))


def test_nested_overflow_and_unknown_outcomes_are_rejected() -> None:
    with pytest.raises(ProtocolError, match="non-finite"):
        decode_response('{"v":1,"id":"x","ok":true,"result":{"n":1e999}}\n')
    payload = {
        "v": 1,
        "id": "x",
        "ok": False,
        "error": {
            "code": "x",
            "message": "bad",
            "details": None,
            "retriable": False,
            "outcome": "unknown",
        },
    }
    with pytest.raises(ProtocolError):
        decode_response(json.dumps(payload) + "\n")
    for outcome in ([], {}):
        payload["error"]["outcome"] = outcome
        with pytest.raises(ProtocolError):
            decode_response(json.dumps(payload) + "\n")


def test_encoders_validate_id_and_version() -> None:
    with pytest.raises(ProtocolError):
        encode_request(Request(True, "t", "m", {}))
    with pytest.raises(ProtocolError):
        encode_request(Request("x", "t", "m", {}, version=1.0))
    with pytest.raises(ProtocolError):
        encode_response(Response(True, True, result={}))
