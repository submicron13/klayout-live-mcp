"""Run a KLayout assertion script in a quiet, disposable application profile."""
from __future__ import annotations

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

TIP_KEYS = "only-top-level-shown-by-default,editor-mode,no-stipple,show-markers,hide-empty-layers"


def private_config(directory: Path) -> Path:
    """Load settings before startup, rather than changing them after a tip opens."""
    config = directory / "klayoutrc"
    config.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<config>\n'
        f' <tip-window-hidden>{TIP_KEYS}</tip-window-hidden>\n'
        ' <full-hierarchy-new-cell>true</full-hierarchy-new-cell>\n'
        ' <no-stipple>false</no-stipple>\n'
        ' <hide-empty-layers>false</hide-empty-layers>\n'
        ' <markers-visible>true</markers-visible>\n</config>\n'
    )
    return config


def guarded_script(directory: Path, script: Path, *, exit_after: bool = True) -> Path:
    """Catch errors inside the macro so KLayout cannot turn them into dialogs."""
    wrapper = directory / ("guard_" + script.stem + ".py")
    wrapper.write_text(
        'import os, runpy, sys, traceback\n'
        'try:\n'
        f'    runpy.run_path({str(script.resolve())!r}, run_name="__main__")\n'
        'except BaseException:\n'
        '    traceback.print_exc(file=sys.stderr)\n'
        '    sys.stderr.flush()\n'
        '    os._exit(1)\n'
        + ('sys.stdout.flush()\nos._exit(0)\n' if exit_after else '')
    )
    return wrapper


def run_check(script: Path, timeout: float = 40) -> subprocess.CompletedProcess[str]:
    root = Path(__file__).resolve().parents[1]
    executable = os.environ.get(
        "KLAYOUT_EXECUTABLE", "/Applications/KLayout/klayout.app/Contents/MacOS/klayout"
    )
    with tempfile.TemporaryDirectory(prefix="klayout-live-check-") as temporary:
        directory = Path(temporary)
        env = dict(os.environ)
        env.update(KLAYOUT_HOME=temporary,
                   KLAYOUT_LIVE_MCP_SESSION_DIR=str(directory / "sessions"),
                   KLAYOUT_PYTHONPATH=str(root / "src"))
        config = private_config(directory)
        wrapper = guarded_script(directory, script)
        args = [executable, "-e", "-z", "-rx", "-c", str(config), "-r", str(wrapper)]
        return subprocess.run(args, cwd=root, env=env, capture_output=True, text=True,
                              timeout=timeout, check=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path)
    parser.add_argument("--timeout", type=float, default=40)
    arguments = parser.parse_args()
    result = run_check(arguments.script, arguments.timeout)
    print(result.stdout, end="")
    print(result.stderr, end="")
    raise SystemExit(result.returncode)
