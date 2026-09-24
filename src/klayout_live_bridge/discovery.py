"""Private session discovery records for local KLayout bridge instances."""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from typing import Any

SESSION_ENV = "KLAYOUT_LIVE_MCP_SESSION_DIR"


def session_dir(path: str | os.PathLike[str] | None = None) -> Path:
    if path is not None:
        return Path(path).expanduser()
    override = os.environ.get(SESSION_ENV)
    if override:
        return Path(override).expanduser()
    return Path.home() / "Library" / "Application Support" / "klayout-live-mcp" / "sessions"


def _record_path(session_id: str, directory: Path) -> Path:
    if not session_id or Path(session_id).name != session_id or session_id.startswith("."):
        raise ValueError("invalid session ID")
    return directory / f"{session_id}.json"


def write_record(info: dict[str, Any], path: str | os.PathLike[str] | None = None) -> Path:
    session_id = info.get("session_id")
    if not isinstance(session_id, str):
        raise ValueError("session_info requires a string session_id")
    directory = session_dir(path)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(directory, 0o700)
    destination = _record_path(session_id, directory)
    payload = dict(info)
    payload["pid"] = os.getpid()
    payload.setdefault("version", 1)
    data = (json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    if len(data) > 64 * 1024:
        raise ValueError("discovery record is too large")
    temporary = directory / f".{session_id}.{secrets.token_hex(6)}.tmp"
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
        os.chmod(destination, 0o600)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    return destination


def remove_record(session_id: str, path: str | os.PathLike[str] | None = None) -> None:
    try:
        _record_path(session_id, session_dir(path)).unlink()
    except FileNotFoundError:
        pass


def _read(path: Path) -> dict[str, Any] | None:
    try:
        stat = path.lstat()
        if not path.is_file() or path.is_symlink() or stat.st_size > 64 * 1024:
            return None
        if stat.st_mode & 0o777 != 0o600 or hasattr(os, "getuid") and stat.st_uid != os.getuid():
            return None
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        return None
    if not isinstance(value, dict) or not isinstance(value.get("session_id"), str):
        return None
    if value["session_id"] != path.stem or not value["session_id"]:
        return None
    if (
        type(value.get("version")) is not int
        or value.get("version") != 1
        or value.get("host") != "127.0.0.1"
    ):
        return None
    pid = value.get("pid")
    if type(pid) is not int or pid <= 0:
        return None
    if hasattr(os, "kill"):
        try:
            os.kill(pid, 0)
        except OSError:
            return None
    if (
        type(value.get("port")) is not int
        or not 1 <= value["port"] <= 65535
        or not isinstance(value.get("token"), str)
        or not value["token"]
    ):
        return None
    return value


def list_records(
    path: str | os.PathLike[str] | None = None, *, public: bool = False
) -> list[dict[str, Any]]:
    directory = session_dir(path)
    try:
        files = sorted(directory.glob("*.json"))
    except OSError:
        return []
    records = []
    for file in files:
        record = _read(file)
        if record is None:
            continue
        if public:
            record = {
                key: record[key]
                for key in ("session_id", "version", "host", "port", "pid")
                if key in record
            }
        records.append(record)
    return records


def get_record(
    session_id: str, path: str | os.PathLike[str] | None = None, *, public: bool = False
) -> dict[str, Any] | None:
    record = _read(_record_path(session_id, session_dir(path)))
    if record is not None and public:
        record = {
            key: record[key]
            for key in ("session_id", "version", "host", "port", "pid")
            if key in record
        }
    return record


def read_records(path: str | os.PathLike[str] | None = None) -> list[dict[str, Any]]:
    """Read internal records for the external client; callers must redact output."""
    return list_records(path)
