# howdy-fedora

Fedora packages for [Howdy](https://github.com/boltgolt/howdy), face
authentication with an infrared camera, published in the COPR repository
[m-wilkowski/howdy](https://copr.fedorainfracloud.org/coprs/m-wilkowski/howdy/).

The packaging files in this repository are MIT licensed. Howdy itself is MIT
licensed, dlib is under the Boost Software License and the dlib face models
are CC0.

## Install

```
sudo dnf copr enable m-wilkowski/howdy
sudo dnf install howdy howdy-settings
```

The packages install Howdy but do not enable it in PAM. Turn it on in the
Face Login window, or by hand as described in [Manual setup](#manual-setup).

## Face Login window

![Face Login window](docs/face-login.png)

`howdy-settings` adds **Face Login** to the app grid. In it you can:

- turn on face unlock for the GNOME lock screen. The first login after a
  restart, `sudo` and polkit keep asking for the password, so GNOME Keyring
  unlocks as usual. The password field shows up at once and Howdy looks for
  your face in parallel;
- lock the screen when you walk away. When you stop typing, the infrared
  camera looks for your face now and then, less often the longer it sees
  you; when your face is gone, a notification gives you ten seconds before
  the screen locks. Only your face counts, a closed privacy shutter pauses
  it, and no frame is ever stored. It runs as the `howdy-presence` user
  service;
- add a face: the window records for eight seconds while you turn your head
  and keeps up to eight different frames, where `howdy add` keeps one;
- pick the camera, with infrared cameras listed first, and watch its preview;
- test recognition and see the match score next to the limit;
- change the match tolerance, the darkness limit and the time limit.

Changes go through a helper that asks for the administrator password. When a
GDM update replaces `/usr/lib/pam.d/gdm-password`, the window offers to
refresh face unlock.

## Manual setup

1. Find the infrared camera. It is usually the node that offers a greyscale
   (`GREY`) format:

   ```
   v4l2-ctl --list-devices
   v4l2-ctl -d /dev/video2 --list-formats-ext
   ```

2. Point Howdy at it with a stable path and add your face:

   ```
   sudo howdy set device_path /dev/v4l/by-path/<your-ir-camera>
   sudo howdy add
   ```

   If Howdy reports that all frames are too dark, raise `dark_threshold`,
   for example `sudo howdy set dark_threshold 90`.

3. Add face authentication to the PAM services where you want it, as the
   first `auth` line (after `pam_selinux_permit.so` if present):

   ```
   auth        sufficient    pam_howdy.so
   ```

   For the GNOME login and lock screen, copy `/usr/lib/pam.d/gdm-password`
   to `/etc/pam.d/gdm-password` and edit the copy. Keep a root shell open
   while you edit and test from a new terminal, so a mistake cannot lock you
   out.

A recognised face is more convenient than a password, not more secure: a
similar-looking person or a good infrared photo may be enough. Logging in by
face does not unlock GNOME Keyring.

## When your face stops matching

Every check writes its best score to the journal, and the face is accepted
when the score is under the limit:

```
$ journalctl -t howdy
Match: best score 1.13, limit 3.00, 1 frames, 0 too dark
Timeout: best score 5.63, limit 3.00, 12 frames, 0 too dark
```

`Stopped` means that you entered the password first. If the score keeps
getting closer to the limit, add another face model.

## Packages

- `howdy`: the PAM module, command line tool and recognition scripts.
- `howdy-data`: dlib face models (CC0).
- `howdy-selinux`: lets the login and lock screen use the camera.
- `howdy-settings`: the Face Login window for GNOME.
- `python3-dlib`: dlib built without CUDA and GUI support.
