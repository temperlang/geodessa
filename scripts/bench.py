# /// script
# requires-python = ">=3.11"
# ///
"""Geodesic inverse problems per second, in every language.

    uv run scripts/bench.py [--rounds N] [--no-build] [LANGUAGE ...]

Builds each bench/<language>/ worker optimized (C++ Release, C# Release,
Rust --release; Java, JavaScript, Lua, and Python as they run), against
the libraries `temper build` wrote to temper.out/, writes the inputs to
bench/build/inputs.txt, and runs every worker once a round, so slow
moments spread over all. Each worker times every library it has on the
same inputs, back to back, and prints its checksum (the sum of the
distances), which must agree. Prints a Markdown table: each library's
median rate over all samples of all rounds, and the lowest and highest
round's median. See bench/README.md.
"""

import argparse
import math
import os
import random
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "bench"
INPUTS = BENCH / "build" / "inputs.txt"
OUT = ROOT / "temper.out"
PROBLEMS = 1000


def java_build():
    sources = [str(p) for lib in ("temper-core", "std", "geodessa") for p in (OUT / "java" / lib / "src/main/java").rglob("*.java")]
    listing = BENCH / "build" / "java-sources.txt"
    listing.write_text("\n".join(sources + [str(BENCH / "java" / "Bench.java")]) + "\n")
    return [["javac", "-nowarn", "-encoding", "UTF-8", "-d", str(BENCH / "build" / "java"), f"@{listing}"]]


def python_env():
    py = OUT / "py"
    return {"PYTHONPATH": os.pathsep.join(str(py / lib) for lib in ("geodessa", "temper-core", "std"))}


LANGUAGES = {
    "cpp": {
        "build": lambda: [
            ["cmake", "-B", "build", "-DCMAKE_BUILD_TYPE=Release"],
            ["cmake", "--build", "build", "--target", "bench", "-j", "2"],
        ],
        "run": ["./build/bench"],
    },
    "csharp": {
        "build": lambda: [
            ["dotnet", "build", "-c", "Release", "-v", "q", "--nologo", "-nodeReuse:false", "-p:UseSharedCompilation=false"],
        ],
        "run": ["dotnet", "bin/Release/net6.0/Bench.dll"],
    },
    "java": {"build": java_build, "run": ["java", "-cp", str(BENCH / "build" / "java"), "Bench"]},
    "js": {"build": lambda: [["npm", "ci", "--no-audit", "--no-fund"]], "run": ["node", "--preserve-symlinks", "bench.mjs"]},
    "lua": {"build": lambda: [], "run": [os.environ.get("LUA", "lua"), "bench.lua"]},
    # The same worker under LuaJIT, as $LUAJIT or luajit on the path.
    "luajit": {"dir": "lua", "build": lambda: [], "run": [os.environ.get("LUAJIT", "luajit"), "bench.lua"]},
    "py": {"build": lambda: [], "run": ["uv", "run", "--project", str(ROOT), "python", "bench.py"], "env": python_env},
    "rust": {"build": lambda: [["cargo", "build", "-q", "--release"]], "run": ["./target/release/bench"]},
}


def write_inputs():
    """Point pairs uniform on the sphere, the same on every run."""
    rng = random.Random(20261223)
    lines = []
    for _ in range(PROBLEMS):
        p = []
        for _ in range(2):
            p += [math.degrees(math.asin(2 * rng.random() - 1)), 360 * rng.random() - 180]
        lines.append(" ".join(repr(x) for x in p))
    INPUTS.parent.mkdir(parents=True, exist_ok=True)
    INPUTS.write_text("\n".join(lines) + "\n")


def directory(language):
    return BENCH / LANGUAGES[language].get("dir", language)


def environment(language):
    env = dict(os.environ)
    env.update(LANGUAGES[language].get("env", dict)())
    env.setdefault("DOTNET_CLI_TELEMETRY_OPTOUT", "1")
    return env


def run(language, sample_seconds, samples):
    config = LANGUAGES[language]
    args = config["run"] + [str(INPUTS), str(sample_seconds), str(samples)]
    result = subprocess.run(args, cwd=directory(language), capture_output=True, text=True, env=environment(language), timeout=600)
    if result.returncode != 0:
        sys.exit(f"{language} failed:\n{result.stderr}")
    rows = []
    for line in result.stdout.strip().splitlines():
        name, checksum, rates = line.split("\t")
        rows.append((name, float(checksum), [float(r) for r in rates.split(",")]))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("languages", nargs="*", default=list(LANGUAGES))
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--sample-seconds", type=float, default=0.5)
    parser.add_argument("--no-build", action="store_true")
    options = parser.parse_args()
    write_inputs()
    if not options.no_build:
        for language in options.languages:
            for args in LANGUAGES[language]["build"]():
                result = subprocess.run(args, cwd=directory(language), capture_output=True, text=True, env=environment(language))
                if result.returncode != 0:
                    sys.exit(f"{language} build failed: {' '.join(args)}\n{result.stdout}\n{result.stderr}")
        if "csharp" in options.languages:
            subprocess.run(["dotnet", "build-server", "shutdown"], capture_output=True)
    # (language, library) -> per-round lists of rates.
    results = {}
    checksums = {}
    for round in range(options.rounds):
        for language in options.languages:
            for name, checksum, rates in run(language, options.sample_seconds, options.samples):
                results.setdefault((language, name), []).append(rates)
                checksums[(language, name)] = checksum
            print(f"round {round + 1}: {language} done", file=sys.stderr, flush=True)
    reference = next(iter(checksums.values()))
    for key, checksum in checksums.items():
        if abs(checksum - reference) > 1e-6 * abs(reference):
            sys.exit(f"{key} checksum {checksum} differs from {reference}")
    print("| Language | Library | Inverse problems/s | Range of rounds |")
    print("|---|---|---:|---:|")
    for (language, name), rounds in results.items():
        median = statistics.median(r for rates in rounds for r in rates)
        medians = [statistics.median(rates) for rates in rounds]
        print(f"| {language} | {name} | {median:,.0f} | {min(medians):,.0f}–{max(medians):,.0f} |")


if __name__ == "__main__":
    main()
