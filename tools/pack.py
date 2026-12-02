#!/usr/bin/env python3
"""Pack a Launcher app folder into the zip the Plugin Manager (and a person with a USB stick) installs.

    pack.py APPDIR --id ID --version VERSION [--out DIR]

APPDIR is the folder that holds launcher.json (checked with launcher_check first: errors stop the pack).
The zip holds Launchers/ID/... only, with scripts and ELF files marked executable (exFAT ignores it, ext4 needs it),
fixed timestamps and sorted names, so the same input gives the same bytes. Next to it: ID-VERSION.zip.sha256.
"""
import argparse
import hashlib
import os
import re
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import launcher_check  # noqa: E402

ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
VERSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._+-]{0,31}$")
STAMP = (2026, 1, 1, 0, 0, 0)
SKIP_DIRS = {"__pycache__", ".git"}


def files_of(folder):
    out = []
    for root, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for n in sorted(names):
            if n.startswith(".") or n.endswith((".pyc", "~")):
                continue
            full = os.path.join(root, n)
            if os.path.islink(full):
                raise ValueError(f"{os.path.relpath(full, folder)}: a symbolic link (not allowed in a package)")
            out.append(os.path.relpath(full, folder).replace(os.sep, "/"))
    return sorted(out)


def executable(path):
    with open(path, "rb") as f:
        head = f.read(4)
    return head[:4] == b"\x7fELF" or head[:2] == b"#!" or path.endswith(".sh")


def pack(appdir, app_id, version, out):
    if not ID_RE.match(app_id):
        raise ValueError(f"id {app_id!r}: lower-case letters, digits, . _ - only, starting with a letter or digit")
    if not VERSION_RE.match(version):
        raise ValueError(f"version {version!r}: letters, digits, . _ + - only")
    rep = launcher_check.check(appdir)
    if rep.errors:
        raise ValueError("launcher_check: " + "; ".join(e["text"] for e in rep.errors))
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"{app_id}-{version}.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files_of(appdir):
            full = os.path.join(appdir, rel)
            info = zipfile.ZipInfo(f"Launchers/{app_id}/{rel}", STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o100755 if executable(full) else 0o100644) << 16
            with open(full, "rb") as f:
                z.writestr(info, f.read())
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    with open(path + ".sha256", "w") as f:
        f.write(f"{digest}  {os.path.basename(path)}\n")
    return path, digest, rep.warnings


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("appdir")
    ap.add_argument("--id", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", default="dist")
    a = ap.parse_args(argv)
    try:
        path, digest, warnings = pack(a.appdir, a.id, a.version, a.out)
    except (ValueError, OSError) as e:
        print(f"pack: {e}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"warning [{w['code']}] {w['text']}")
    print(f"{path}\nsha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
