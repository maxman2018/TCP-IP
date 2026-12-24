"""ADR-001: runtime must not directly import the QA research package.

Static source-level regression guard only; not a dynamic import sandbox.
"""
import ast
from importlib.util import resolve_name
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


def qa_imports(source, package):
    """Return offending static import module names, including relative imports."""
    findings = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            parent = node.module or ""
            if node.level:
                parent = resolve_name("." * node.level + parent, package)
            names = [parent] + [parent + "." + alias.name for alias in node.names]
        else:
            continue
        for name in names:
            if name == "client.qa" or name.startswith("client.qa."):
                findings.append(name)
    return findings


def runtime_paths():
    """Explicit ownership scope; do not traverse peer server or virtualenvs."""
    paths = list((ROOT / "client").glob("*.py"))
    for directory in ("client/developer", "client/services", "security_transport"):
        paths.extend((ROOT / directory).glob("*.py"))
    return sorted(paths)


def package_for(path):
    return ".".join(path.relative_to(ROOT).parts[:-1])


class ArchitectureBoundaryTest(unittest.TestCase):
    def test_absolute_qa_imports_detected(self):
        for source in ("import client.qa.load_parallel as experiment",
                       "from client.qa import load_native",
                       "from client import qa as research"):
            with self.subTest(source=source):
                self.assertTrue(qa_imports(source, "client"))

    def test_relative_qa_imports_detected(self):
        for source, package in (("from .qa import load_resources", "client"),
                                ("from ..qa.load_parallel import BoundedPeer", "client.services"),
                                ("from .. import qa", "client.developer")):
            with self.subTest(source=source):
                self.assertTrue(qa_imports(source, package))

    def test_runtime_and_simulation_imports_allowed(self):
        source = ("from ..transport import BackendError\n"
                  "from .simulation import SimulationState\n"
                  "import client.services.registry\n"
                  "import security_transport.tls_server\n")
        self.assertEqual(qa_imports(source, "client.services"), [])

    def test_owned_runtime_does_not_import_qa(self):
        paths = runtime_paths()
        self.assertTrue(paths)
        self.assertIn(ROOT / "client" / "app.py", paths)
        self.assertIn(ROOT / "client" / "sim_demo.py", paths)
        self.assertIn(ROOT / "security_transport" / "tls_server.py", paths)
        for path in paths:
            with self.subTest(path=str(path.relative_to(ROOT))):
                self.assertEqual(qa_imports(path.read_text(encoding="utf-8-sig"),
                                            package_for(path)), [])


if __name__ == "__main__":
    unittest.main()
