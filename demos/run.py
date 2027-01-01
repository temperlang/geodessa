# /// script
# requires-python = ">=3.11"
# ///
"""Runs Geodessa's tour in each language and checks the output matches.

Usage, from anywhere in the repo, after building the libraries:

    temper build -b cpp -b csharp -b java -b js -b lua -b py -b rust
    uv run demos/run.py [LANGUAGE ...]

Each `demos/tour/<language>/` builds with that language's usual tools,
as demos/README.md shows, into a program named `geo`. This builds it,
then runs it once for each command line in CASES, and writes a
transcript: each command line, what the program printed to standard
output and to standard error, and its exit status. Every language's
transcript must be exactly `demos/tour/expected.txt`. Exits non-zero on
any failure.
"""

import argparse
import difflib
import os
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOUR = ROOT / "demos" / "tour"

# Builds C#'s tour. No build servers, which would stay running after.
DOTNET_BUILD = ["dotnet", "build", "-v", "q", "--nologo", "-nodeReuse:false", "-p:UseSharedCompilation=false"]

# Node finds the generated packages' own imports beside them in the
# tour's node_modules, where `npm ci` links them, not where they are.
NODE = ["node", "--preserve-symlinks"]

# Per language, run in its directory: the commands that build the tour,
# and the command that runs it, to which each case's arguments are added.
LANGUAGES = {
    "cpp": (
        [
            ["cmake", "-B", "build", "-DCMAKE_BUILD_TYPE=Release"],
            ["cmake", "--build", "build", "--target", "tour", "-j", "2"],
        ],
        ["build/tour"],
    ),
    # Building first keeps compiler warnings out of the tour's output.
    "csharp": ([DOTNET_BUILD], ["dotnet", "run", "--no-build", "--"]),
    # installDist puts a launcher script in build/install, so each case
    # runs without Gradle.
    "java": ([["./gradlew", "-q", "--no-daemon", "installDist"]], ["build/install/tour/bin/tour"]),
    # ci, not install: it re-copies the generated library after a rebuild.
    "js": ([["npm", "ci", "--silent", "--no-audit", "--no-fund"]], [*NODE, "tour.js"]),
    "lua": ([], [os.environ.get("LUA", "lua"), "-l", "paths", "tour.lua"]),
    "py": ([["uv", "sync", "-q"]], ["uv", "run", "-q", "--no-sync", "tour.py"]),
    "rust": ([["cargo", "build", "-q", "--release"]], ["target/release/tour"]),
}

