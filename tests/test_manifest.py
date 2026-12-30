"""vodapkg.toml manifest validation tests."""

import tempfile
import unittest
from pathlib import Path

from vodapkg.errors import ManifestError, ValidationError
from vodapkg.manifest import load_source_manifest, parse_dependency_string, validate_manifest
from tests.helpers import make_icon, make_native_app


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, text: str) -> Path:
        src = self.root / "app"
        src.mkdir(exist_ok=True)
        make_icon(src / "assets" / "icon.png")
        (src / "src").mkdir(exist_ok=True)
        (src / "src" / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")
        (src / "vodapkg.toml").write_text(text, encoding="utf-8")
        return src

    def test_valid_manifest(self):
        src = make_native_app(self.root)
        m = load_source_manifest(src)
        self.assertEqual(m.id, "com.example.demo")
        self.assertEqual(m.version, "1.0.0")
        self.assertEqual(m.build_type, "native")
        self.assertEqual(m.vodaui_version, ">=0.1.0")

    def test_missing_manifest(self):
        with self.assertRaises(ManifestError):
            load_source_manifest(self.root / "empty")

    def test_invalid_toml(self):
        src = self._write("[app\nid = 'bad'")
        with self.assertRaises(ManifestError):
            load_source_manifest(src)

    def test_invalid_id(self):
        src = self._write('[app]\nid = "BadID"\nname = "X"\nversion = "1.0.0"\n')
        with self.assertRaises(ManifestError):
            load_source_manifest(src)

    def test_invalid_version(self):
        src = self._write('[app]\nid = "com.example.x"\nname = "X"\nversion = "1.0.0"\n[build]\ntype="static"')
        # version is valid here by accident? no wait - 1.0.0 is valid. make it invalid:
        src = self._write('[app]\nid = "com.example.x"\nname = "X"\nversion = "1.0"\n[build]\ntype="static"')
        with self.assertRaises(ManifestError):
            load_source_manifest(src)

    def test_unknown_build_type(self):
        src = self._write('[app]\nid = "com.example.x"\nname = "X"\nversion = "1.0.0"\n[build]\ntype = "rust"\nentry="src/main.c"')
        with self.assertRaises(ManifestError):
            load_source_manifest(src)

    def test_unknown_permission(self):
        src = self._write(
            '[app]\nid = "com.example.x"\nname = "X"\nversion = "1.0.0"\n'
            '[build]\ntype="static"\n[permissions]\nroot = true\n'
        )
        with self.assertRaises(ManifestError):
            load_source_manifest(src)

    def test_non_boolean_permission(self):
        src = self._write(
            '[app]\nid = "com.example.x"\nname = "X"\nversion = "1.0.0"\n'
            '[build]\ntype="static"\n[permissions]\nnetwork = "yes"\n'
        )
        with self.assertRaises(ManifestError):
            load_source_manifest(src)

    def test_invalid_dependency_constraint(self):
        with self.assertRaises(ManifestError):
            parse_dependency_string("com.example.lib ~1.0")

    def test_path_traversal_in_icon(self):
        src = self._write(
            '[app]\nid = "com.example.x"\nname = "X"\nversion = "1.0.0"\n'
            'icon = "../escape.png"\n[build]\ntype="static"\n'
        )
        with self.assertRaises(ValidationError):
            load_source_manifest(src)

    def test_missing_icon(self):
        src = self._write(
            '[app]\nid = "com.example.x"\nname = "X"\nversion = "1.0.0"\n'
            'icon = "assets/missing.png"\n[build]\ntype="static"\n'
        )
        with self.assertRaises(ManifestError):
            load_source_manifest(src)


if __name__ == "__main__":
    unittest.main()
