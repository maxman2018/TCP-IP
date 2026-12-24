"""Windowed Preview entrypoint with one noninteractive smoke operation."""
from contextlib import ExitStack
import os
import sys


def main():
    # PyInstaller --windowed can leave stdout/stderr None. Discard unavailable
    # streams only; never store raw request logs or create a persistent log file.
    with ExitStack() as stack:
        for name in ("stdout", "stderr"):
            if getattr(sys, name) is None:
                stream = stack.enter_context(open(os.devnull, "w", encoding="utf-8"))
                setattr(sys, name, stream)
                stack.callback(setattr, sys, name, None)
        return execute(sys.argv[1:])


def execute(args):
    if not args:
        from client.preview_gui import main as gui_main
        return gui_main()
    if args == ["--check-only"]:
        from client.preview_smoke import frozen_smoke
        return frozen_smoke()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
