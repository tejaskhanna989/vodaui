import tempfile, unittest
from pathlib import Path
from vodapkg.installer import pack_app
from vodapkg.package import read_package
from tests.helpers import make_native_app, make_test_key

class SecurityTests(unittest.TestCase):
    def test_tampered_package_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            key=make_test_key(root)
            src=make_native_app(root/'app','com.example.sec')
            out=root/'a.vpkg'
            pack_app(src, output=out, sign=True, key=key)
            b=bytearray(out.read_bytes())
            b[-10] ^= 0xFF
            tampered=root/'t.vpkg'
            tampered.write_bytes(b)
            with self.assertRaises(Exception):
                read_package(tampered)

if __name__=='__main__':
    unittest.main()
