import tempfile, unittest
from pathlib import Path
from codespace.core import safe_path, docker_available, run_in_sandbox, SandboxError

class CodeSpaceTests(unittest.TestCase):
    def test_safe_path_inside_workspace(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve(); self.assertEqual(safe_path(root,"src/main.py"),root/"src"/"main.py")
    def test_reject_path_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): safe_path(Path(d).resolve(),"../escape.py")
    def test_reject_empty_path(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): safe_path(Path(d).resolve(),"")
    def test_no_unsandboxed_fallback(self):
        if not docker_available():
            with tempfile.TemporaryDirectory() as d:
                f=Path(d)/"x.py"; f.write_text("print('x')")
                with self.assertRaises(SandboxError): run_in_sandbox(Path(d),"x.py")

if __name__ == "__main__": unittest.main()