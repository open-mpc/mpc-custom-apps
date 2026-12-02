"""Offline tests for tools/pack.py."""
import hashlib
import os
import shutil
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import pack  # noqa: E402

FIX = os.path.join(HERE, "fixtures", "melodee")


class Pack(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)

    def build(self, src=FIX, name="melodee", version="1.0.0", out=None):
        return pack.pack(src, name, version, out or os.path.join(self.d, "out"))

    def test_layout_modes_and_sha(self):
        path, digest, warnings = self.build()
        self.assertEqual(os.path.basename(path), "melodee-1.0.0.zip")
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            self.assertEqual(sorted(names), ["Launchers/melodee/button.png", "Launchers/melodee/launcher.json", "Launchers/melodee/start.sh"])
            modes = {i.filename: i.external_attr >> 16 for i in z.infolist()}
        self.assertEqual(modes["Launchers/melodee/start.sh"] & 0o777, 0o755)
        self.assertEqual(modes["Launchers/melodee/launcher.json"] & 0o777, 0o644)
        with open(path, "rb") as f:
            self.assertEqual(digest, hashlib.sha256(f.read()).hexdigest())
        with open(path + ".sha256") as f:
            self.assertEqual(f.read(), f"{digest}  melodee-1.0.0.zip\n")
        self.assertEqual(warnings, [])

    def test_same_input_same_bytes(self):
        a = self.build(out=os.path.join(self.d, "a"))[1]
        b = self.build(out=os.path.join(self.d, "b"))[1]
        self.assertEqual(a, b)

    def test_invalid_app_is_not_packed(self):
        bad = os.path.join(self.d, "bad")
        os.makedirs(bad)
        with open(os.path.join(bad, "launcher.json"), "w") as f:
            f.write('{"name": "T", "file32": "start.sh"}')
        with self.assertRaisesRegex(ValueError, "launcher_check"):
            self.build(src=bad)
        self.assertFalse(os.path.exists(os.path.join(self.d, "out", "melodee-1.0.0.zip")))

    def test_bad_id_and_version(self):
        for bad in ("Melodee", "../x", "a b", ""):
            with self.assertRaises(ValueError):
                self.build(name=bad)
        with self.assertRaises(ValueError):
            self.build(version="1 0")

    def test_symlink_refused_and_junk_skipped(self):
        src = os.path.join(self.d, "app")
        shutil.copytree(FIX, src)
        open(os.path.join(src, ".DS_Store"), "w").close()
        os.makedirs(os.path.join(src, "__pycache__"))
        open(os.path.join(src, "__pycache__", "x.pyc"), "w").close()
        _, _, _ = self.build(src=src)
        with zipfile.ZipFile(os.path.join(self.d, "out", "melodee-1.0.0.zip")) as z:
            self.assertEqual(len(z.namelist()), 3)
        os.symlink("/etc/passwd", os.path.join(src, "link"))
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            self.build(src=src)

    def test_cli(self):
        self.assertEqual(pack.main([FIX, "--id", "melodee", "--version", "1.0.0", "--out", os.path.join(self.d, "o")]), 0)
        self.assertEqual(pack.main([FIX, "--id", "Bad Id", "--version", "1", "--out", os.path.join(self.d, "o")]), 1)


if __name__ == "__main__":
    unittest.main()
