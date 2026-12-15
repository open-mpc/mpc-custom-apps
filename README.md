# MPC Custom Apps

> Akai publishes the Launchers format and SDK: [inmusic-software/mpc-sdk](https://github.com/inmusic-software/mpc-sdk/tree/980ef41d3d19547b367a73c7c39dd8f3e40522c0/features/code/launchers) (MPC 3.11+, beta enhancement). Start there. This repo covers what it does not: *takeover launchers* that stop MPC and own the whole device, safe recovery, and Live III hardware notes.

How to run your own full-screen software on an Akai MPC standalone device in place of the MPC app, and get the
device back afterwards.

It is not a firmware replacement. MPC OS (Linux) keeps running; one program owns the screen, pads and sound card
at a time, and this repo is about swapping that program safely. Built and tested on the **MPC Live III, MPC OS
3.10.1, Developer Mode** only; launcher tiles were first measured on a 3.11.0.12 preview build (not yet re-measured on the public 3.11 release). Other devices are in the launcher's table but untested.

> Status: draft. It needs root SSH and stops the MPC app. Use at your own risk, and read
> [docs/recovery.md](docs/recovery.md) first.

## Contents

| Path | What |
| --- | --- |
| [docs/how-it-works.md](docs/how-it-works.md) | The hardware seen from Linux: stopping MPC, screen, touch, sound, pads, remote control |
| [docs/app-structure.md](docs/app-structure.md) | What an app must do, the folder layout, and the `app.conf` |
| [docs/recovery.md](docs/recovery.md) | If an app hangs or MPC does not come back |
| [spec/takeover-launchers.md](spec/takeover-launchers.md) | **Draft**: what we add to Akai's Launchers docs: takeover launchers, our measurements vs theirs, the runtime contract |
| [tools/launcher_check.py](tools/launcher_check.py) | Checks a Launcher folder against the spec (`tests/test_launcher_check.py`) |
| [docs/app-author-guide.md](docs/app-author-guide.md) | **Draft**: writing a takeover launcher, from template to tile to pack |
| [docs/lessons.md](docs/lessons.md) | **Start here for a new alternate OS**: what we learned, bring-up order, the panel handshake, a checklist |
| [docs/findings.md](docs/findings.md) | Phase 0 results, measured on the device |
| [surface/live3.md](surface/live3.md) | Live III pad, button and light messages (reference) |
| [launcher/](launcher/) | `mpc-launch`: runs an app, always restores MPC, carries the remote add-in |
| [probe/](probe/) | The probe and light-check scripts used to learn all of the above |
| [template/](template/) | The minimum an app needs (notes now, code later) |
| [examples/melodee-groove/](examples/melodee-groove/) | Worked example: OpenMPC Groove, a large-screen Melodee |

## Quick start

```sh
cd launcher
./install.sh root@HOST                   # launcher + remote add-in (stops nothing)
./install.sh root@HOST starter path/to/app-binary
ssh root@HOST /data/mpc-launcher/mpc-launch start starter 120   # back to MPC within 2 minutes
```

## Licence

MIT, except where a folder says otherwise. Apps linked from `examples/` have their own licences (Melodee is AGPL).
