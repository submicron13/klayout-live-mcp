"""Install, start, stop, and restart one bridge per KLayout process."""

from __future__ import annotations

import atexit
from collections.abc import Callable
from typing import Any

from .discovery import remove_record, write_record
from .runtime import BridgeServer

_server: BridgeServer | None = None
_record_path = None
_actions: list[Any] = []
_config: dict[str, Any] | None = None


def _show_message(pya: Any, message: str) -> None:
    """Surface action results in KLayout's status area without a dialog."""
    try:
        window = pya.Application.instance().main_window()
        if window is not None and hasattr(window, "message"):
            window.message(message, 3000)
    except Exception:
        # Menu actions must remain usable even when a reduced test double or a
        # partially torn-down KLayout window does not expose the status API.
        pass


def _make_action(pya: Any, title: str, callback: Callable[[], Any]) -> Any:
    action = pya.Action() if hasattr(pya, "Action") else None
    if action is None:
        return None
    if hasattr(action, "title"):
        action.title = title
    if hasattr(action, "triggered") and hasattr(action.triggered, "connect"):
        action.triggered.connect(callback)
    elif hasattr(action, "on_triggered"):
        action.on_triggered(callback)
    return action


def _install_actions(pya: Any) -> None:
    global _actions
    if _actions:
        return

    def show_status() -> dict[str, Any] | None:
        value = status()
        _show_message(pya, "KLayout Live: running" if value else "KLayout Live: stopped")
        return value

    for item_name, title, callback in (
        ("klayout_live_status", "KLayout Live: Status", show_status),
        ("klayout_live_stop", "KLayout Live: Stop", stop),
        ("klayout_live_restart", "KLayout Live: Restart", restart),
    ):
        action = _make_action(pya, title, callback)
        if action is not None:
            pya.Application.instance().main_window().menu().insert_item(
                "tools_menu.end", item_name, action
            )
            _actions.append(action)


def startup(
    *,
    pya_module: Any,
    handler: Callable | None = None,
    session_dir: str | None = None,
    **server_kwargs: Any,
) -> dict[str, Any]:
    """Start the singleton bridge and publish its private session record."""
    global _server, _record_path, _config
    if _server is not None and _server.is_running:
        return _server.session_info
    if handler is None:
        from .application import ApplicationHandler

        handler = ApplicationHandler(pya_module)
    _config = {
        "pya_module": pya_module,
        "handler": handler,
        "session_dir": session_dir,
        **server_kwargs,
    }
    _server = BridgeServer(handler, pya_module=pya_module, **server_kwargs)
    info = _server.start()
    try:
        _record_path = write_record(info, session_dir)
        _install_actions(pya_module)
    except Exception:
        if _record_path is not None:
            remove_record(info["session_id"], _record_path.parent)
        _server.stop()
        _server = None
        _record_path = None
        raise
    return info


def stop() -> None:
    global _server, _record_path
    if _server is None:
        return
    session_id = _server.session_id
    handler = _server.handler
    _server.stop()
    close = getattr(handler, "close", None)
    if callable(close):
        close()
    remove_record(session_id, _record_path.parent if _record_path else None)
    _server = None
    _record_path = None
    if (
        _config is not None
        and handler is not None
        and handler.__class__.__name__ == "ApplicationHandler"
    ):
        _config["handler"] = None


def restart() -> dict[str, Any] | None:
    if _server is None and _config is None:
        return None
    config = dict(_config or {})
    if _server is not None:
        config.update(pya_module=_server._pya)
        handler = _server.handler
        if handler is not None and handler.__class__.__name__ == "ApplicationHandler":
            from .application import ApplicationHandler

            config["handler"] = ApplicationHandler(_server._pya)
        else:
            config["handler"] = handler
    directory = _record_path.parent if _record_path else None
    # A restart always creates a fresh session credential.  In particular,
    # never carry a test or explicitly supplied startup token across it.
    config.pop("token", None)
    stop()
    if directory is not None:
        config["session_dir"] = str(directory)
    return startup(**config)


def status() -> dict[str, Any] | None:
    if _server is None or not _server.is_running:
        return None
    # Status is safe to surface through a menu callback or diagnostic log;
    # session credentials remain private to the embedded owner.
    return {key: value for key, value in _server.session_info.items() if key != "token"}


atexit.register(stop)
