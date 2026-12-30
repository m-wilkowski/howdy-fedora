%global models_commit fd81b6308a6a73d4ce08859eb2f4b628a21e27a2
%global models_url    https://github.com/davisking/dlib-models/raw/%{models_commit}
%global selinuxtype   targeted

Name:           howdy
Version:        3.0.2
Release:        13%{?dist}
Summary:        Face authentication with an infrared camera
# howdy: MIT; recorders/v4l2.py: GPL-2.0-or-later OR BSD-3-Clause
License:        MIT AND (GPL-2.0-or-later OR BSD-3-Clause)
URL:            https://github.com/boltgolt/howdy
Source0:        %{url}/archive/v%{version}/%{name}-%{version}.tar.gz
Source1:        %{models_url}/shape_predictor_5_face_landmarks.dat.bz2
Source2:        %{models_url}/dlib_face_recognition_resnet_model_v1.dat.bz2
Source3:        %{models_url}/mmod_human_face_detector.dat.bz2
Source4:        %{models_url}/LICENSE#/dlib-models-LICENSE
Source5:        helper.py
Source6:        session-locked
Source7:        io.github.m_wilkowski.HowdySettings.policy
Source8:        howdy-settings.py
Source9:        io.github.m_wilkowski.HowdySettings.desktop
Source10:       pl.po
Source11:       enroll.py
Source12:       presence.py
Source13:       howdy-presence.service
Source14:       io.github.m_wilkowski.HowdySettings.svg
Patch0:         howdy-log-score.patch

BuildRequires:  gcc-c++
BuildRequires:  meson
BuildRequires:  python3-devel
BuildRequires:  pam-devel
BuildRequires:  pkgconfig(INIReader)
BuildRequires:  pkgconfig(libevdev)
BuildRequires:  gettext
BuildRequires:  checkpolicy
BuildRequires:  selinux-policy-devel
BuildRequires:  desktop-file-utils
BuildRequires:  systemd-rpm-macros

Requires:       %{name}-data = %{version}-%{release}
Requires:       python3-dlib
Requires:       python3-numpy
Requires:       python3-opencv
Requires:       (%{name}-selinux = %{version}-%{release} if selinux-policy-%{selinuxtype})

%description
Howdy recognises your face with an infrared camera and lets you log in or
unlock the screen without typing a password. It is a PAM module, so it works
wherever PAM asks for a password. The package does not change the PAM
configuration: you choose where face authentication is used.

%package data
Summary:        dlib face models used by Howdy
License:        CC0-1.0
BuildArch:      noarch

%description data
Face detection, landmark and recognition models from the dlib-models project,
used by Howdy.

%package selinux
Summary:        SELinux policy module for Howdy
BuildArch:      noarch
Requires:       selinux-policy-%{selinuxtype}
Requires(post): selinux-policy-%{selinuxtype}

%description selinux
Lets the login and lock screen, which run in the xdm_t domain, use the
camera for face authentication.

%package settings
Summary:        Face login settings for GNOME
License:        MIT
BuildArch:      noarch
Requires:       %{name} = %{version}-%{release}
Requires:       polkit
Requires:       python3
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       python3-numpy

%description settings
The Face Login window for GNOME: turns face unlock on the lock screen on and
off, shows the infrared camera, adds and removes face models and tests
recognition, and can lock the screen when you walk away. Changes go through a polkit protected helper. Face authentication stays limited to the
lock screen: logging in after boot and sudo keep asking for the password.

%prep
%autosetup -p1
cp -p %{SOURCE1} %{SOURCE2} %{SOURCE3} .
bunzip2 *.dat.bz2
cp -p %{SOURCE4} .

%build
msgfmt -c -o howdy-settings.mo %{SOURCE10}
cd howdy
%meson \
    -Dpython_path=%{python3} \
    -Dinstall_selinux_module=true
%meson_build

%install
cd howdy
%meson_install
cd ..
install -p -m 0644 *.dat %{buildroot}%{_datadir}/dlib-data/
chmod 0644 %{buildroot}%{_datadir}/bash-completion/completions/howdy
rm %{buildroot}%{_datadir}/dlib-data/install.sh %{buildroot}%{_datadir}/dlib-data/Readme.md
install -d %{buildroot}%{_sysconfdir}/howdy/models
install -d %{buildroot}%{_datadir}/selinux/packages/%{selinuxtype}
bzip2 -c %{buildroot}%{_datadir}/selinux/packages/howdy.pp \
    > %{buildroot}%{_datadir}/selinux/packages/%{selinuxtype}/howdy.pp.bz2
