# Demos

## Tour

`tour/` has the same small program in each supported language: `geo`,
a command that measures the Earth. Given two points as coordinate
strings (decimal degrees, degrees and minutes, or degrees, minutes, and
seconds, with hemisphere letters or signs), it prints the geodesic
between them on WGS84, the rhumb line, and the great circle on a sphere
of the same mean radius, with how far the sphere is off. Given `--area`
and three or more points, it prints the polygon's area and perimeter,
its edges geodesics. Given `--geojson`, GeoJSON text (a feature
collection), and a point, it prints the collection's bounding box,
across the antimeridian when that's narrower, and where the point is in
each feature's polygon or multipolygon, or a GeoJSON mistake and where
it is. Given `--simplify`, a tolerance in meters, and GeoJSON, it
prints the GeoJSON simplified, positions dropped within the tolerance
of the geodesics that replace them; given `--clip`, a box's south-west
and north-east corners, and GeoJSON, the part of it in the box, its
edges straight, as GeoJSON's are. A coordinate string it can't read
goes to standard error, with where the mistake is, and exit status 2.

`run.py` runs each one with the command lines in its `CASES` and
compares the transcript with `tour/expected.txt`, so the tours double
as a cross-language test of parsing, geodesics, rhumb lines, polygons,
GeoJSON, simplification, clipping, and coordinate formatting. The site (`site/`) shows the tours' snippets
in every language, and checks its own JavaScript against the same
transcript.

First build the libraries from the repo's top, with
[Temper](https://temperlang.dev/):

    temper build -b cpp -b csharp -b java -b js -b lua -b py -b rust

Each tour uses the generated library in `temper.out/` by relative path,
beside Temper's runtime and std. Build and run one from its directory:

| Language | In `tour/…` | Commands |
|---|---|---|
| C++ | `cpp` | `cmake -B build && cmake --build build --target tour && ./build/tour '40.6 -73.8' '49.01666667 2.55'` |
| C# | `csharp` | `dotnet run -- '40.6 -73.8' '49.01666667 2.55'` |
| Java | `java` | `./gradlew installDist && build/install/tour/bin/tour '40.6 -73.8' '49.01666667 2.55'` |
| JavaScript | `js` | `npm ci && node --preserve-symlinks tour.js '40.6 -73.8' '49.01666667 2.55'` |
| Lua | `lua` | `lua -l paths tour.lua '40.6 -73.8' '49.01666667 2.55'` |
| Python | `py` | `uv run tour.py '40.6 -73.8' '49.01666667 2.55'` |
| Rust | `rust` | `cargo run -- '40.6 -73.8' '49.01666667 2.55'` |

Or run them all and compare each with `expected.txt`:

    uv run demos/run.py [LANGUAGE ...]

CI does the same for each backend, after its tests. After changing a
tour's output on purpose, `uv run demos/run.py --write py` rewrites
`expected.txt` from one language; then check the rest match it.

Numbers are formatted by each language's own fixed-point formatting
(printf, `toFixed`, `ToString("F3")`, and so on), rounded from the
exact binary value; Java's uses `BigDecimal` for that, since
`String.format` rounds from the shortest decimal instead. Java's
Gradle build compiles the generated sources along with the tour, so the
generated Maven project needn't be installed first. JavaScript's
`--preserve-symlinks` lets the generated packages, which `npm ci` links
into the tour's `node_modules`, find each other there.
