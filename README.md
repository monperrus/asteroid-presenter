# asteroid-presenter: an AsteroidOS watch as a slide clicker

<img src="doc/presenter.svg" width="720" alt="Press the watch's upper button: the laptop gets Page Down over Bluetooth LE and the slide moves on">

Open **Presenter** on the watch, run `presenter-remote` on the laptop, and:

- upper button, or a tap on the right half: next slide (`Page_Down`);
- lower button, or a tap on the left half: previous slide (`Page_Up`).

The keys go to the laptop's focused window, so LibreOffice Impress, PDF
viewers, Google Slides and reveal.js all follow, as with a clicker. The watch
display stays on while the app is open; brightness is left as set.

Written for and tested on a Huawei Watch 2 (`sawfish`) running AsteroidOS
nightly, with a Linux laptop on X11.

## How it works

No new BLE service on the watch. The app (`presenter.qml`) calls `Next` /
`Previous` on `asteroid-btsyncd`'s MPRIS player
(`org.mpris.MediaPlayer2.asteroid-btsyncd`, session bus). btsyncd then notifies
its media-command characteristic `00007005-0000-0000-0000-00a57e401d05` with
`01` (next) or `00` (previous) to every bonded central subscribed to it.
`presenter-remote` is one such central: it holds the link through
[asteroid-ble-shell](https://github.com/monperrus/asteroid-ble-shell)'s
`client/ble_link.py` (a git submodule here), turns the bytes into keys with
`xdotool`, ignores the other media commands and reconnects when the link drops.

A phone subscribed to the same characteristic (an AsteroidOS companion app)
gets the same commands, so a slide press also skips its music.

## Use

The laptop must be paired and bonded with the watch (the characteristic needs
an authenticated, encrypted link), and the watch's Bluetooth must be on (quick
panel). The app's bottom line says "Bluetooth is off" or "No laptop connected"
until the link is up.

```sh
git clone --recurse-submodules https://github.com/monperrus/asteroid-presenter
cd asteroid-presenter
uv run --no-project --with bleak ./presenter-remote AA:BB:CC:DD:EE:FF        # silent; the address is remembered
uv run --no-project --with bleak ./presenter-remote -v     # the remembered watch, one line per press, with the window it went to
uv run --no-project --with bleak ./presenter-remote --dry-run -v   # no key sent
```

It needs Python with `bleak`, `xdotool` and an X11 session. The link comes up
when `presenter-remote` runs, not when the watch's Bluetooth is switched on.
`--adapter hci1` picks an adapter; without it the watch is looked up on
whichever adapter BlueZ knows it (a reset USB adapter can come back as `hci1`).

If the slides don't move, run with `-v`: each line names the window that got
the key. An annotation tool's toolbar holding the focus is a typical culprit;
one click on the slides fixes it.

When a connection fails, `presenter-remote` samples the laptop adapter's
`PowerState` for 2 s and, even without `-v`, says once if the fault is on the
laptop: `adapter hci2 is off: bluetoothctl power on`, or `adapter hci2 is
power-cycling (...)`, naming any running `blueman-manager`. It says
`laptop adapter is on again` when that clears. A failure with a healthy
adapter (the watch's Bluetooth off, out of range) stays silent.

A power-cycling adapter (bluetoothd logging `btd_adv_monitor_power_down()
Unexpected NULL` twice a second, nothing can connect) was seen for three hours
with a `blueman-manager` window left open while the laptop's USB Bluetooth
adapter was reset and came back under a new name. Closing that window stopped
the cycling at once; a freshly started `blueman-manager` does not cycle the
adapter. Which blueman call did it is not known: blueman-manager sets
`Powered` only through blueman-applet (`SetBluetoothStatus`, which it also
calls when the applet reports a status change).

## Install on the watch

The app runs with `/usr/bin/qml` (package `qtdeclarative-tools`), no
cross-compiling. Over ssh as `ceres`:

```sh
W=ceres@watch   # your watch's ssh address
ssh $W 'mkdir -p ~/.local/share/qml-apps ~/.local/share/applications ~/.local/bin
  printf "%s\n" "#!/bin/sh" "export QT_QPA_PLATFORM=wayland" "exec /usr/bin/qml \"\$1\"" > ~/.local/bin/qml-run
  chmod 755 ~/.local/bin/qml-run'
scp presenter.qml $W:.local/share/qml-apps/presenter.qml
ssh $W 'printf "%s\n" "[Desktop Entry]" "Type=Application" "Categories=Applications;" \
  "Exec=/home/ceres/.local/bin/qml-run /home/ceres/.local/share/qml-apps/presenter.qml" \
  "Icon=ios-easel" "X-Asteroid-Center-Color=#1E2A3A" "X-Asteroid-Outer-Color=#05080D" \
  "Name=Presenter" > ~/.local/share/applications/presenter.desktop
  XDG_RUNTIME_DIR=/run/user/1000 systemctl --user restart asteroid-launcher'
```

The buttons reach the app only when mce does nothing with the power key while
the display is on (`mcetool` shows "Powerkey press from display on:" with no
action), as on the Huawei Watch 2. With the display off, the upper button
wakes it and the app doesn't get the key.

## Checks

- `python -m pytest test_presenter_remote.py` (with `bleak` installed): byte → key mapping, ignored
  commands, dry run, the adapter diagnosis.
- Key events written to the watch's button input devices with the app open →
  `Next`, `Next`, `Previous` on the session bus (`dbus-monitor`), counter
  "3 sent"; and `presenter-remote --dry-run -v` on the laptop printed `next`,
  `next`, `previous` in order.
- By hand, with a PDF in focus: 6 next and 3 previous presses, each logged as
  sent to the PDF's window, and the slides followed; after the watch's
  Bluetooth was switched off and on, the link came back by itself.

## License

MIT, see `LICENSE`. The `asteroid-ble-shell` submodule is GPL-3.0.
