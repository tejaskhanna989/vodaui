"""VodaPKG container creation, integrity and signature tests."""

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from vodapkg import MIMETYPE
from vodapkg.errors import PackageError, SignatureError, ValidationError
from vodapkg.installer import pack_app
from tests.helpers import make_native_app, make_test_key


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.src = make_native_app(self.root)
        self.key = make_test_key(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_roundtrip_signed(self):
        out = self.root / "signed.vpkg"
        pack_app(self.src, output=out, sign=True, key=self.key)
        with zipfile.ZipFile(out) as zf:
            self.assertEqual(zf.infolist()[0].filename, "mimetype")
            self.assertEqual(zf.infolist()[0].compress_type, zipfile.ZIP_STORED)
            self.assertEqual(zf.read("mimetype").decode(), MIMETYPE)
        from vodapkg.package import read_package

        pkg = read_package(out)
        self.assertTrue(pkg.is_signed)
        self.assertEqual(pkg.package_id, "com.example.demo")
        self.assertIn("assets/icon.png", [f.path for f in pkg.files])
        self.assertTrue(pkg.executable.startswith("bin/"))

    def test_unsigned_rejected_by_default(self):
        out = self.root / "unsigned.vpkg"
        pack_app(self.src, output=out)
        from vodapkg.package import read_package

        with self.assertRaises(SignatureError):
            read_package(out)
        self.assertEqual(read_package(out, allow_unsigned=True).is_signed, False)

    def test_tampered_payload_detected(self):
        out = self.root / "tampered.vpkg"
        pack_app(self.src, output=out, sign=True, key=self.key)
        with zipfile.ZipFile(out, "a") as zf:
            zf.writestr("files/assets/note.txt", "evil")
        from vodapkg.package import read_package

        with self.assertRaises(PackageError):
            read_package(out)

    def test_tampered_manifest_breaks_signature(self):
        out = self.root / "tampered.vpkg"
        pack_app(self.src, output=out, sign=True, key=self.key)
        with zipfile.ZipFile(out, "r") as zf:
            entries = {i.filename: (i, zf.read(i.filename)) for i in zf.infolist()}
        manifest = json.loads(entries["manifest.json"][1])
        manifest["name"] = "Tampered"
        entries["manifest.json"] = (entries["manifest.json"][0], json.dumps(manifest).encode())
        with zipfile.ZipFile(out, "w") as zf:
            for name, (info, data) in entries.items():
                zf.writestr(info, data)
        from vodapkg.package import read_package

        with self.assertRaises(SignatureError):
            read_package(out)

    def test_unexpected_entry_rejected(self):
        out = self.root / "extra.vpkg"
        pack_app(self.src, output=out, sign=True, key=self.key)
        with zipfile.ZipFile(out, "a") as zf:
            zf.writestr("files/evil.sh", "echo bad")
        from vodapkg.package import read_package

        with self.assertRaises(PackageError):
            read_package(out)

    def test_invalid_zip(self):
        bad = self.root / "bad.vpkg"
        bad.write_text("not a zip")
        from vodapkg.package import read_package

        with self.assertRaises(PackageError):
            read_package(bad)

    def test_path_traversal_entry_rejected(self):
        out = self.root / "traversal.vpkg"
        pack_app(self.src, output=out, sign=True, key=self.key)
        with zipfile.ZipFile(out, "r") as zf:
            entries = {i.filename: (i, zf.read(i.filename)) for i in zf.infolist()}
        manifest = json.loads(entries["manifest.json"][1])
        manifest["payload"]["files"].append(
            {"path": "../evil", "sha256": "0" * 64, "size": 3, "mode": "0644", "kind": "resource"}
        )
        entries["manifest.json"] = (entries["manifest.json"][0], json.dumps(manifest).encode())
        entries["files/../evil"] = (
            zipfile.ZipInfo("files/../evil"),
            b"bad",
        )
        with zipfile.ZipFile(out, "w") as zf:
            for name, (info, data) in entries.items():
                zf.writestr(info, data)
        from vodapkg.package import read_package

        with self.assertRaises((ValidationError, PackageError, SignatureError)):
            read_package(out)


if __name__ == "__main__":
    unittest.main()
