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
sudo dnf install howdy
```

The package installs Howdy but does not enable it in PAM.

## Set up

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

## Packages

- `howdy`: the PAM module, command line tool and recognition scripts.
- `howdy-data`: dlib face models (CC0).
- `howdy-selinux`: lets the login and lock screen use the camera.
- `python3-dlib`: dlib built without CUDA and GUI support.
