import tempfile, unittest
from pathlib import Path
from vodapkg.manifest import detect_source_manifest
from vodapkg.installer import _validate_installer_path
from vodapkg.errors import ValidationError

class PackagingPCTests(unittest.TestCase):
    def test_detect_web_app(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td); (d/'index.html').write_text('<html></html>')
            m=detect_source_manifest(d)
            self.assertEqual(m.build_type,'web')
            self.assertEqual(m.entry,'index.html')

    def test_detect_react_project(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td); (d/'package.json').write_text('{"name":"my-app","version":"1.2.3"}')
            (d/'index.html').write_text('<html></html>')
            m=detect_source_manifest(d)
            self.assertEqual(m.build_type,'web')
            self.assertEqual(m.name,'my-app')

    def test_installer_allowlist(self):
        _validate_installer_path(Path('app.vpkg'))
        _validate_installer_path(Path('App.AppImage'))
        with self.assertRaises(ValidationError):
            _validate_installer_path(Path('app.deb'))

if __name__=='__main__':
    unittest.main()