rm %{buildroot}%{_datadir}/selinux/packages/howdy.pp
%py_byte_compile %{python3} %{buildroot}%{_libdir}/howdy
install -D -p -m 0755 %{SOURCE5} %{buildroot}%{_libexecdir}/howdy-settings/helper
install -D -p -m 0755 %{SOURCE6} %{buildroot}%{_libexecdir}/howdy-settings/session-locked
install -D -p -m 0755 %{SOURCE11} %{buildroot}%{_libexecdir}/howdy-settings/enroll
install -D -p -m 0755 %{SOURCE12} %{buildroot}%{_libexecdir}/howdy-settings/presence
install -D -p -m 0644 %{SOURCE13} %{buildroot}%{_userunitdir}/howdy-presence.service
install -D -p -m 0755 %{SOURCE8} %{buildroot}%{_bindir}/howdy-settings
install -D -p -m 0644 howdy-settings.mo %{buildroot}%{_datadir}/locale/pl/LC_MESSAGES/howdy-settings.mo
desktop-file-install --dir=%{buildroot}%{_datadir}/applications %{SOURCE9}
install -D -p -m 0644 %{SOURCE14} %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/io.github.m_wilkowski.HowdySettings.svg
install -D -p -m 0644 %{SOURCE7} %{buildroot}%{_datadir}/polkit-1/actions/io.github.m_wilkowski.HowdySettings.policy

%check
%{python3} -m py_compile %{buildroot}%{_libdir}/howdy/*.py
test -x %{buildroot}%{_bindir}/howdy

%post selinux
%selinux_modules_install -s %{selinuxtype} %{_datadir}/selinux/packages/%{selinuxtype}/howdy.pp.bz2

%postun selinux
if [ $1 -eq 0 ]; then
    %selinux_modules_uninstall -s %{selinuxtype} howdy
fi

%files
%license LICENSE
%doc README.md
%{_bindir}/howdy
%{_libdir}/security/pam_howdy.so
%{_libdir}/howdy/
%{_datadir}/howdy/
%{_datadir}/bash-completion/completions/howdy
%{_mandir}/man1/howdy.1*
%dir %{_sysconfdir}/howdy
%dir %{_sysconfdir}/howdy/models
%attr(0644,root,root) %config(noreplace) %{_sysconfdir}/howdy/config.ini

%files data
%license dlib-models-LICENSE
%{_datadir}/dlib-data/

%files selinux
%{_datadir}/selinux/packages/%{selinuxtype}/howdy.pp.bz2

%files settings
%{_bindir}/howdy-settings
%{_datadir}/applications/io.github.m_wilkowski.HowdySettings.desktop
%{_datadir}/icons/hicolor/scalable/apps/io.github.m_wilkowski.HowdySettings.svg
%{_datadir}/locale/pl/LC_MESSAGES/howdy-settings.mo
%{_libexecdir}/howdy-settings/
%{_datadir}/polkit-1/actions/io.github.m_wilkowski.HowdySettings.policy
%{_userunitdir}/howdy-presence.service

%changelog
* Wed Dec 30 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-13
- Log the best match score of every face check

* Tue Dec 08 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-12
- howdy-settings: camera preview pauses while the window is in the background, so the lock screen can use the camera

* Tue Dec 08 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-11
- howdy-settings: no journal error for the lock check at login

* Thu Dec 03 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-10
- howdy-settings: application icon

* Thu Dec 03 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-9
- howdy-settings: Lock When Away switch in the Face Login window, Polish translation

* Thu Dec 03 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-8
- howdy-settings: lock the screen when the owner's face leaves the camera

* Mon Nov 30 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-7
- howdy-settings: the recognition test shows the match score and the limit

* Mon Nov 30 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-6
- howdy-settings: notice and refresh when GDM updates its PAM file

* Mon Nov 30 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-5
- howdy-settings: face models from up to eight views recorded over eight seconds

* Mon Nov 30 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-4
- howdy-settings: Face Login window

* Mon Nov 30 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-3
- howdy-settings: polkit helper for face unlock on the lock screen

* Mon Nov 30 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-2
- Bash completion without the executable bit

* Mon Nov 30 2026 Michał Wilkowski <86675144+m-wilkowski@users.noreply.github.com> - 3.0.2-1
- First package
