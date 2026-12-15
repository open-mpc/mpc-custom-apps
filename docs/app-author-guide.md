# Writing a takeover launcher for an MPC (author guide, draft)

This guide is for someone who wants their own full-screen program (a groovebox, a tool, a
different OS-like experience) to start from a tile in the MPC's Mode menu and give the MPC back when it ends. It collects what the
other docs say in the order you need it. Facts are for the **MPC Live III**; other devices are untested.

Related: [spec/takeover-launchers.md](../spec/takeover-launchers.md) (what we add to Akai's format), [docs/lessons.md](lessons.md) (what went wrong for us),
[surface/live3.md](../surface/live3.md) (panel messages), [docs/recovery.md](recovery.md), [launcher/README.md](../launcher/README.md).

## 1. What you are building

A takeover launcher (Akai's format: see [mpc-sdk](https://github.com/inmusic-software/mpc-sdk/tree/980ef41d3d19547b367a73c7c39dd8f3e40522c0/features/code/launchers)): you press a tile, `mpc-launch` stops the MPC program, your program owns the screen, touch, sound card and pads, and
when it ends (you leave it, it crashes, a time limit runs out) the MPC program starts again. Nothing in MPC is changed. The tile is
three small files; the program is yours.

You can write the program in anything that runs on 64-bit Linux ARM: C, C++ (JUCE), Rust, Go. It needs no MPC libraries.

## 2. The five-minute route (what exists today)

1. **Build a program** that draws a frame and leaves on SIGTERM. Start from `template/` (MIT, plain C, DRM only): `./build.sh` makes
   `bin/hello` for 64-bit ARM in Docker.
2. **Give it a tile folder** (see [spec](../spec/takeover-launchers.md) section 2):
   ```
   hello/
     launcher.json   {"name": "Hello", "file32": "start.sh", "file64": "start.sh"}
     button.png      70x70 or 96x96
     start.sh        #!/bin/sh   exec /data/mpc-launcher/mpc-launch start hello 0
   ```
3. **Check it:** `python3 tools/launcher_check.py hello/` (errors stop; warnings are advice).
4. **Install the program** with the launcher: `launcher/install.sh root@HOST hello bin/hello` (ssh; copies it to
   `/data/mpc-launcher/apps/hello` beside an `app.conf`, stops nothing). Copy the tile folder to the drive's `Launchers/` folder
   (`/nvme/Launchers/hello`).
5. **Switch on Enhancements and Launchers** (Preferences > Enhancements), then open the mode menu and go to the page after the last mode page (page 3 on our Live III): the tile is there. Press it.

Installing from the Plugin Manager instead of ssh is planned (`tools/pack.py` already builds the zip); the app and the launcher
runtime are not yet carried inside the tile folder. See `docs/runtime-v2-design.md`.

Always start with a time limit while you test: `mpc-launch start hello 60` brings the MPC program back after a minute whatever your
program does.

## 3. What your program must do

The contract, in the order it bites ([spec](../spec/takeover-launchers.md) section 5 is the formal version):

- **A self-test.** `--self-test FILE` that needs no hardware (load what you load, render a little sound) and exits non-zero on failure.
  The launcher runs it while MPC is still up; a failure leaves MPC running.
- **Screen:** DRM `/dev/dri/card0`, connector DSI-1, a dumb buffer, 800x1280 portrait. Your landscape `(x, y)` is drawn at buffer
  `(y, 1279 - x)`. Send one dirty-rectangle call per frame with all the changed rectangles (each call is slow). Do not open `/dev/fb0`.
- **Touch:** the ILI210x evdev, found by name (its number changes). Raw 0..2047 on both axes: landscape X = (2047 - raw_y) * 1280 / 2048,
  Y = raw_x * 800 / 2048.
- **Sound:** ALSA card `III` (`hw:III`), 44,100 Hz, S32_LE, 30 outputs and 26 inputs; 128-frame periods ran without dropouts.
- **Pads and buttons:** raw MIDI on the Public port (and Private): pads channel 10 notes, buttons channel 1 notes, Q-Links CC 16-19,
  wheel CC 100. For lights and relative Q-Links you must do the **handshake** (section 4).
- **Leave:** on SIGTERM, on MAIN (the Live III's stand-in for pressing the wheel), and on a time limit if given.
- **Give the display back before you exit.** Close the DRM device and drop master; MPC aborts if it starts while you still hold it.
- **Do not stop or kill the MPC program yourself.** `mpc-launch` does it with `systemctl stop acvs`, and starts it again at the end.
  Killing it crashes it, and after a crash MPC's recovery switches enhancements off (your tile disappears).
- **Keep your data outside the app folder** (an update replaces the folder). `BIND` in `app.conf` can give you a private folder.

## 4. The panel handshake (do not skip)

With MPC stopped the panel is still bound to MPC's session. If you send its 725-byte start-up straight away, lights work but the
Q-Links send positions (0..127) instead of steps, and every turn looks like a jump. Send the heartbeat first, wait for the panel's
reply to say it has accepted you, then the start-up, then lights. Details and numbers: [lessons.md](lessons.md) section 4 and
[surface/live3.md](../surface/live3.md). If you use sample-base (below) it is done for you.

## 5. Choose a base

| | Your own (template) | sample-base `live3` |
| --- | --- | --- |
| Licence you must use | any (the template is MIT) | AGPL-3.0, so your app is AGPL |
| You get | DRM screen skeleton, life cycle | screen, touch, sound, pads, buttons, lights, step keys, Q-Links with the handshake, an `App` interface, a control socket, previews and tests |
| You write | everything else, including the handshake and lights | your app's `render()`, `draw()`, `surface()` hooks |

sample-base's own guide, `docs/APPS.md` in its repository, covers the `App` hooks and threads. Melodee (OpenMPC Groove) is an app
built that way.

## 6. Test like we do

- **Offline first.** Self-test, previews rendered to PNG, unit tests for your pure logic. Nothing here needs the device.
- **Then by hand, with a time limit.** One change, one hand test. Read logs; do not loop on screenshots. The device is someone's
  instrument: save and back up before a test that could change a project.
- **Remote add-in.** The launcher preloads it into your app, so screenshots, taps and button presses work from a computer over an ssh tunnel
  to port 6720, the same as when MPC runs. Remote button presses and injected knob turns prove your UI logic; they do not prove the
  hardware path.
- **Log the raw panel packets with their ports** where you can read them (a control socket command). It answers most "why is the knob
  wrong" questions in one look.
- **Compare with stock.** Capture what MPC itself sends and reads before you guess.
- **Check the checksum on the device** after every install.

## 7. Packaging

`python3 tools/pack.py hello/ --id hello --version 1.0.0` validates the tile folder and writes `dist/hello-1.0.0.zip` (a
`Launchers/hello/...` tree, scripts executable, same bytes for the same input) and its `.sha256`. Copy the contents to a drive, or hand
the zip to the Plugin Manager when apps are supported there.

## 8. Trust and safety

A Launcher runs as root with the device's own rights, and MPC says so itself. Be honest on your tile's description about what it does:
it stops the MPC program and uses the whole device; the person should save their project first. Do not touch MPC's files, other
people's projects or the card beyond your own folders. Never `kill -9` the MPC program.

## 9. Checklist before you share an app

- [ ] `launcher_check.py` passes with no errors, warnings read.
- [ ] Self-test passes offline; fails (non-zero) when something is missing.
- [ ] 20 start-and-leave cycles with a time limit, MPC back every time and no recovery dialog.
- [ ] A forced crash of your program (not of MPC): MPC returns.
- [ ] Panel handshake, then lights, then Q-Links read as steps; hand-tested slow, quick, both ways.
- [ ] The display is released before exit.
- [ ] User data outside the app folder; an update keeps it.
- [ ] Licence and credits in the folder; third-party headers kept.
