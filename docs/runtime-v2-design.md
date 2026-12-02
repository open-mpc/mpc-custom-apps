# mpc-launch v2: design note (Phase 3, 2026-12-03)

**PRIVATE until Akai publishes MPC 3.11.** Starting point: `launcher/device/mpc-launch` (161 lines, in daily use on 3.10.1 and
from the three tiles on 3.11). Target: the runtime contract in `spec/launcher-app.md` section 5.

## What v1 already does (kept)
- Self-test before MPC stops; MPC never touched if it fails.
- The app runs in its **own unit** (`systemd-run --unit=mpc-launcher-app`), with `ExecStartPre=systemctl stop acvs` (clean stop) and
  `ExecStopPost=systemctl start acvs`, so MPC returns on any exit. So the tile hand-off (contract 1) already holds: a tile's
  `start.sh` calls `mpc-launch start APP N`, which returns once the unit is up, and the app's unit is not the tile's.
- Remote add-in preloaded; private folders (`BIND`); time limit; `stop`, `status`, `list`; log in `/run/mpc-launcher/app.log`.

## Gaps against the contract
| # | Contract | v1 | Change | How to test |
| --- | --- | --- | --- | --- |
| 1 | check `Enhancements.Launchers` before stopping MPC (2) | none | read `MPC.settings`; if off, print why and exit non-zero, MPC untouched | offline with a fixture settings file; device |
| 2 | no stop in MPC's first seconds (3) | none | refuse until MPC has been up N s (measure N; plan 10.4/10.5: 0-10 s restarts were fine on the device, 3 s tripped the emulator) | emulator scenario; device with the user's go |
| 3 | display released before MPC starts (5) | relies on the unit's order | add `ExecStopPost` ahead of the start that waits until no process holds `/dev/dri/card0` (bounded, 5 s), logs who holds it | device: app that forks a helper holding DRM |
| 4 | the tile returns promptly, shows a result (1) | `start` returns after `systemd-run`; a failed self-test prints to a tile nobody sees | write the last result to `/run/mpc-launcher/last`; a failed start leaves a line the next app or the Manager can show | offline |
| 5 | one app at a time, refuse a second press | checks `is-active` | keep; also refuse while MPC is in its start-up window (2) | offline |
| 6 | handshake in the runtime (4) | each app does it (sample-base `live3`) | keep in sample-base for now; document in the contract; revisit a shared helper after Phase 4 | covered by the app |
| 7 | EXIT convention (6) | per app (MAIN in sample-base apps) | write it in the contract; the template and the Plugin Manager viewer follow it | per app |
| 8 | structured log | text log | add a one-line JSON event per start, stop, failure to `/run/mpc-launcher/events` | offline |
| 9 | package validation | none | `install.sh` and the Manager run `tools/launcher_check.py` on a package before installing | offline |

## Status 2026-12-03
Gaps 1, 2, 3, 4, 5, 8 are in `launcher/device/mpc-launch` with 17 offline tests (`tests/test_mpc_launch.py`, stubs for
`systemctl`, `systemd-run`, `sleep`; the ExecStopPost line is parsed by `systemd-analyze verify`; a test runs the stop command
with the helper missing and failing and checks MPC's start still happens). Gap 9 moves to Phase 4 (`pack.py`). Gaps 6 and 7 are
documentation. **Not yet run on a device**: the first real run is S1 below. The one new thing on the restore path is the
ExecStopPost command (`sh -c '[ -f ...mpc-launch ] && sh ...mpc-launch after; systemctl start STOCK'`); the start is after a `;`.

## Offline work first (no device needed)
1. Make the script testable: a `MPC_LAUNCH_DRY=1` mode that prints the `systemd-run` command and the checks instead of running them;
   `shellcheck`; tests that feed fixture `app.conf`, `MPC.settings` and uptime values.
2. Gaps 1, 4, 5, 8, 9 are pure shell and fixtures.

## Device sessions (need the user present; MPC stops)
- S1: gaps 2 and 3, with a time limit and the user watching: 20 start/exit cycles per app (Melodee, Plugin Manager viewer, the template),
  one forced app crash, one `mpc-launch stop`, one `systemctl stop mpc-launcher-app`. Pass: MPC back every time, no recovery dialog,
  `Enhancements.*` unchanged, no `ABRT` in `journalctl -u acvs`.
- S2: the Plugin Manager's real APPLY from its tile (fix from 2026-12-02 not yet exercised).
- S3: Shift on the large pages in Melodee (hand test, build c6731b18).

## Not in v2
- 32-bit devices (`file32`, other panels): after launch.
- The picker (`menu`, `session`): keep for ssh use; on 3.11 each app has its own tile.
- Engine DJ: its own repo; its tile uses its own scope script.

## Order
1. Offline: dry mode, tests, gaps 1/4/5/8/9. 2. Device S1-S3 in one window. 3. Fix what S1 shows. 4. Phase 4 (install without ssh).
