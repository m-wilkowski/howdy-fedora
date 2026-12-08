#!/usr/bin/python3
"""Face Login: GNOME settings window for Howdy."""

import configparser
import datetime
import importlib.machinery
import importlib.util
import fcntl
import gettext
import json
import locale
import os
import pathlib
import pwd
import struct
import sys
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

APP_ID = "io.github.m_wilkowski.HowdySettings"
HELPER = "/usr/libexec/howdy-settings/helper"
CONFIG = pathlib.Path("/etc/howdy/config.ini")
MODELS = pathlib.Path("/etc/howdy/models")
CAMERAS = pathlib.Path("/dev/v4l/by-path")
ENROLL = "/usr/libexec/howdy-settings/enroll"
PRESENCE = "howdy-presence.service"
USER = pwd.getpwuid(os.getuid()).pw_name
_loader = importlib.machinery.SourceFileLoader("helper", HELPER)
pam = importlib.util.module_from_spec(importlib.util.spec_from_loader("helper", _loader))
_loader.exec_module(pam)
_ = gettext.translation("howdy-settings", fallback=True).gettext

RESULTS = {
    0: _("Recognised, score {} with the limit at {}"),
    10: _("No face added yet"),
    11: _("Not recognised, best score {} with the limit at {}"),
    12: _("Recognition stopped"),
    13: _("The image is too dark, raise the darkness limit"),
    14: _("Cannot open the camera"),
}


def read_config():
    config = configparser.ConfigParser()
    config.read(CONFIG)
    return config


def read_models():
    path = MODELS / f"{USER}.dat"
    return json.loads(path.read_text()) if path.exists() else []


