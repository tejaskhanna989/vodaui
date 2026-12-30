import unittest
from apps.first_party import vfiles, vsettings, vterminal, vmonitor, vstore

class FirstPartyAppsTests(unittest.TestCase):
    def test_vsettings(self):
        self.assertIn('network', vsettings.get_settings())
    def test_vterminal(self):
        self.assertIn('vodapkg', vterminal.help_text())
    def test_vmonitor(self):
        self.assertIn('pid', vmonitor.snapshot())
    def test_vstore(self):
        self.assertTrue(isinstance(vstore.catalog(), list))

if __name__ == '__main__':
    unittest.main()
