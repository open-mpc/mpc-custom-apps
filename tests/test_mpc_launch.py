"""Offline tests for launcher/device/mpc-launch (v2 checks): systemctl, systemd-run and sleep are stubs that log their calls."""
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "launcher", "device", "mpc-launch")
SH = shutil.which("dash") or shutil.which("sh")

SYSTEMCTL = r'''#!/bin/sh
echo "systemctl $*" >> "$STUB_LOG"
case "$1" in
is-active)
    case "$3" in
    mpc-launcher-app) exit ${STUB_UNIT_ACTIVE:-1} ;;
    *) exit ${STUB_STOCK_ACTIVE:-1} ;;
    esac ;;
show) echo "ActiveEnterTimestampMonotonic=${STUB_TS:-0}" ;;
esac
exit 0
'''
SYSTEMD_RUN = '#!/bin/sh\nfor a in "$@"; do echo "run $a" >> "$STUB_LOG"; done\nexit 0\n'
SLEEP = '#!/bin/sh\necho "sleep $*" >> "$STUB_LOG"\nexit 0\n'
APP = '#!/bin/sh\nexit ${STUB_SELF_TEST:-0}\n'
CONF = 'TITLE="Demo"\nEXEC=bin/demo\nARGS="--seconds @SECONDS@"\nSELF_TEST="--self-test x"\n'


def write(path, text, mode=0o755):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        d = self.d
        for name, text in (("systemctl", SYSTEMCTL), ("systemd-run", SYSTEMD_RUN), ("sleep", SLEEP)):
            write(f"{d}/bin/{name}", text)
        write(f"{d}/root/apps/demo/app.conf", CONF, 0o644)
        write(f"{d}/root/apps/demo/bin/demo", APP)
        os.makedirs(f"{d}/run")
        self.log = f"{d}/log"
        open(self.log, "w").close()
        self.env = dict(
            PATH=f"{d}/bin:/usr/bin:/bin", STUB_LOG=self.log,
            MPC_LAUNCH_ROOT=f"{d}/root", MPC_LAUNCH_RUN=f"{d}/run", MPC_LAUNCH_MODEL="MPC Live III",
            MPC_LAUNCH_SETTINGS=f"{d}/settings", MPC_LAUNCH_DRI_CLIENTS=f"{d}/clients", MPC_LAUNCH_UPTIME=f"{d}/uptime",
        )
        write(f"{d}/uptime", "5000.00 9000.00\n", 0o644)

    def run_launch(self, *args, **env):
        e = dict(self.env, **{k: str(v) for k, v in env.items()})
        return subprocess.run([SH, SCRIPT, *args], env=e, capture_output=True, text=True, timeout=30)

    def calls(self):
        with open(self.log) as f:
            return f.read().splitlines()

    def events(self):
        p = f"{self.d}/run/events"
        if not os.path.exists(p):
            return []
        with open(p) as f:
            return f.read().splitlines()

    def settings(self, launchers):
        write(f"{self.d}/settings", f'<PROPERTIES>\n  <VALUE name="Enhancements.Launchers" val="{launchers}"/>\n</PROPERTIES>\n', 0o644)

    def clients(self, *rows):
        write(f"{self.d}/clients", "command  tgid dev master a uid magic\n" + "".join(f"{r}\n" for r in rows), 0o644)

    def started(self):
        return any(c.startswith("run ") for c in self.calls())


