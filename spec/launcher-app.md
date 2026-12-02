# Launcher app specification, v0 (draft 2026-12-03)

**PRIVATE until Akai publishes MPC 3.11.** Derived from the confidential 3.11 preview and from measurements on a Live III
running 3.11.0.12. Nothing here may go public, or into a public repo, PR or catalog, before that.

Tags: **[measured]** seen on the device; **[ours]** a rule we add; **[assumed]** not measured yet (listed in section 7).
Check a folder with `tools/launcher_check.py`; its tests are `tests/test_launcher_check.py`.

## 1. What a Launcher app is

A folder on the internal drive or any attached drive, `<drive>/Launchers/<id>/`. When the **Launchers** enhancement is on,
MPC lists every such folder as a tile on page 3 of the Mode menu (the three dots), with the tile's picture and label.
Opening that page rescans, so a new folder shows without restarting MPC. [measured]

Two kinds of app, by what the program does when pressed:

| Kind | What it does | Example |
| --- | --- | --- |
| **Takeover** | stops MPC, owns the screen, touch, sound and panel, gives MPC back when it ends | Melodee, the Plugin Manager viewer |
| **Background** | starts a service and returns; MPC keeps running | (none yet) |

## 2. Folder layout

```
Launchers/<id>/
  launcher.json     required
  button.png        the tile picture (70x70 or 96x96 both show correctly)
  start.sh          or a static binary; the file launcher.json names
  ...               anything else the app needs (its own files only)
```

`<id>` is only a folder name: the label comes from `"name"`. [measured] Use lower-case, no spaces for new apps [ours]
(spaces work, the existing tiles have them).

## 3. launcher.json

```json
{ "name": "Melodee", "file32": "start.sh", "file64": "start.sh" }
```

| Key | Rule |
| --- | --- |
| `name` | Required, non-empty string. The tile label (shown upper-case). Without it no tile appears. [measured] |
| `file64` | Required on 64-bit devices (Live III). The program to run, a path inside the folder. `file32` alone gives no tile there. [measured] |
| `file32` | The same for 32-bit devices (Gen1, Force). The key name is [assumed]. Give both until it is measured. [ours] |
| other keys | Ignored. The guesses `file`, `exec`, `script` gave no tile. `macos-*`, `windows-*` are for the desktop build. [measured] |

Not found: an argument list, a per-launcher architecture list, an icon key (the picture is always `button.png`).

Program paths stay inside the folder: no absolute path, no `..`. [ours]

## 4. What a press does [measured]

```
systemd-run --collect --property=WorkingDirectory=<folder> --setenv=AZ0X_SCRIPT_SRCDIR=<folder> <file>
```

- A `.sh` file runs as `/bin/sh "<file>"`. Any other file is executed directly (a `#!` script and a static aarch64 ELF both worked).
- As root, no arguments, working directory the app folder, no display variables.
- In its **own transient unit** (`run-<id>.service` in `system.slice`), so it is outside MPC's cgroup and survives an MPC restart.
- MPC keeps running: same pid before and after, no confirmation dialog, and MPC returns to the screen it was on.
- The unit's processes die when the script exits (default `KillMode`). A tile that starts the app as a child and returns kills it.
- The screen is **not shared**: MPC holds `/dev/dri/card0` and all four input devices. A takeover app must stop MPC first.
- exFAT: every file shows as executable and nothing can be marked otherwise; on ext4 the installer sets the exec bit.

## 5. The runtime contract (takeover apps) [ours, draft]

1. **Hand off.** `start.sh` starts the app in a separate unit (`mpc-launch start APP SECONDS`, or `systemd-run --unit=...`) and
   returns or waits. It never starts the app as a child and ends.
2. **Check before stopping MPC:** a self-test that needs no hardware; `Enhancements.Launchers` is on; free space and the app's own folders are there.
3. **Stop MPC cleanly** with `systemctl stop acvs`, never `kill -9`. A crash makes MPC's recovery switch the enhancements off,
   and the tiles vanish. [seen in the emulator on 3.11, not yet forced on hardware]
4. **Own the hardware** by the device profile: the Live III's screen is DRM `/dev/dri/card0`, connector DSI-1, portrait 800x1280
   (landscape `(x, y)` drawn at `(y, 1279 - x)`); touch is the ILI210x evdev, found by name; sound is ALSA card `III`; the panel is the
   Public and Private raw MIDI ports, with the **handshake before the start-up** (docs/lessons.md section 4).
5. **Give the display back before MPC starts.** Starting MPC while the app still holds DRM makes MPC abort at display start (three
   aborts in a row, observed 2026-12-02). The unit's order guarantees it; the app must not hold the display past its own exit.
6. **Leave on request:** MAIN on the Live III (it stands in for a wheel push), a touch corner, SIGTERM, and a time limit if one was given.
7. **Restore always:** the unit's post-stop starts `acvs`, whatever the app did. The app never has to.
8. **Keep user data out of the app folder**, so an update replaces the folder and loses nothing.
9. **Carry the remote add-in** (screen, touch and buttons over a local port) so the app can be driven from a computer.

## 6. Trust and safety [ours]

A Launcher runs as root with the device's own rights; MPC says so itself on its Enhancements page. Apps listed by the Plugin
Manager are reviewed, pinned by hash, never updated silently, and labelled "stops MPC, runs as root, save first". An app can only
be installed after an opt-in in SETTINGS.

## 7. Open questions (for Akai; not yet asked)

1. Is the 32-bit key `file32`? Icon size limits? An argument list or a per-launcher architecture list?
2. Does a clean stop of MPC at any time count as clean? How long after MPC's start is a stop treated as a crash?
3. Will recovery leave External Plugin Support and Launchers alone when the crash was in a plug-in?
4. Will launchers ever get a drawing surface inside MPC?
5. May third-party takeover apps be listed, and what may be said publicly about Launchers and the recovery?

## 8. Changes

- v0 (2026-12-03): measured on the Live III, MPC 3.11.0.12 (preview build). Re-measure on the public build before release.
