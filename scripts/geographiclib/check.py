# /// script
# requires-python = ">=3.11"
# ///
"""Geodessa against GeographicLib's own C++, as a differential check.

    uv run scripts/geographiclib/check.py [--seed N] [--no-build]

Fetches the C++ files it needs from GeographicLib's repository at a
pinned commit (MIT; each file keeps its license header, and the
license itself is fetched beside them), builds them with driver.cpp
into a small program that answers one query per line, builds
Geodessa's Python with `temper build -b py` (or `$TEMPER`), and runs
fuzz.py, which compares the two on random and edge-case inputs:
transverse Mercator on three ellipsoids, polar stereographic, UTM and
UPS both ways with their limits, and MGRS both ways. It prints the
largest differences and every mismatch, for a person to read. Expect
differences of about 10⁻¹⁴ relative and a few nanometers, and two
known kinds of mismatch: `utmUpsToMgrs` for southern northings of
exactly 10,000 km (band N, deliberately; see src/mgrs.temper.md), and
transverse Mercator raising `OverflowError` where GeographicLib gives
infinities or NaN (Temper's Python translation of `sinh`, `cosh`, and
`exp`; see src/transverse-mercator.temper.md).

A manual check, not part of CI: it needs the network (GitHub), a C++
compiler (`$CXX`, or g++), and a minute or two. Everything it fetches
or builds goes in scripts/geographiclib/build/, which git ignores, so
nothing of GeographicLib's is vendored here; later runs reuse it.
"""

import argparse
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
BUILD = HERE / "build"

# GeographicLib's main branch on 2026-12-30.
COMMIT = "0291773a4a3257279f50babbcbf9e7a74fdd52bd"
RAW = f"https://raw.githubusercontent.com/geographiclib/geographiclib/{COMMIT}/"
CLASSES = [
    "DMS", "EllipticFunction", "MGRS", "Math", "PolarStereographic",
    "TransverseMercator", "TransverseMercatorExact", "UTMUPS", "Utility",
]
HEADERS = [f"include/GeographicLib/{c}.hpp" for c in CLASSES + ["Constants"]]
SOURCES = [f"src/{c}.cpp" for c in CLASSES]

# What CMake would write from Config.h.in, for this build.
CONFIG = f"""\
#define GEOGRAPHICLIB_VERSION_STRING "main-{COMMIT[:7]}"
#define GEOGRAPHICLIB_VERSION_MAJOR 2
#define GEOGRAPHICLIB_VERSION_MINOR 7
#define GEOGRAPHICLIB_VERSION_PATCH 0
#define GEOGRAPHICLIB_DATA "/nonexistent"
#define GEOGRAPHICLIB_HAVE_LONG_DOUBLE 1
#define GEOGRAPHICLIB_WORDS_BIGENDIAN 0
#define GEOGRAPHICLIB_PRECISION 2
#define GEOGRAPHICLIB_SHARED_LIB 0
"""


def fetch(source: Path) -> None:
    """GeographicLib's files at the pinned commit, each once."""
    for path in ["LICENSE.txt"] + HEADERS + SOURCES:
        target = source / path
        if target.exists():
            continue
        with urllib.request.urlopen(RAW + path, timeout=60) as response:
            data = response.read()
        head = data[:2000].decode("utf-8", "replace")
        if path == "LICENSE.txt":
            ok = "The MIT License" in head
        else:
            ok = re.search(r"MIT/X11\s+License", head) is not None
        if not ok:
            sys.exit(f"{path}: no MIT license header, so not using it")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        print(f"fetched {path}", file=sys.stderr)


def build_driver(source: Path) -> Path:
    config = BUILD / "config" / "GeographicLib" / "Config.h"
    config.parent.mkdir(parents=True, exist_ok=True)
    if not config.exists() or config.read_text() != CONFIG:
        config.write_text(CONFIG)
    driver = BUILD / f"gldrv-{COMMIT[:7]}"
    inputs = [HERE / "driver.cpp", config] + [source / p for p in HEADERS + SOURCES]
    if driver.exists() and driver.stat().st_mtime >= max(p.stat().st_mtime for p in inputs):
        return driver
    cxx = os.environ.get("CXX", "g++")
    command = [cxx, "-O2", "-std=c++17", f"-I{BUILD / 'config'}", f"-I{source / 'include'}",
               str(HERE / "driver.cpp"), *(str(source / p) for p in SOURCES), "-o", str(driver)]
    print("building the driver", file=sys.stderr)
    subprocess.run(command, check=True)
    return driver


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=1, help="the inputs' random seed (default 1)")
    parser.add_argument("--no-build", action="store_true", help="use temper.out/py as it is")
    options = parser.parse_args()
    source = BUILD / f"geographiclib-{COMMIT[:7]}"
    fetch(source)
    driver = build_driver(source)
    if not options.no_build:
        subprocess.run([os.environ.get("TEMPER", "temper"), "build", "-b", "py"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, str(HERE / "fuzz.py"), str(ROOT / "temper.out"), str(driver), str(options.seed)],
                   check=True)


if __name__ == "__main__":
    main()