def away_lock_enabled():
    process = Gio.Subprocess.new(["systemctl", "--user", "is-enabled", PRESENCE],
                                 Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
    _ok, output, _err = process.communicate_utf8(None, None)
    return output.strip() == "enabled"


def pam_state():
    """(enabled, stale): stale when GDM updated its PAM file after our copy was made."""
    if not pam.PAM_FILE.exists():
        return False, False
    copy = pam.PAM_FILE.read_text()
    enabled = pam.is_enabled(copy)
    return enabled, enabled and not pam.is_current(copy, pam.PAM_VENDOR.read_text())


VIDIOC_ENUM_FMT = 0xC0405602  # _IOWR('V', 2, struct v4l2_fmtdesc)
MONOCHROME = {b"GREY", b"Y10 ", b"Y12 ", b"Y16 ", b"Y8I ", b"Y12I"}


def pixel_formats(node):
    formats = set()
    with open(node, "rb", buffering=0) as device:
        for index in range(32):
            # struct v4l2_fmtdesc: index, type (1 = video capture), then 56 bytes
            desc = bytearray(struct.pack("II", index, 1) + bytes(56))
            try:
                fcntl.ioctl(device, VIDIOC_ENUM_FMT, desc)
            except OSError:
                break
            formats.add(bytes(desc[44:48]))
    return formats


def cameras():
    """Capture devices as (stable path, name), infrared cameras first."""
    found = {}
    for path in sorted(CAMERAS.glob("*-video-index0")):
        node = path.resolve()
        formats = pixel_formats(node)
        if not formats or node in found:
            continue
        kind = _("Infrared") if formats & MONOCHROME else _("Colour")
        found[node] = (not formats & MONOCHROME, str(path), f"{kind} ({node.name})")
    return [(path, name) for _rgb, path, name in sorted(found.values())]


class Preview:
    """Shows the infrared camera with a frame around detected faces."""

    def __init__(self, picture):
        self.picture = picture
        self.thread = None
        self.running = False

    def start(self, device):
        self.stop()
        if device in (None, "none"):
            return
        self.running = True
        self.thread = threading.Thread(target=self.loop, args=(device,), daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join()
            self.thread = None

    def loop(self, device):
        import cv2
        import dlib
        detector = dlib.get_frontal_face_detector()
        capture = cv2.VideoCapture(device, cv2.CAP_V4L2)
        bright, count, faces = 0.0, 0, []
        while self.running:
            ok, frame = capture.read()
            if not ok:
                GLib.idle_add(self.picture.set_paintable, None)
                break
            if frame.ndim == 3:
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            # Infrared emitters often light every other frame: skip the dark ones
            mean = float(frame.mean())
            bright = max(bright * 0.95, mean)
            if mean < bright / 2:
                continue
            if count % 3 == 0:
                faces = detector(frame, 0)
            count += 1
            for face in faces:
                cv2.rectangle(frame, (face.left(), face.top()),
                              (face.right(), face.bottom()), 255, 2)
            height, width = frame.shape
            texture = Gdk.MemoryTexture.new(width, height, Gdk.MemoryFormat.G8,
                                            GLib.Bytes.new(frame.tobytes()), width)
            GLib.idle_add(self.picture.set_paintable, texture)
        capture.release()


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=_("Face Login"),
                         default_width=600, default_height=720)
        self.pending = {}
        self.toasts = Adw.ToastOverlay()
        page = Adw.PreferencesPage()

        unlock = Adw.PreferencesGroup(description=_(
            "Unlock the screen by looking at the infrared camera. Your password keeps "
            "working, and logging in after a restart still asks for it."))
        self.unlock = Adw.SwitchRow(title=_("Face Unlock"), subtitle=_("On the lock screen"))
        self.unlock_handler = self.unlock.connect("notify::active", self.on_unlock)
        unlock.add(self.unlock)
        self.away = Adw.SwitchRow(title=_("Lock When Away"),
                                  subtitle=_("Lock the screen when you leave"))
        self.away_handler = self.away.connect("notify::active", self.on_away)
        unlock.add(self.away)
        page.add(unlock)

        add = Gtk.Button(child=Adw.ButtonContent(icon_name="list-add-symbolic",
                                                 label=_("Add Face")),
                         css_classes=["flat"])
        add.connect("clicked", self.on_add)
        self.faces = Adw.PreferencesGroup(title=_("Faces"), header_suffix=add)
        self.face_rows = []
        page.add(self.faces)

        camera = Adw.PreferencesGroup(title=_("Camera"))
        self.picture = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, height_request=300)
        camera.add(Adw.PreferencesRow(activatable=False, child=self.picture,
                                      overflow=Gtk.Overflow.HIDDEN))
        self.devices = cameras()
        self.camera = Adw.ComboRow(title=_("Device"), model=Gtk.StringList.new(
            [name for _path, name in self.devices]))
        camera.add(self.camera)
        self.test = Adw.ButtonRow(title=_("Test Recognition"))
        self.test.connect("activated", self.on_test)
        camera.add(self.test)
        page.add(camera)

        advanced = Adw.PreferencesGroup(title=_("Advanced"))
        self.spins = {
            "certainty": Adw.SpinRow.new_with_range(1.0, 6.0, 0.1),
            "dark_threshold": Adw.SpinRow.new_with_range(0, 100, 1),
            "timeout": Adw.SpinRow.new_with_range(1, 15, 1),
        }
        texts = {
            "certainty": (_("Match Tolerance"), _("Lower values accept only closer matches")),
            "dark_threshold": (_("Darkness Limit"), _("Raise it when every frame is too dark")),
            "timeout": (_("Time Limit"), _("Seconds to look for a face")),
        }
        for key, spin in self.spins.items():
            spin.set_title(texts[key][0])
            spin.set_subtitle(texts[key][1])
            spin.set_digits(1 if key == "certainty" else 0)
            advanced.add(spin)
        page.add(advanced)

        self.toasts.set_child(page)
        self.banner = Adw.Banner(
            title=_("The system login settings changed, refresh face unlock"),
            button_label=_("Refresh"))
        self.banner.connect("button-clicked", lambda _b: self.run_helper("refresh-unlock"))
        view = Adw.ToolbarView(content=self.toasts)
        view.add_top_bar(Adw.HeaderBar())
        view.add_top_bar(self.banner)
        self.set_content(view)

        self.preview = Preview(self.picture)
        self.refresh()
        self.camera.connect("notify::selected", self.on_camera)
        for key, spin in self.spins.items():
            spin.connect("notify::value", self.on_spin, key)
        self.connect("close-request", lambda *_a: self.preview.stop())
        # The lock screen needs the camera, so the preview runs only while the window is in front
        self.connect("notify::is-active", self.on_active)
        self.preview.start(self.device())

    def on_active(self, _window, _param):
        if not self.is_active():
            self.preview.stop()
        elif self.get_sensitive() and self.test.get_sensitive():
            self.preview.start(self.device())

    def device(self):
        selected = self.camera.get_selected()
        return self.devices[selected][0] if selected < len(self.devices) else None

    def refresh(self):
        config = read_config()
        enabled, stale = pam_state()
        with self.unlock.handler_block(self.unlock_handler):
            self.unlock.set_active(enabled)
        self.banner.set_revealed(stale)
        with self.away.handler_block(self.away_handler):
            self.away.set_active(away_lock_enabled())

        for row in self.face_rows:
            self.faces.remove(row)
        models = read_models()
        self.face_rows = [self.face_row(model) for model in models]
        if not models:
            self.face_rows = [Adw.ActionRow(title=_("No face added yet"),
                                            css_classes=["dim-label"])]
        for row in self.face_rows:
            self.faces.add(row)
        # It looks for your face, so it needs one; switching it off stays possible
        self.away.set_sensitive(bool(models) or self.away.get_active())

        current = config.get("video", "device_path", fallback="none")
        paths = [path for path, _name in self.devices]
        if current in paths:
            self.camera.set_selected(paths.index(current))
        for key, spin in self.spins.items():
            spin.set_value(config.getfloat("video", key))

    def face_row(self, model):
        added = datetime.datetime.fromtimestamp(model["time"]).strftime("%x")
        row = Adw.ActionRow(title=GLib.markup_escape_text(model["label"]),
                            subtitle=_("Added {}").format(added))
        remove = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                            tooltip_text=_("Remove"), css_classes=["flat"])
        remove.connect("clicked", lambda _b: self.run_helper("remove", str(model["id"])))
        row.add_suffix(remove)
        return row

    def run_helper(self, *args, on_done=None):
        self.preview.stop()
        self.set_sensitive(False)
        process = Gio.Subprocess.new(["pkexec", HELPER, *args],
                                     Gio.SubprocessFlags.STDERR_PIPE)
        process.communicate_utf8_async(None, None, self.helper_done, on_done)

    def helper_done(self, process, result, on_done):
        _ok, _out, error = process.communicate_utf8_finish(result)
        status = process.get_exit_status()
        # pkexec exits with 126 when the user cancels the password dialog
        if status not in (0, 126):
            message = error.strip().splitlines()
            self.toasts.add_toast(Adw.Toast(title=_(message[0]) if message else _("The change failed")))
        self.set_sensitive(True)
        self.refresh()
        self.preview.start(self.device())
        if on_done and status == 0:
            on_done()

    def on_unlock(self, row, _param):
        self.run_helper("enable-unlock" if row.get_active() else "disable-unlock")

    def on_away(self, row, _param):
        row.set_sensitive(False)
        command = "enable" if row.get_active() else "disable"
        process = Gio.Subprocess.new(["systemctl", "--user", command, "--now", PRESENCE],
                                     Gio.SubprocessFlags.STDERR_PIPE)
        process.communicate_utf8_async(None, None, self.away_done)

    def away_done(self, process, result):
        _ok, _out, _err = process.communicate_utf8_finish(result)
        if process.get_exit_status() != 0:
            self.toasts.add_toast(Adw.Toast(title=_("The change failed")))
        self.refresh()

    def on_add(self, _button):
        entry = Gtk.Entry(text=_("Face {}").format(len(read_models()) + 1),
                          max_length=24, activates_default=True)
        dialog = Adw.AlertDialog(heading=_("Add Face"), extra_child=entry, body=_(
            "After you confirm, look into the camera and slowly turn your head left, "
            "right, up and down for eight seconds."))
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("add", _("Add"))
        dialog.set_response_appearance("add", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("add")
        dialog.connect("response", lambda _d, response: response == "add" and self.run_helper(
            "enroll", entry.get_text().replace(",", " ").strip() or _("Face"),
            on_done=lambda: self.toasts.add_toast(Adw.Toast(title=_("Face added")))))
        dialog.present(self)

    def on_camera(self, _row, _param):
        path = self.device()
        if path and path != read_config().get("video", "device_path", fallback=None):
            self.run_helper("set", "device_path", path)

    def on_spin(self, spin, _param, key):
        if key in self.pending:
            GLib.source_remove(self.pending[key])
        self.pending[key] = GLib.timeout_add(800, self.apply_spin, spin, key)

    def apply_spin(self, spin, key):
        del self.pending[key]
        value = f"{spin.get_value():.1f}" if key == "certainty" else str(int(spin.get_value()))
        if value != read_config().get("video", key, fallback=None):
            self.run_helper("set", key, value)
        return GLib.SOURCE_REMOVE

    def on_test(self, _row):
        self.preview.stop()
        self.test.set_sensitive(False)
        self.test.set_title(_("Look at the camera…"))
        process = Gio.Subprocess.new([sys.executable, ENROLL, "--score", USER],
                                     Gio.SubprocessFlags.STDOUT_PIPE)
        process.communicate_utf8_async(None, None, self.test_done)

    def test_done(self, process, result):
        _ok, output, _err = process.communicate_utf8_finish(result)
        status = process.get_exit_status()
        # "score limit", lower is closer; missing when no face was seen
        numbers = [locale.format_string("%.1f", float(n)) for n in output.split()]
        if status == 11 and not numbers:
            text = _("No face seen")
        else:
            text = RESULTS.get(status, _("Error {}")).format(*(numbers or [status]))
        self.toasts.add_toast(Adw.Toast(title=text))
        self.test.set_title(_("Test Recognition"))
        self.test.set_sensitive(True)
        self.preview.start(self.device())


def main():
    app = Adw.Application(application_id=APP_ID)
    app.connect("activate", lambda a: (a.props.active_window or Window(a)).present())
    return app.run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
