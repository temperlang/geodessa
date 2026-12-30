"""Times geodesic inverse problems in Python: Geodessa and
GeographicLib's own Python (geographiclib), each with every output and
with only the distance and azimuths (GeographicLib's default). Run by
scripts/bench.py, with Temper's Python output on PYTHONPATH; see
../README.md.

    python bench.py INPUTS SAMPLE_SECONDS SAMPLES
"""

import sys
import time

from geodessa import GeodesicOutputs, LatLon, wgs84
from geographiclib.geodesic import Geodesic


def main():
    inputs, sample_seconds, samples = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
    with open(inputs) as f:
        problems = [tuple(float(x) for x in line.split()) for line in f if line.strip()]
    # Geodessa takes points, which callers hold, so they're made once.
    points = [(LatLon(p[0], p[1]), LatLon(p[2], p[3])) for p in problems]
    geodessa = wgs84.geodesic()
    some = geodessa.with_outputs(GeodesicOutputs(distance=True, azimuths=True))
    glib = Geodesic.WGS84
    libraries = [
        ("geodessa", points, lambda p: geodessa.inverse(*p).s12),
        ("geodessa (distance and azimuths)", points, lambda p: some.inverse(*p).s12),
        ("geographiclib (all outputs)", problems, lambda p: glib.Inverse(*p, Geodesic.ALL)["s12"]),
        ("geographiclib (default outputs)", problems, lambda p: glib.Inverse(*p)["s12"]),
    ]

    def run_pass(inputs, run):
        total = 0.0
        for p in inputs:
            total += run(p)
        return total

    def sample(inputs, run, seconds):
        start = time.perf_counter()
        n = 0
        while True:
            run_pass(inputs, run)
            n += len(inputs)
            elapsed = time.perf_counter() - start
            if elapsed >= seconds:
                return n / elapsed

    for name, inputs, run in libraries:
        checksum = run_pass(inputs, run)
        rates = [sample(inputs, run, sample_seconds) for _ in range(samples)]
        print(f"{name}\t{checksum!r}\t{','.join(f'{r:.1f}' for r in rates)}", flush=True)


main()
