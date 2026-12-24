"""Windowed Windows entry: never silently start Preview or bypass asset preflight."""
from contextlib import ExitStack
import os
import sys


def execute(args):
    from client.nonchat_frozen import check_frozen_nonchat
    if not check_frozen_nonchat():
        if not args:
            try:
                from tkinter import messagebox
                messagebox.showerror("TCP/IP Workbench", "封裝資產或相依性驗證失敗。請重新解壓縮已核驗版本。")
            except Exception:
                pass
        return 4
    if (args not in ([], ["--check-assets"], ["--check-only"], ["--check-only", "--disposable-ci"], ["--check-managed"])
            and not (len(args) == 2 and args[0] == "--check-managed-import" and args[1])):
        return 2
    from client.nonchat_launcher import main
    return main(args)


def main():
    with ExitStack() as stack:
        for name in ("stdout", "stderr"):
            if getattr(sys, name) is None:
                stream = stack.enter_context(open(os.devnull, "w", encoding="utf-8"))
                setattr(sys, name, stream)
                stack.callback(setattr, sys, name, None)
        return execute(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
