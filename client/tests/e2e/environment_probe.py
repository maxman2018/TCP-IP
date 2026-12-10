"""CI-004-A: reject incompatible prebuilt Linux browser environments.

No dependency installs or external network requests. Real E2E and fault
probes remain separate required gates.
"""
import importlib.metadata
import json
import os
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

EXPECTED = "1.65.3"
ENGINES = frozenset({"chromium", "firefox", "webkit"})


def require(condition, stage):
    if not condition:
        raise RuntimeError(stage)


def inspect():
    engine = os.getenv("E2E_BROWSER")
    require(engine in ENGINES, "engine")
    require(sys.platform == "linux" and sys.version_info[:2] == (3, 13),
            "python_platform")
    require(os.getuid() != 0, "non_root")
    require(os.getenv("PLAYWRIGHT_BROWSERS_PATH") == "/ms-playwright",
            "browser_path")
    require(importlib.metadata.version("playwright") == EXPECTED, "version")
    root = Path("/ms-playwright").resolve(strict=True)
    with sync_playwright() as playwright:
        executable = Path(getattr(playwright, engine).executable_path).resolve(strict=True)
        require(executable.is_relative_to(root) and executable.is_file()
                and os.access(executable, os.X_OK), "executable")
        browser = getattr(playwright, engine).launch(headless=True, timeout=20000)
        try:
            page = browser.new_page()
            page.set_content("<title>CI environment probe</title>", timeout=5000)
            require(page.title() == "CI environment probe", "page")
            version = browser.version
        finally:
            browser.close()
    return {"schema_version": 1, "status": "READY", "engine": engine,
            "python": ".".join(str(x) for x in sys.version_info[:3]),
            "playwright": EXPECTED, "browser_version": version,
            "environment": "prebuilt_noble", "non_root": True}


def main():
    try:
        require(sys.argv[1:] == ["--prebuilt"], "arguments")
        result = inspect()
    except Exception:
        print('E2E_ENVIRONMENT {"status":"INCOMPLETE","scope":"prebuilt_noble"}',
              flush=True)
        raise
    print("E2E_ENVIRONMENT " + json.dumps(result, allow_nan=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