# The command lines the tour runs, as `geo` would be run from a shell.
CASES = [
    # New York JFK to Paris CDG.
    "geo '40.6 -73.8' '49.01666667 2.55'",
    # Wellington to Salamanca, nearly antipodal, where Vincenty's method
    # doesn't converge.
    "geo '41°19′S 174°49′E' '40°58′N 5°30′W'",
    # Pittsburgh, as degrees and minutes, to the Greenwich meridian.
    "geo 'N40 26.767 W79 58.933' '51.4778N 0.0015W'",
    # Along the equator, a quarter of the way round.
    "geo '0 0' '0 90'",
    # The Bermuda Triangle (Miami, San Juan, Bermuda), counterclockwise.
    "geo --area '25.774 -80.19' '18.466 -66.118' '32.321 -64.757'",
    # Around the North Pole, at 89°N.
    "geo --area '89 0' '89 90' '89 180' '89 270'",
    # GeoJSON: RFC 7946's shape cut at the antimeridian, a box around
    # Viti Levu, and Suva, with a point in the first.
    "geo --geojson '"
    '{"type":"FeatureCollection","features":['
    '{"type":"Feature","geometry":{"type":"MultiPolygon","coordinates":[[[[180,40],[180,50],[170,50],[170,40],[180,40]]],[[[-170,40],[-170,50],[-180,50],[-180,40],[-170,40]]]]},"properties":null},'
    '{"type":"Feature","geometry":{"type":"Polygon","coordinates":[[[177,-18.3],[178.7,-18.3],[178.7,-17.3],[177,-17.3],[177,-18.3]]]},"properties":null},'
    '{"type":"Feature","geometry":{"type":"Point","coordinates":[178.4,-18.1]},"properties":null}'
    "]}' '45 -175'",
    # Simplified within a kilometer along the ground: the wiggles of 111
    # and 222 m go, and the 22 km spike stays.
    "geo --simplify 1000 '"
    '{"type":"LineString","coordinates":[[0,0],[0.5,0.001],[1,0],[1.5,0.2],[2,0],[2.5,-0.002],[3,0]]}'
    "'",
    # Clipped to a box that cuts through the hole, which leaves a notch.
    "geo --clip '2 5' '8 15' '"
    '{"type":"Polygon","coordinates":[[[0,0],[10,0],[10,10],[0,10],[0,0]],[[4,4],[4,6],[6,6],[6,4],[4,4]]]}'
    "'",
    # Clipped to a box across the antimeridian, a line already cut there.
    "geo --clip '40 175' '50 -175' '"
    '{"type":"MultiLineString","coordinates":[[[170,45],[180,45]],[[-180,45],[-170,45]]]}'
    "'",
    # Mistakes.
    "geo '40.6 -73.8' '49.0 N 2.55 Q'",
    "geo '95 10' '0 0'",
    "geo '40.6 -73.8'",
    "geo --geojson '{\"type\":\"Point\",\"coordinates\":[0,95]}' '0 0'",
    "geo --simplify -5 '{\"type\":\"LineString\",\"coordinates\":[[0,0],[1,1]]}'",
    "geo --clip '10 0' '0 10' '{\"type\":\"Point\",\"coordinates\":[5,5]}'",
    "geo --simplify 10 '{\"type\":\"LineString\",\"coordinates\":[[0,0]]}'",
]


def run(args, dir):
    """Runs one command in `dir`, returning what it printed."""
    return subprocess.run(args, cwd=dir, capture_output=True, encoding="utf-8")


def build(language):
    for args in LANGUAGES[language][0]:
        result = run(args, TOUR / language)
        if result.returncode != 0:
            raise RuntimeError(f"{' '.join(args)} failed:\n{result.stderr}{result.stdout}")


def split(line):
    """A case's arguments after `geo`."""
    words = shlex.split(line)
    assert words[0] == "geo", line
    return words[1:]


def transcript(language):
    """Runs every case, returning the transcript."""
    dir = TOUR / language
    command = LANGUAGES[language][1]
    out = []
    for line in CASES:
        result = run([*command, *split(line)], dir)
        out.append(f"$ {line}\n")
        out.append(result.stdout)
        if result.stderr:
            out.append("(standard error)\n")
            out.append(result.stderr)
        out.append(f"(exit status {result.returncode})\n\n")
    return "".join(out).replace("\r\n", "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("languages", nargs="*", metavar="LANGUAGE", help=", ".join(LANGUAGES))
    parser.add_argument("--write", action="store_true", help="write the first language's transcript as expected.txt")
    options = parser.parse_args()
    languages = options.languages or list(LANGUAGES)
    unknown = set(languages) - set(LANGUAGES)
    if unknown:
        parser.error(f"unknown: {', '.join(sorted(unknown))}")
    failed = []
    for language in languages:
        try:
            build(language)
            actual = transcript(language)
            if options.write:
                (TOUR / "expected.txt").write_text(actual, encoding="utf-8")
                print(f"{language}: wrote expected.txt")
                options.write = False
                continue
            expected = (TOUR / "expected.txt").read_text(encoding="utf-8")
            if actual == expected:
                print(f"{language}: ok, {len(CASES)} command lines match")
                continue
            print(f"{language}: output differs")
            sys.stdout.writelines(
                difflib.unified_diff(
                    expected.splitlines(keepends=True), actual.splitlines(keepends=True), "expected.txt", language
                )
            )
        except (RuntimeError, OSError) as error:
            print(f"{language}: error\n{error}")
        failed.append(language)
    if failed:
        print(f"Failed: {' '.join(failed)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
