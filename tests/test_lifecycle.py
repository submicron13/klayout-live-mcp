import json

from klayout_live_bridge.discovery import list_records, write_record
from klayout_live_bridge.lifecycle import restart, startup, stop
from klayout_live_mcp.installer import install_bridge, uninstall_bridge


class Signal:
    def connect(self, callback):
        self.callback = callback


class Timer:
    def __init__(self):
        self.timeout = Signal()

    def start(self, _interval):
        self.started = True

    def stop(self):
        self.started = False


class Pya:
    QTimer = Timer


def test_discovery_is_private_and_malformed_records_are_ignored(tmp_path):
    info = {"session_id": "abc", "host": "127.0.0.1", "port": 1234, "token": "secret"}
    path = write_record(info, tmp_path)
    assert path.stat().st_mode & 0o777 == 0o600
    assert list_records(tmp_path)[0]["token"] == "secret"
    assert "token" not in list_records(tmp_path, public=True)[0]
    (tmp_path / "bad.json").write_text("not json")
    (tmp_path / "evil.json").write_text(json.dumps({**info, "session_id": "evil"}))
    (tmp_path / "evil.json").chmod(0o600)
    (tmp_path / "huge.json").write_text("x" * (64 * 1024 + 1))
    (tmp_path / "huge.json").chmod(0o600)
    assert len(list_records(tmp_path)) == 1


def test_lifecycle_restart_rotates_identity_and_record(tmp_path):
    first = startup(pya_module=Pya, session_dir=str(tmp_path), token="one")
    second = startup(pya_module=Pya, session_dir=str(tmp_path), token="ignored")
    assert first == second
    restarted = restart()
    assert restarted["session_id"] != first["session_id"]
    assert restarted["token"] != first["token"]
    stop()
    assert list_records(tmp_path) == []


def test_installer_manifest_preserves_unrelated_files(tmp_path):
    unrelated = tmp_path / ".klayout" / "python" / "keep.py"
    unrelated.parent.mkdir(parents=True)
    unrelated.write_text("keep")
    install_bridge(tmp_path)
    assert (tmp_path / "pymacros" / "klayout_live_mcp_autorun.lym").exists()
    managed = tmp_path / "python" / "klayout_live_bridge" / "runtime.py"
    managed.write_text("user modification")
    install_bridge(tmp_path)
    uninstall_bridge(tmp_path)
    assert unrelated.read_text() == "keep"
    assert managed.read_text() == "user modification"
    assert not (tmp_path / "pymacros" / "klayout_live_mcp_autorun.lym").exists()
