import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("helper", ROOT / "settings" / "helper.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)

GDM_PASSWORD = """\
auth     [success=done ignore=ignore default=bad] pam_selinux_permit.so
auth        substack      gdm-password-auth-substack
-auth       optional      pam_gnome_keyring.so
auth        include       postlogin

account     required      pam_nologin.so
"""

NO_PERMIT = """\
#%PAM-1.0
auth        substack      gdm-password-auth-substack
account     required      pam_nologin.so
"""


class PamBlock(unittest.TestCase):
    def test_enable_goes_after_selinux_permit(self):
        lines = helper.enable(GDM_PASSWORD).splitlines()
        self.assertIn("pam_selinux_permit.so", lines[0])
        self.assertEqual(lines[1:4], helper.BLOCK)
        self.assertIn("gdm-password-auth-substack", lines[4])

    def test_enable_goes_before_first_auth_without_permit(self):
        lines = helper.enable(NO_PERMIT).splitlines()
        self.assertEqual(lines[0], "#%PAM-1.0")
        self.assertEqual(lines[1:4], helper.BLOCK)

    def test_enable_twice_changes_nothing(self):
        once = helper.enable(GDM_PASSWORD)
        self.assertEqual(helper.enable(once), once)

    def test_disable_restores_original(self):
        self.assertEqual(helper.disable(helper.enable(GDM_PASSWORD)), GDM_PASSWORD)

    def test_is_enabled(self):
        self.assertFalse(helper.is_enabled(GDM_PASSWORD))
        self.assertTrue(helper.is_enabled(helper.enable(GDM_PASSWORD)))

    def test_lock_check_guards_howdy(self):
        self.assertIn("default=1", helper.BLOCK[1])
        self.assertIn(helper.LOCK_CHECK, helper.BLOCK[1])
        self.assertTrue(helper.BLOCK[2].split()[1:] == ["sufficient", "pam_howdy.so"])

    def test_lock_check_failure_stays_out_of_the_journal(self):
        # At login the check fails on purpose, and pam_exec logged it as an error each time.
        self.assertIn("quiet_log", helper.BLOCK[1].split())

    def test_disable_removes_block_from_before_quiet_log(self):
        old = [helper.BLOCK[0], helper.BLOCK[1].replace(" quiet_log", ""), helper.BLOCK[2]]
        lines = GDM_PASSWORD.splitlines()
        text = "\n".join(lines[:1] + old + lines[1:]) + "\n"
        self.assertEqual(helper.disable(text), GDM_PASSWORD)

    def test_no_auth_line_is_an_error(self):
        with self.assertRaises(helper.HelperError):
            helper.enable("account required pam_nologin.so\n")


class VendorUpdate(unittest.TestCase):
    def test_copy_made_from_current_vendor_file_is_current(self):
        self.assertTrue(helper.is_current(helper.enable(GDM_PASSWORD), GDM_PASSWORD))

    def test_copy_is_stale_after_vendor_change(self):
        updated = GDM_PASSWORD + "session     optional      pam_new.so\n"
        self.assertFalse(helper.is_current(helper.enable(GDM_PASSWORD), updated))


class Arguments(unittest.TestCase):
    def test_label(self):
        self.assertEqual(helper.check_label("Okulary"), "Okulary")
        self.assertEqual(helper.check_label("  W okularach  "), "W okularach")
        for bad in ["", "a,b", "x" * 25, "tab\there", "nowa\nlinia"]:
            with self.assertRaises(helper.HelperError, msg=bad):
                helper.check_label(bad)

    def test_model_id(self):
        self.assertEqual(helper.check_model_id("3"), "3")
        for bad in ["-1", "a", "", "1 2"]:
            with self.assertRaises(helper.HelperError, msg=bad):
                helper.check_model_id(bad)

    def test_settings(self):
        self.assertEqual(helper.check_setting("certainty", "3.5"), "3.5")
        self.assertEqual(helper.check_setting("dark_threshold", "90"), "90")
        self.assertEqual(helper.check_setting("timeout", "6"), "6")
        for key, value in [("certainty", "0.5"), ("certainty", "x"),
                           ("dark_threshold", "101"), ("timeout", "0"),
                           ("disabled", "true"), ("device_path", "/etc/passwd"),
                           ("device_path", "/dev/v4l/by-path/../../sda")]:
            with self.assertRaises(helper.HelperError, msg=(key, value)):
                helper.check_setting(key, value)


if __name__ == "__main__":
    unittest.main()
