# Benchmarks

Geodesic inverse problems per second (WGS84, distance, azimuths, and
every other output), from `uv run scripts/bench.py`; how it measures
is in [bench/README.md](../bench/README.md).

## Results

2026-12-23, Temper's compiler at 94e172d3e, two runs of three rounds
back to back. Each figure is a run's median over all samples; the
range is the lowest and highest round median over both runs.

| Language | Library | Inverse problems/s | Range of rounds |
|---|---|---:|---:|
| C++ (g++ Release) | Geodessa | 260,000–321,000 | 246,000–326,000 |
| C# (.NET 6, Release) | Geodessa | 90,000–107,000 | 75,000–114,000 |
| Java (OpenJDK 21) | Geodessa | 265,000–272,000 | 236,000–306,000 |
| JavaScript (Node.js 24) | Geodessa | 80,000–84,000 | 73,000–94,000 |
| JavaScript | geographiclib-geodesic 2.2.0, every output | 311,000–328,000 | 265,000–391,000 |
| JavaScript | geographiclib-geodesic, default outputs | 317,000–387,000 | 266,000–447,000 |
| Lua 5.4 | Geodessa | 4,300–4,700 | 3,300–4,900 |
| LuaJIT 2.1 | Geodessa | 25,000–28,000 | 24,000–32,000 |
| Python 3.12 | Geodessa | 3,100–3,200 | 2,800–3,400 |
| Python | geographiclib 2.1, every output | 8,400–9,000 | 7,800–9,400 |
| Python | geographiclib, default outputs | 9,700–10,200 | 8,900–11,200 |
| Rust (--release) | Geodessa | 96,000–104,000 | 88,000–106,000 |

Every library gives the same checksum, so the same distances to 10⁻⁶
relative.

## Output masks

Asking only for the outputs needed (`Geodesic.withOutputs`) saves what
the others cost. 2026-12-30, Python 3.12 and Node.js 24, each mode timed
in turn within one process, 0.3 s at a time, 8 to 10 rounds; medians
per second, with the full result's beside them:

| Language | Problem | Every output | Asked for | Speedup |
|---|---|---:|---:|---:|
| Python | inverse, distance and azimuths | 2,850 | 3,040–3,240 | about 10% |
| Python | inverse, distance alone | 2,850 | 3,100–3,410 | about 15% |
| Python | direct, the point alone | 8,000–8,600 | 10,700–12,300 | about 40% |
| JavaScript | inverse, distance and azimuths | 74,500 | 80,800 | about 8% |
| JavaScript | direct, the point alone | 148,000 | 193,000 | about 30% |

The inverse problem gains least: its Newton iterations need the
reduced length's series anyway, so a mask saves only the last of them
and the area, as in GeographicLib, whose own default outputs are
about 15% faster than all of them in Python. The direct problem and
lines skip those series from the start. Polygons ask for lengths and
areas only. The full result is as fast as before (back to back with
the previous commit, within the noise). `scripts/bench.py` now times
`geodessa (distance and azimuths)` too, in Python and JavaScript.

## What it means

- Against GeographicLib's own code in the same language, Geodessa is
  about a quarter of its speed in JavaScript and a third in Python.
  Where its time goes, by a JavaScript profile: Temper's checked list
  reads and float comparisons, and garbage from building the series
  coefficient lists afresh on each call, rather than the arithmetic.
  The plan's other speed item, fixed-size coefficient storage, targets
  that. Asking only for the outputs needed helps less: about 10% for
  inverse problems.
- C++ and Java are fastest; Rust and C# are about a third of them,
  which points at the generated code's allocation and reference
  counting more than the languages.
- These are optimized builds, not test builds; the earlier rough
  numbers through `temper test` (JavaScript 50,000, Java 100,000) were
  below these.

## Caveats

One shared laptop (Intel Core i7-1165G7, 8 threads, in a 6 GiB
container under WSL), with other work held off by a lock while timing
but the desktop still running: rounds vary by up to a third, so read
ratios of nearby rows, not single figures. Inputs are 1,000 random
pairs, so nearly antipodal and other slow cases are as rare as they
are on the sphere. GeographicLib's C++, C#, and Java aren't in the
table yet.
