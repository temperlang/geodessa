"""Times geodesic inverse problems in Python: Geodessa, and
GeographicLib's own Python (geographiclib) with every output, as
Geodessa computes, and with its default outputs. Run by
scripts/bench.py, with Temper's Python output on PYTHONPATH; see
../README.md.

    python bench.py INPUTS SAMPLE_SECONDS SAMPLES
"""

import sys
import time

from geodessa import wgs84
from geographiclib.geodesic import Geodesic


def main():
    inputs, sample_seconds, samples = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
    with open(inputs) as f:
        problems = [tuple(float(x) for x in line.split()) for line in f if line.strip()]
    geodessa = wgs84.geodesic()
    glib = Geodesic.WGS84
    libraries = [
        ("geodessa", lambda p: geodessa.inverse(*p).s12),
        ("geographiclib (all outputs)", lambda p: glib.Inverse(*p, Geodesic.ALL)["s12"]),
        ("geographiclib (default outputs)", lambda p: glib.Inverse(*p)["s12"]),
    ]

    def run_pass(run):
        total = 0.0
        for p in problems:
            total += run(p)
        return total

    def sample(run, seconds):
        start = time.perf_counter()
        n = 0
        while True:
            run_pass(run)
            n += len(problems)
            elapsed = time.perf_counter() - start
            if elapsed >= seconds:
                return n / elapsed

    for name, run in libraries:
        checksum = run_pass(run)
        rates = [sample(run, sample_seconds) for _ in range(samples)]
        print(f"{name}\t{checksum!r}\t{','.join(f'{r:.1f}' for r in rates)}", flush=True)


main()
