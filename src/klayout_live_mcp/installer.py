"""Install the embedded bridge into an isolated KLayout profile."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

MANIFEST = "klayout-live-mcp.manifest.json"


def _profile(home: str | Path) -> Path:
    return Path(home).expanduser()


def install_bridge(klayout_home: str | Path) -> dict[str, Any]:
    from klayout_live_bridge import __file__ as bridge_init

    profile = _profile(klayout_home)
    profile.mkdir(parents=True, exist_ok=True)
    package_source = Path(bridge_init).parent
    package_target = profile / "python" / "klayout_live_bridge"
    macro_target = profile / "pymacros" / "klayout_live_mcp_autorun.lym"
    package_target.mkdir(parents=True, exist_ok=True)
    macro_target.parent.mkdir(parents=True, exist_ok=True)
    previous: dict[str, str] = {}
    manifest_path = profile / MANIFEST
    try:
        prior = json.loads(manifest_path.read_text(encoding="utf-8"))
        if isinstance(prior, dict) and isinstance(prior.get("files"), dict):
            previous = {
                key: value
                for key, value in prior["files"].items()
                if isinstance(key, str) and isinstance(value, str)
            }
    except (OSError, UnicodeError, json.JSONDecodeError):
        pass
    owned: dict[str, str] = {}

    def install_one(source: Path, target: Path) -> None:
        key = str(target.relative_to(profile))
        if target.is_symlink():
            # Never follow a profile symlink into an unrelated user path.
            if key in previous:
                owned[key] = previous[key]
            return
        current = target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest()
        old = previous.get(key)
        # Existing files are adopted only when they are absent or are still
        # exactly what our previous install wrote.  A user's edit is retained.
        if target.exists() and (old is None or current != old):
            if old is None:
                return
            owned[key] = old
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        owned[key] = hashlib.sha256(target.read_bytes()).hexdigest()

    for source in package_source.glob("*.py"):
        target = package_target / source.name
        install_one(source, target)
    macro_source = package_source / "autorun.lym"
    install_one(macro_source, macro_target)
    manifest = {"version": 1, "files": owned}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def uninstall_bridge(klayout_home: str | Path) -> list[str]:
    profile = _profile(klayout_home)
    manifest_path = profile / MANIFEST
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        files = manifest["files"]
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError, TypeError):
        return []
    removed: list[str] = []
    entries = files.items() if isinstance(files, dict) else ((relative, None) for relative in files)
    for relative, expected_hash in entries:
        if (
            not isinstance(relative, str)
            or Path(relative).is_absolute()
            or ".." in Path(relative).parts
        ):
            continue
        target = profile / relative
        if target.is_file() or target.is_symlink():
            current_hash = (
                hashlib.sha256(target.read_bytes()).hexdigest() if target.is_file() else None
            )
            if expected_hash is None or current_hash == expected_hash:
                target.unlink()
                removed.append(relative)
    manifest_path.unlink(missing_ok=True)
    for directory in (
        profile / "python" / "klayout_live_bridge",
        profile / "pymacros",
        profile / "python",
    ):
        try:
            directory.rmdir()
        except OSError:
            pass
    return removed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="klayout-live-mcp-installer")
    parser.add_argument("command", choices=("install-bridge", "uninstall-bridge"))
    parser.add_argument("--klayout-home", required=True)
    args = parser.parse_args(argv)
    if args.command == "install-bridge":
        install_bridge(args.klayout_home)
    else:
        uninstall_bridge(args.klayout_home)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
