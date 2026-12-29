import tempfile, unittest
from pathlib import Path
from shell.model import VodaUIShell

class VodaUIOSTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.shell = VodaUIShell(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_has_12_builtin_apps(self):
        apps = self.shell.apps.list_apps()
        self.assertEqual(len(apps), 12)
        names = {a.name for a in apps}
        for expected in ["Vallery","Vettings","Vontrol Center","View","Vudio","Viles","Votes","Valendar","Vath","Vext","Vransfer","Vonitor"]:
            self.assertIn(expected, names)

    def test_default_button_mappings(self):
        m = self.shell.buttons.mapping()
        self.assertEqual(m["power"], "open_power_menu")
        self.assertEqual(m["shutter"], "toggle_screen")
        self.assertEqual(m["zoom_in"], "volume_up")
        self.assertEqual(m["zoom_out"], "volume_down")
        self.assertEqual(m["media_view"], "open_gallery")

    def test_power_button_opens_power_menu(self):
        self.shell.go_home()
        r = self.shell.handle_button("power")
        self.assertEqual(self.shell.screen, "power")
        self.assertEqual(r["action"], "open_power_menu")

    def test_shutter_toggles_screen(self):
        self.shell.go_home()
        self.shell.handle_button("shutter")
        self.assertFalse(self.shell.power.screen_on)
        self.assertEqual(self.shell.screen, "lock")
        self.shell.handle_button("shutter")
        self.assertTrue(self.shell.power.screen_on)

    def test_zoom_volume(self):
        self.shell.settings.set("sound", "volume", 50)
        self.shell.handle_button("zoom_in")
        self.assertEqual(self.shell.settings.get("sound","volume"), 55)
        self.shell.handle_button("zoom_out")
        self.assertEqual(self.shell.settings.get("sound","volume"), 50)

    def test_media_view_opens_gallery(self):
        self.shell.handle_button("media_view")
        self.assertEqual(self.shell.screen, "app")
        self.assertEqual(self.shell.current_app, "com.vodaui.view")

    def test_button_remap_and_conflict(self):
        self.shell.buttons.remap("media_view", "open_camera")
        self.assertEqual(self.shell.buttons.mapping()["media_view"], "open_camera")
        with self.assertRaises(ValueError):
            self.shell.buttons.remap("shutter", "open_camera")

    def test_theme_persistence(self):
        self.shell.settings.set("appearance", "theme", "dark")
        self.shell.settings.set("appearance", "accent", "green")
        self.assertEqual(self.shell.theme().name, "dark")
        self.assertEqual(self.shell.theme().accent.lower(), "#2e9b6f")

    def test_notes_app(self):
        n = self.shell.notes.create("Hello", "World")
        self.assertEqual(n["title"], "Hello")
        notes = self.shell.notes.list()
        self.assertEqual(len(notes), 1)
        self.shell.notes.save(n["id"], "Hello2", "World2")
        self.assertEqual(self.shell.notes.list()[0]["title"], "Hello2")
        self.assertTrue(self.shell.notes.delete(n["id"]))

    def test_calendar_app(self):
        e = self.shell.calendar.create("Test", "2026-12-29", "10:00")
        self.assertEqual(len(self.shell.calendar.list()), 1)
        self.shell.calendar.update(e["id"], title="Updated")
        self.assertEqual(self.shell.calendar.list()[0]["title"], "Updated")
        self.assertTrue(self.shell.calendar.delete(e["id"]))

    def test_calculator(self):
        self.assertEqual(self.shell.calc.evaluate("2+2"), "4")
        self.assertEqual(self.shell.calc.evaluate("(10/4)"), "2.5")

    def test_files_gallery_audio_monitor(self):
        self.shell.files.mkdir("docs")
        self.assertTrue(any(i["name"]=="docs" for i in self.shell.files.list("")))
        snap = self.shell.monitor.snapshot()
        self.assertEqual(snap["os"], "VodaUI")
        self.assertIn("storage_total", snap)

    def test_camera_is_honest_when_unavailable(self):
        st = self.shell.camera.status()
        self.assertFalse(st["available"])
        cap = self.shell.camera.capture()
        self.assertEqual(cap["status"], "simulated")

    def test_power_menu(self):
        self.shell.go_home(); self.shell.handle_button("power")
        r = self.shell.power_action("sleep")
        self.assertEqual(r["status"], "ok")
        self.assertEqual(self.shell.screen, "lock")

if __name__ == '__main__':
    unittest.main()
