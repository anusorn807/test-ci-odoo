#!/usr/bin/env python3
"""Every Odoo module touched by a PR must raise 'version' in its manifest.

Usage: check_manifest_version.py <base-ref> <head-ref>

- Changed files are taken from <base>...<head> (since the merge-base).
- Each file is mapped to the nearest parent dir holding __manifest__.py
  (or __openerp__.py) at <head>.
- The head version must be strictly greater than the version on <base>
  (the target branch tip). New modules only need a valid version.

Env: ODOO_SERIES (e.g. "14.0": short versions get it prefixed, as Odoo does,
     and every version must start with it), IGNORE_GLOBS ("*.md,*.rst").
"""
import ast
import fnmatch
import os
import re
import subprocess
import sys
from pathlib import PurePosixPath

MANIFESTS = ("__manifest__.py", "__openerp__.py")
SERIES = os.environ.get("ODOO_SERIES", "").strip()
IGNORE = [g.strip() for g in os.environ.get("IGNORE_GLOBS", "").split(",") if g.strip()]
VERSION_RE = re.compile(r"^\d+(\.\d+)*$")


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def exists(ref, path):
    return subprocess.run(["git", "cat-file", "-e", f"{ref}:{path}"],
                          capture_output=True).returncode == 0


def find_manifest(ref, path, cache):
    """Nearest manifest above `path` at `ref`, or None."""
    for d in PurePosixPath(path).parents:
        key = str(d)
        if key not in cache:
            prefix = "" if key == "." else key + "/"
            cache[key] = next((prefix + m for m in MANIFESTS if exists(ref, prefix + m)), None)
        if cache[key]:
            return cache[key]
    return None


def read_version(ref, manifest):
    data = ast.literal_eval(git("show", f"{ref}:{manifest}"))
    return data.get("version")


def normalize(v):
    v = str(v).strip()
    if SERIES and len(v.split(".")) <= 3 and not v.startswith(SERIES + "."):
        v = f"{SERIES}.{v}"  # Odoo prefixes short versions with the series
    return v


def as_tuple(v):
    return tuple(int(p) for p in v.split("."))


def main(base, head):
    errors = []
    err = lambda f, msg: errors.append(f"::error file={f},title=Manifest version::{msg}")

    changed = git("diff", "--name-only", "--no-renames", f"{base}...{head}").split()
    cache, modules = {}, {}
    for f in changed:
        if any(fnmatch.fnmatch(PurePosixPath(f).name, g) for g in IGNORE):
            continue
        manifest = find_manifest(head, f, cache)
        if manifest:  # None = not inside a module, or module deleted in head
            modules.setdefault(manifest, []).append(f)

    if not modules:
        print("No Odoo module changed in this PR")
        return 0

    for manifest, files in sorted(modules.items()):
        module = str(PurePosixPath(manifest).parent)
        try:
            new_raw = read_version(head, manifest)
        except (ValueError, SyntaxError) as e:
            err(manifest, f"cannot read manifest: {e}")
            continue
        if not new_raw:
            err(manifest, f"{module}: no 'version' key in manifest")
            continue
        new = normalize(new_raw)
        if not VERSION_RE.match(new):
            err(manifest, f"{module}: invalid version '{new_raw}' (expected e.g. {SERIES or '19.0'}.1.0.0)")
            continue
        if SERIES and not new.startswith(SERIES + "."):
            err(manifest, f"{module}: version '{new_raw}' must start with {SERIES}.")
            continue

        old = None
        if exists(base, manifest):
            try:
                old_raw = read_version(base, manifest)
                old = normalize(old_raw) if old_raw else None
            except (ValueError, SyntaxError):
                old = None
        if old is None or not VERSION_RE.match(old):
            print(f"OK  {module}: new module / no previous version -> {new}")
            continue
        if as_tuple(new) <= as_tuple(old):
            err(manifest, f"{module}: {len(files)} file(s) changed but version was not raised "
                          f"(base {old} -> PR {new}). Bump 'version' above {old}.")
        else:
            print(f"OK  {module}: {old} -> {new}")

    for e in errors:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
