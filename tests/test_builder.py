"""Builder tests for native, python, script, web and static payload types."""

import tempfile
import unittest
from pathlib import Path

from vonepkg.builder import build_app
from vonepkg.errors import BuildError
from vonepkg.manifest import Manifest
from tests.helpers import make_icon, make_native_app


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.payload = self.root / "payload"
        self.payload.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_native_build(self):
        src = make_native_app(self.root)
        m = Manifest(id="com.example.demo", name="Demo", version="1.0.0",
                     icon="assets/icon.png", build_type="native", entry="src/main.c")
        res = build_app(m, src, self.payload)
        self.assertTrue((self.payload / res.executable).is_file())
        self.assertTrue((self.payload / "assets/icon.png").is_file())
        self.assertTrue((self.payload / "assets/note.txt").is_file())

    def test_native_compile_error(self):
        src = make_native_app(self.root / "broken")
        (src / "src" / "main.c").write_text("int main( { broken\n", encoding="utf-8")
        m = Manifest(id="com.example.demo", name="Demo", version="1.0.0",
                     build_type="native", entry="src/main.c")
        with self.assertRaises(BuildError):
            build_app(m, src, self.root / "p2")

    def test_python_build_checks_syntax(self):
        src = self.root / "py"
        (src / "src").mkdir(parents=True)
        make_icon(src / "assets/icon.png")
        (src / "src" / "main.py").write_text('print("ok")\n', encoding="utf-8")
        m = Manifest(id="com.example.py", name="Py", version="1.0.0",
                     icon="assets/icon.png", build_type="python", entry="src/main.py")
        res = build_app(m, src, self.payload)
        text = (self.payload / res.executable).read_text(encoding="utf-8")
        self.assertTrue(text.startswith("#!"))
        (src / "src" / "main.py").write_text("def broken(:\n", encoding="utf-8")
        with self.assertRaises(BuildError):
            build_app(m, src, self.root / "p_bad")

    def test_script_build(self):
        src = self.root / "sh"
        (src / "src").mkdir(parents=True)
        (src / "src" / "run.sh").write_text('echo hi\n', encoding="utf-8")
        m = Manifest(id="com.example.sh", name="Sh", version="1.0.0",
                     build_type="script", entry="src/run.sh", interpreter="sh")
        res = build_app(m, src, self.payload)
        self.assertTrue((self.payload / res.executable).stat().st_mode & 0o111)

    def test_web_build(self):
        src = self.root / "web"
        make_icon(src / "assets/icon.png")
        (src / "index.html").write_text("<h1>hi</h1>", encoding="utf-8")
        m = Manifest(id="com.example.web", name="Web", version="1.0.0",
                     icon="assets/icon.png", build_type="web", entry="index.html")
        res = build_app(m, src, self.payload)
        self.assertEqual(res.executable, "index.html")
        self.assertTrue((self.payload / "assets/icon.png").is_file())

    def test_static_build(self):
        src = self.root / "static"
        make_icon(src / "assets/icon.png")
        m = Manifest(id="com.example.static", name="Static", version="1.0.0",
                     icon="assets/icon.png", build_type="static")
        res = build_app(m, src, self.payload)
        self.assertEqual(res.executable, "")
        self.assertTrue((self.payload / "assets/icon.png").is_file())

    def test_unknown_builder(self):
        m = Manifest(id="com.example.x", name="X", version="1.0.0", build_type="cobol")
        with self.assertRaises(BuildError):
            build_app(m, self.root, self.payload)


if __name__ == "__main__":
    unittest.main()
