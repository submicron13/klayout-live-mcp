# Bridge protocol v1

The external client and the KLayout embedded bridge communicate over a local,
authenticated TCP connection. Each message is one UTF-8 JSON object followed
by `LF` (NDJSON). A frame is limited to 8 MiB after UTF-8 encoding (excluding
the line ending); implementations should also bound the number of connected
clients and reject a line that never reaches `LF` within that limit.

## Messages

Every message has `v: 1` and an `id` (a string or integer; booleans are not
valid IDs). A request is:

```json
{"v":1,"id":"r-17","token":"session-secret","method":"get_context","params":{}}
```

`token` is required on every request and is compared in constant time by the
bridge. Tokens are session credentials: they are never included in responses,
MCP tool output, logs, or discovery records exposed to untrusted callers.
`method` is a non-empty string and `params` is an object (default `{}` when
decoding a request). Unknown fields may be ignored for forward compatibility.

A successful response is:

```json
{"v":1,"id":"r-17","ok":true,"result":{"answer":42}}
```

A failed response is:

```json
{"v":1,"id":"r-17","ok":false,"error":{"code":"invalid_params","message":"...","details":null,"retriable":false,"outcome":"failed"}}
```

`error.code` is stable machine-readable vocabulary; `message` is safe for the
caller; `details` is structured, optional information and must not contain
tokens or secrets. `retriable` says whether the caller may make a new request.
`outcome` is one of `completed`, `failed`, `pending`, or `uncertain`; a
mutation that may have reached KLayout must use `uncertain`, and must never be
automatically retried.

Malformed JSON, non-finite numbers (`NaN`, `Infinity`, `-Infinity`), invalid
UTF-8, a non-object, unsupported version, invalid ID, or invalid field type is
a protocol error. The bridge may close the connection when it cannot safely
associate an ID with a request. Authentication failures are structured
`auth_failed` errors and must not reveal whether a token was close to valid.

## IDs and retained outcomes

The bridge associates an ID with the complete request payload (method,
parameters, and authenticated session). An ID may be used once. Reusing it
with a different payload is rejected as `request_id_reuse`; reusing it with the
same payload returns the retained outcome and does not execute a mutation a
second time. The bridge retains a bounded recent history of up to 256 settled
outcomes for 10 minutes; pending outcomes are retained until they settle (or
the bridge restarts). It may evict older settled entries. `get_request_status`
can inspect an ID; an unknown/evicted ID returns `request_outcome_unknown` and
must never replay the request. A disconnected client does not imply
cancellation: after a mutation has been dispatched, the eventual state is
retained as completed, failed, or uncertain.

Status responses preserve the original ID and expose only the outcome and
safe result/error data. They do not expose the session token. A client timeout
therefore leads to status inspection, not an automatic mutation retry.

## Shared implementation boundary

`klayout_live_bridge.protocol` is standard-library-only and is imported by the
external package's client. It provides `Request`, `Response`, `Error`, the
`encode_*`/`decode_*` functions, `PROTOCOL_VERSION`, and `MAX_FRAME_BYTES`.
Transport, authentication/session discovery, duplicate-ID retention, and GUI
dispatch are bridge/client responsibilities built on this contract.
