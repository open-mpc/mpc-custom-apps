"""Offline tests for tools/launcher_check.py: the real tiles pass, the known-bad ones (measured on the Live III, 3.11) fail."""
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import launcher_check as lc  # noqa: E402

FIX = os.path.join(HERE, "fixtures")


def png(w, h):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\x00\x00\x00" * w for _ in range(h))
    return lc.PNG_MAGIC + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


class Case(unittest.TestCase):
    def folder(self, config=None, files=None, icon=(70, 70), raw=None):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        if raw is not None:
            open(os.path.join(d, "launcher.json"), "w").write(raw)
        elif config is not None:
            json.dump(config, open(os.path.join(d, "launcher.json"), "w"))
        for name, content in (files if files is not None else {"start.sh": "#!/bin/sh\nexec /data/mpc-launcher/mpc-launch start x 0\n"}).items():
            open(os.path.join(d, name), "w").write(content)
        if icon:
            open(os.path.join(d, "button.png"), "wb").write(png(*icon))
        return d

    def codes(self, rep, kind="errors"):
        return {e["code"] for e in getattr(rep, kind)}

    def good(self, **extra):
        return dict({"name": "Test", "file32": "start.sh", "file64": "start.sh"}, **extra)


class RealTiles(Case):
    def test_real_tiles_pass(self):
        for tile in ("melodee", "plugin-manager"):
            rep = lc.check(os.path.join(FIX, tile))
            self.assertEqual(rep.errors, [], tile)
            self.assertEqual(rep.warnings, [], tile)


class KnownBad(Case):  # each was measured on the device to give no tile
    def test_file32_alone(self):
        rep = lc.check(self.folder({"name": "T", "file32": "start.sh"}))
        self.assertIn("arch-key", self.codes(rep))

    def test_name_missing(self):
        rep = lc.check(self.folder({"file64": "start.sh"}))
        self.assertIn("name", self.codes(rep))

    def test_empty_name(self):
        self.assertIn("name", self.codes(lc.check(self.folder({"name": " ", "file64": "start.sh"}))))

    def test_guessed_keys_do_nothing(self):
        for key in ("file", "exec", "script"):
            rep = lc.check(self.folder({"name": "T", key: "start.sh"}))
            self.assertIn("arch-key", self.codes(rep), key)
            self.assertIn("key-ignored", self.codes(rep, "warnings"), key)


class Structure(Case):
    def test_good_minimal(self):
        rep = lc.check(self.folder(self.good()))
        self.assertEqual((rep.errors, rep.warnings), ([], []))

    def test_file64_only_warns_for_32_bit(self):
        rep = lc.check(self.folder({"name": "T", "file64": "start.sh"}))
        self.assertEqual(rep.errors, [])
        self.assertIn("arch-32", self.codes(rep, "warnings"))

    def test_json_missing_and_invalid(self):
        self.assertIn("json-missing", self.codes(lc.check(self.folder(files={}))))
        self.assertIn("json-invalid", self.codes(lc.check(self.folder(raw="{nope"))))
        self.assertIn("json-shape", self.codes(lc.check(self.folder(raw="[1]"))))

    def test_not_a_folder(self):
        self.assertIn("folder", self.codes(lc.check("/no/such/folder")))

    def test_program_missing_and_path_escape(self):
        self.assertIn("program-missing", self.codes(lc.check(self.folder(self.good(file64="nope.sh")))))
        self.assertIn("program-path", self.codes(lc.check(self.folder(self.good(file64="../x.sh")))))
        self.assertIn("program-path", self.codes(lc.check(self.folder(self.good(file64="/bin/sh")))))

    def test_other_files_must_be_executable_kinds(self):
        d = self.folder(self.good(file64="app.bin", file32="app.bin"), files={"app.bin": "just text"})
        self.assertIn("program-kind", self.codes(lc.check(d)))
        d = self.folder(self.good(file64="app", file32="app"), files={"app": "#!/bin/sh\ntrue\n"})
        self.assertNotIn("program-kind", self.codes(lc.check(d)))

    def test_icon(self):
        self.assertIn("icon-missing", self.codes(lc.check(self.folder(self.good(), icon=None)), "warnings"))
        self.assertIn("icon-size", self.codes(lc.check(self.folder(self.good(), icon=(64, 32))), "warnings"))
        d = self.folder(self.good())
        open(os.path.join(d, "button.png"), "wb").write(b"GIF89a")
        self.assertIn("icon-png", self.codes(lc.check(d)))
        self.assertEqual(lc.check(self.folder(self.good(), icon=(96, 96))).warnings, [])


class Scripts(Case):
    def test_stop_without_own_unit(self):
        d = self.folder(self.good(), files={"start.sh": "#!/bin/sh\nsystemctl stop acvs\n/data/app/run\nsystemctl start acvs\n"})
        self.assertIn("tile-unit", self.codes(lc.check(d), "warnings"))

    def test_hand_off_is_fine(self):
        d = self.folder(self.good(), files={"start.sh": "#!/bin/sh\nexec systemd-run --unit=app systemctl stop acvs\n"})
        self.assertNotIn("tile-unit", self.codes(lc.check(d), "warnings"))

    def test_unclean_stop(self):
        d = self.folder(self.good(), files={"start.sh": "#!/bin/sh\nkill -9 $(pidof MPC)\n"})
        self.assertIn("unclean-stop", self.codes(lc.check(d), "warnings"))

    def test_desktop_and_unknown_keys(self):
        rep = lc.check(self.folder(self.good(**{"macos-x64": "a", "colour": "red"})))
        self.assertEqual(self.codes(rep, "warnings"), {"key-desktop", "key-unknown"})


class Cli(Case):
    def test_exit_codes(self):
        ok, bad = self.folder(self.good()), self.folder({"name": "T"})
        self.assertEqual(lc.main([ok]), 0)
        self.assertEqual(lc.main([bad]), 1)
        warn = self.folder({"name": "T", "file64": "start.sh"})
        self.assertEqual(lc.main([warn]), 0)
        self.assertEqual(lc.main([warn, "--strict"]), 1)


if __name__ == "__main__":
    unittest.main()
