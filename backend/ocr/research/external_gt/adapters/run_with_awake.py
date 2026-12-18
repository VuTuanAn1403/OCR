"""Keep Windows awake (ES_SYSTEM_REQUIRED) while a child command runs, then restore."""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def _set_awake(enable: bool) -> None:
    if os.name != "nt":
        return
    flags = (ES_CONTINUOUS | ES_SYSTEM_REQUIRED) if enable else ES_CONTINUOUS
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(flags)
    except Exception:
        pass


def main() -> int:
    args = sys.argv[1:]
    if args and args[0] == "--":
        args = args[1:]
    if not args:
        print("Usage: run_with_awake.py [--] <command...>", file=sys.stderr)
        return 2
    _set_awake(True)
    try:
        proc = subprocess.run(args)
        return int(proc.returncode)
    finally:
        _set_awake(False)


if __name__ == "__main__":
    raise SystemExit(main())