class Start(Base):
    def test_happy_path(self):
        r = self.run_launch("start", "demo", "60")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        calls = "\n".join(self.calls())
        self.assertIn("run --property=ExecStartPre=/bin/systemctl stop acvs.service", calls)
        self.assertIn("mpc-launch after", calls)
        self.assertIn("/bin/systemctl start acvs.service", calls)  # the unit's last command is MPC's start
        self.assertIn("run --seconds\nrun 60", calls)
        self.assertTrue(self.events()[0].startswith('{"t":') and '"event":"start"' in self.events()[0])

    def test_stop_post_starts_mpc_even_if_the_helper_fails(self):
        self.run_launch("start", "demo")
        line = next(c for c in self.calls() if "ExecStopPost" in c)
        self.assertRegex(line, r"mpc-launch after; /bin/systemctl start acvs.service'")  # ';' not '&&' before the start

    def test_the_stop_command_still_starts_mpc_when_the_helper_is_gone_or_fails(self):
        self.run_launch("start", "demo")
        line = next(c for c in self.calls() if "ExecStopPost" in c).split("ExecStopPost=", 1)[1]
        script = line.split("-c '", 1)[1].rsplit("'", 1)[0].replace("/bin/systemctl", f"{self.d}/bin/systemctl")  # the stub, never the host's
        for helper in (None, "#!/bin/sh\nexit 7\n"):  # missing, then failing
            open(self.log, "w").close()
            root = f"{self.d}/root"
            if helper is None:
                shutil.rmtree(f"{self.d}/root", ignore_errors=True)
            else:
                write(f"{root}/mpc-launch", helper)
            subprocess.run([SH, "-c", script], env=self.env, capture_output=True, timeout=10)
            self.assertIn("systemctl start acvs.service", self.calls())

    def test_launchers_off_warns_but_starts(self):
        self.settings(0)
        r = self.run_launch("start", "demo")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Launchers is off", r.stdout)
        self.assertTrue(self.started())

    def test_launchers_off_refuses_when_required(self):
        self.settings(0)
        r = self.run_launch("start", "demo", MPC_LAUNCH_REQUIRE_LAUNCHERS=1)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(self.started())
        self.assertTrue(any('"event":"refused"' in e for e in self.events()))

    def test_launchers_on_or_missing_is_quiet(self):
        for state in (1, None):
            if state is not None:
                self.settings(state)
            r = self.run_launch("start", "demo")
            self.assertNotIn("Launchers", r.stdout)
            self.assertTrue(self.started())

    def test_second_press_is_refused(self):
        r = self.run_launch("start", "demo", STUB_UNIT_ACTIVE=0)
        self.assertEqual(r.returncode, 1)
        self.assertIn("already running", r.stdout)
        self.assertFalse(self.started())
        self.assertTrue(any("already running" in e for e in self.events()))

    def test_failed_self_test_leaves_mpc_alone(self):
        r = self.run_launch("start", "demo", STUB_SELF_TEST=3)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(self.started())
        self.assertFalse(any("stop acvs" in c for c in self.calls()))
        self.assertTrue(any("self-test" in e for e in self.events()))

    def test_unknown_app(self):
        self.assertEqual(self.run_launch("start", "nope").returncode, 1)
        self.assertFalse(self.started())


class Settle(Base):
    def sleeps(self):
        return [c for c in self.calls() if c.startswith("sleep")]

    def test_waits_out_a_young_mpc(self):
        # MPC became active 3 s before "now" (uptime 5000 s): ts is in microseconds since boot
        self.run_launch("start", "demo", STUB_STOCK_ACTIVE=0, STUB_TS=(5000 - 3) * 1000000)
        self.assertEqual(self.sleeps(), ["sleep 7"])

    def test_no_wait_for_an_old_mpc(self):
        self.run_launch("start", "demo", STUB_STOCK_ACTIVE=0, STUB_TS=(5000 - 60) * 1000000)
        self.assertEqual(self.sleeps(), [])

    def test_no_wait_when_mpc_is_not_running_or_unknown(self):
        self.run_launch("start", "demo", STUB_STOCK_ACTIVE=1, STUB_TS=(5000 - 1) * 1000000)
        self.run_launch("start", "demo", STUB_STOCK_ACTIVE=0, STUB_TS=0)
        self.assertEqual(self.sleeps(), [])


class After(Base):
    def sleeps(self):
        return [c for c in self.calls() if c.startswith("sleep")]

    def test_display_free(self):
        self.clients("az0x-splash 191 0 n y 0 0", "MPC 400 0 n y 0 0")
        r = self.run_launch("after", SERVICE_RESULT="success", EXIT_STATUS="0")
        self.assertEqual((r.returncode, self.sleeps()), (0, []))
        self.assertTrue(any('"event":"stop"' in e and "success" in e for e in self.events()))

    def test_waits_for_a_master_then_gives_up_and_says_so(self):
        self.clients("melodee 777 0 y y 0 0")
        r = self.run_launch("after", MPC_LAUNCH_DISPLAY_WAIT=3)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(len(self.sleeps()), 3)
        self.assertIn("melodee(777)", r.stdout)
        self.assertTrue(any("display still held" in e for e in self.events()))

    def test_no_debugfs_is_fine(self):
        r = self.run_launch("after")
        self.assertEqual((r.returncode, self.sleeps()), (0, []))

    def test_after_does_not_start_mpc_itself(self):
        self.run_launch("after")
        self.assertFalse(any("systemctl start" in c for c in self.calls()))  # the unit's own last command does


@unittest.skipUnless(shutil.which("systemd-analyze"), "systemd-analyze not installed")
class UnitQuoting(Base):
    def test_exec_stop_post_parses_in_systemd(self):
        self.run_launch("start", "demo")
        value = next(c for c in self.calls() if "ExecStopPost" in c).split("ExecStopPost=", 1)[1]
        unit = f"{self.d}/probe.service"
        with open(unit, "w") as f:
            f.write(f"[Service]\nExecStart=/bin/true\nExecStopPost={value}\n")
        r = subprocess.run(["systemd-analyze", "verify", "--man=no", unit], capture_output=True, text=True)
        self.assertNotIn("ExecStopPost", r.stderr + r.stdout, r.stderr + r.stdout)
        self.assertNotIn("Invalid", r.stderr + r.stdout)


if __name__ == "__main__":
    unittest.main()
