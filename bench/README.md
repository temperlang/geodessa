# Benchmarks

Geodesic inverse problems per second, Geodessa in every language, and
against GeographicLib's own JavaScript and Python on the same inputs.
Results, and what they mean, are in
[docs/benchmarks.md](../docs/benchmarks.md).

| Language | Geodessa against | Worker |
|---|---|---|
| C++ | (Geodessa alone) | `cpp/`, CMake, Release |
| C# | (Geodessa alone) | `csharp/`, Release |
| Java | (Geodessa alone) | `java/`, plain `javac` |
| JavaScript | geographiclib-geodesic | `js/`, `package-lock.json` |
| Lua | (Geodessa alone) | `lua/`, on Lua 5.4 and LuaJIT |
| Python | geographiclib | `py/`, the repo's `pyproject.toml` and `uv.lock` |
| Rust | (Geodessa alone) | `rust/`, `--release`, `Cargo.lock` |

GeographicLib's C++, C#, and Java versions aren't packaged here yet, so
those languages time Geodessa alone for now.

## Running

Build the libraries, then run all languages or some:

    temper build -b cpp -b csharp -b java -b js -b lua -b py -b rust
    uv run scripts/bench.py [--rounds N] [LANGUAGE ...]

Languages are `cpp`, `csharp`, `java`, `js`, `lua`, `luajit`, `py`,
and `rust`; `LUA` and `LUAJIT` name the interpreters. `--no-build`
skips building the workers, and `--samples` and `--sample-seconds` set
each library's samples (5 of half a second by default).

## How

The inputs, written to `build/inputs.txt`, are 1,000 pairs of points
uniform on the sphere, from a fixed seed. Geodessa takes points as
`LatLon` objects, which callers already hold, so its workers make them
once, before timing. A worker,
`WORKER INPUTS SAMPLE_SECONDS SAMPLES`, runs each of its libraries on
all of them once for a checksum (the sum of the distances, which must
agree everywhere), warms up for a second where there's a JIT, then
times its samples: whole passes over the inputs until the sample's time
is up. It prints one line per library: its name, the checksum, and each
sample's rate.

Geodessa's `inverse` computes every output by default (distance, both
azimuths, the arc length, reduced length, geodesic scales, and area),
so GeographicLib runs with every output too (`Geodesic.ALL`), and
again with its default outputs (distance and azimuths), its usual
call; in Python and JavaScript, Geodessa runs that way too
(`withOutputs`).
