# /// script
# requires-python = ">=3.11"
# ///
"""Builds Geodessa's site into `site/build/`.

    npm ci --prefix site
    temper build -b js
    uv run site/build.py
    python3 -m http.server --bind 127.0.0.1 -d site/build

The pages are static: everything on them is built in here, and their
small scripts only switch the language tabs and run the globe and the
simplifying and clipping demo. Type-checks
those scripts with TypeScript first (`--no-check` skips that, for a quick
look).

Nothing Geodessa gives on the pages is typed by hand. The build runs it,
or takes it from what CI checks:

- The globe runs Geodessa's JavaScript build in the page (`geo.js` for
  the numbers, `globe.js` to draw). The build runs the same `geo.js` in
  Node (`playground-node.mjs`) against the built `lib/`, for every command
  line in `demos/run.py`'s `CASES`, and fails unless what it prints is
  exactly that line's transcript in `demos/tour/expected.txt`, which CI
  checks every language's tour prints. The demo (`shapes.js`) simplifies
  and clips with `geo.js`'s own functions, which those lines check. The globe's examples are among
  those lines, and what it shows before any script runs is from that run.
- The tour's code is the `snippet:` parts of each language's tour in
  `demos/tour/`, and its output from `expected.txt`.
- The accuracy table is the README's, and the benchmarks page is
  `docs/benchmarks.md`'s table and notes.
- Coastlines are Natural Earth's (public domain), packed into
  `site/data/coastline-110m.json` by `scripts/coastlines.py`.

A snippet is the lines between a comment `snippet: NAME` and a comment
`end snippet`, each alone on its line, dedented. The build fails if one
is missing, or if a page has a slot left unfilled.
"""

import difflib
import gzip
import hashlib
import html
import importlib.util
import json
import re
import shlex
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
OUT = SITE / "build"
TOUR = ROOT / "demos" / "tour"
DATA = SITE / "data"
JS = ROOT / "temper.out" / "js"
REPO = "https://github.com/temperlang/geodessa"

# Each language's tour, in the site's (alphabetical) order: name, id, its
# folder in demos/tour/, the tour, its line comment, and the file naming
# the generated library as a dependency.
LANGUAGES = [
    ("C++", "cpp", "cpp", "tour.cpp", "//", "CMakeLists.txt"),
    ("C#", "cs", "csharp", "Program.cs", "//", "Tour.csproj"),
    ("Java", "java", "java", "src/main/java/Tour.java", "//", "build.gradle.kts"),
    ("JavaScript", "js", "js", "tour.js", "//", "package.json"),
    ("Lua", "lua", "lua", "tour.lua", "--", "paths.lua"),
    ("Python", "py", "py", "tour.py", "#", "pyproject.toml"),
    ("Rust", "rs", "rust", "src/main.rs", "//", "Cargo.toml"),
]
DEFAULT_LANGUAGE = "py"

# The tour's command lines the sections show, by snippet: the first of
# demos/run.py's CASES that starts so, or of each, for a tuple.
RUNS = {
    "inverse": "geo '40.6 -73.8' '49.01666667 2.55'",
    "parse": "geo '40.6 -73.8' '49.0 N 2.55 Q'",
    "area": "geo --area '25.774 -80.19' '18.466 -66.118' '32.321 -64.757'",
    # The tour's GeoJSON command line, found among its CASES in main().
    "geojson": "geo --geojson '{\"type\":\"FeatureCollection\"",
    "simplify": ("geo --simplify ", "geo --clip "),
}

# The globe's examples, each a tour command line the build checks: its
# label, and the line. The first of each kind is what the globe starts
# with: Wellington and Salamanca, nearly opposite each other, where the
# geodesic and the sphere's great circle part by about 1,600 km, so the
# difference shows (elsewhere they're a few km apart).
POINT_CHIPS = [
    ("Wellington to Salamanca, nearly opposite", "geo '41°19′S 174°49′E' '40°58′N 5°30′W'"),
    ("New York to Paris", "geo '40.6 -73.8' '49.01666667 2.55'"),
    ("Pittsburgh to Greenwich", "geo 'N40 26.767 W79 58.933' '51.4778N 0.0015W'"),
    ("A quarter of the equator", "geo '0 0' '0 90'"),
]
AREA_CHIPS = [
    ("The Bermuda Triangle", "geo --area '25.774 -80.19' '18.466 -66.118' '32.321 -64.757'"),
    ("Around the North Pole", "geo --area '89 0' '89 90' '89 180' '89 270'"),
]

# The library's entry points, by the import map's names, from which the
# build copies every module they import.
IMPORTS = {
    "geodessa": "geodessa/index.js",
    "@temperlang/core": "temper-core/index.js",
    "@temperlang/std/json": "std/json.js",
}
ENTRIES = ["geodessa"]

# The page's own scripts, copied as they are.
SCRIPTS = ["app.js", "globe.js", "geo.js", "shapes.js"]


def esc(text):
    return html.escape(text, quote=True)


def rel(path):
    return path.relative_to(ROOT).as_posix()


def snippets(path, comment):
    """Every snippet in a file, by name: each of its blocks, dedented,
    joined by a blank line, in order."""
    found = {}
    name = None
    block = []
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if text.startswith(f"{comment} snippet: "):
            if name is not None:
                raise SystemExit(f"{rel(path)}: snippet {text!r} starts inside snippet {name!r}.")
            name, block = text.removeprefix(f"{comment} snippet: "), []
        elif text == f"{comment} end snippet":
            if name is None:
                raise SystemExit(f"{rel(path)}: `{comment} end snippet` outside a snippet.")
            found.setdefault(name, []).append(textwrap.dedent("\n".join(block)).strip("\n"))
            name = None
        elif name is not None:
            block.append(line)
    if name is not None:
        raise SystemExit(f"{rel(path)}: snippet {name!r} has no `{comment} end snippet`.")
    return {name: re.sub(r"\n{3,}", "\n\n", "\n\n".join(blocks)) + "\n" for name, blocks in found.items()}


def snippet(path, name, comment):
    found = snippets(path, comment)
    if name not in found:
        raise SystemExit(f"{rel(path)} needs a `{comment} snippet: {name}` block.")
    return found[name]


# A small highlighter, after the one on Argmas's site, run here so the
# page needs no script for it.
KEYWORDS = set(
    (
        "and as auto bool break case catch class const continue def do double else elif end except export "
        "false final fn for foreach from function if import in include instanceof int let local match mut new None nil "
        "not null of or orelse panic private public return self static string struct switch then this throw true "
        "True False try type typename use using var void while Some Ok Err"
    ).split()
)


def highlight(source, comment):
    """Source as HTML, with comments, strings, numbers, keywords, and
    type-like names in spans."""
    comment_pattern = {"#": r"#[^\n]*", "--": r"--[^\n]*"}.get(comment, r"//[^\n]*|/\*[\s\S]*?\*/")
    token = re.compile(
        rf"({comment_pattern})|"
        r'("""[\s\S]*?"""|\$?"(?:[^"\\\n]|\\.)*"|f?\'(?:[^\'\\\n]|\\.)*\'|`(?:[^`\\]|\\.)*`)|'
        r"\b(\d+(?:\.\d+)?(?:e\d+)?)\b|([A-Za-z_]\w*)"
    )
    out = []
    last = 0
    for m in token.finditer(source):
        out.append(esc(source[last : m.start()]))
        text, is_comment, is_string, is_number, word = m[0], m[1], m[2], m[3], m[4]
        if is_comment:
            cls = "comment"
        elif is_string:
            cls = "string"
        elif is_number:
            cls = "number"
        elif word in KEYWORDS:
            cls = "keyword"
        elif re.match(r"[A-Z][a-z]", word):
            cls = "type"
        else:
            cls = None
        out.append(f'<span class="tok-{cls}">{esc(text)}</span>' if cls else esc(text))
        last = m.end()
    out.append(esc(source[last:]))
    return "".join(out)


def code_block(source, comment, label):
    return f'<pre class="source" tabindex="0" aria-label="{esc(label)}"><code>{highlight(source, comment)}</code></pre>'


def term(line, stdout="", stderr="", status=None):
    """A terminal: the command line, what it printed, standard error in its
    own color, and the exit status."""
    out = [f'<span class="cmd"><span class="prompt" aria-hidden="true">$ </span>{esc(line)}</span>\n']
    out.append(esc(stdout))
    if stderr:
        out.append(f'<span class="stderr">{esc(stderr)}</span>')
    if status is not None:
        out.append(f'<span class="status status-{"ok" if status == 0 else "err"}">exit status {status}</span>')
    return f'<pre class="term" tabindex="0" aria-label="What {esc(line)} prints">{"".join(out)}</pre>'


def tabs(group, labels):
    out = ['<div class="tabs" role="tablist" aria-label="Language">']
    for name, id in labels:
        on = id == DEFAULT_LANGUAGE
        out.append(
            f'<button type="button" role="tab" id="tab-{group}-{id}" data-lang="{id}" aria-controls="panel-{group}-{id}" '
            f'aria-selected="{str(on).lower()}" tabindex="{0 if on else -1}">{esc(name)}</button>'
        )
    out.append("</div>")
    return "".join(out)


def panel(group, id, body):
    hidden = "" if id == DEFAULT_LANGUAGE else " hidden"
    return f'<div class="lang-panel" role="tabpanel" id="panel-{group}-{id}" aria-labelledby="tab-{group}-{id}"{hidden}>{body}</div>'


def lang_code(name):
    """Tabs with each language's snippet `name`, from its tour."""
    out = [tabs(name, [(n, id) for n, id, *_ in LANGUAGES])]
    for lang, id, folder, tour, comment, _ in LANGUAGES:
        source = snippet(TOUR / folder / tour, name, comment)
        link = f'<a href="{REPO}/blob/main/demos/tour/{folder}/{tour}"><code>demos/tour/{folder}/{tour}</code></a>'
        out.append(panel(name, id, code_block(source, comment, f"{lang}, from the tour") + f'<p class="run">From {link}</p>'))
    return "".join(out)


# The tour's transcript, and the page's runs checked against it.


def tour_cases():
    spec = importlib.util.spec_from_file_location("tour_run", ROOT / "demos" / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CASES


def transcript_blocks():
    """expected.txt, by command line: what follows each `$ ` line, up to
    the next, without the blank line between."""
    blocks = {}
    line = None
    for text in (TOUR / "expected.txt").read_text(encoding="utf-8").splitlines(keepends=True):
        if text.startswith("$ "):
            line = text[2:].rstrip("\n")
            blocks[line] = ""
        elif line is not None:
            blocks[line] += text
    return {line: block.rstrip("\n") + "\n" for line, block in blocks.items()}


def args_of(line):
    words = shlex.split(line)
    assert words[0] == "geo", line
    return words[1:]


def run_page(cases):
    """Runs the built page's `geo` in Node, as the page does."""
    try:
        run = subprocess.run(
            ["node", str(SITE / "playground-node.mjs"), str(OUT)],
            input=json.dumps([args_of(line) for line in cases]),
            capture_output=True,
            encoding="utf-8",
        )
    except FileNotFoundError:
        raise SystemExit("The build needs Node (24 or later), to run the globe's code.")
    if run.returncode:
        raise SystemExit(f"The globe's code doesn't run as the page runs it:\n{run.stderr}")
    return json.loads(run.stdout)


def as_tour(found):
    """What the page's `geo` gave, written as run.py writes a transcript."""
    out = found["stdout"]
    if found["stderr"]:
        out += "(standard error)\n" + found["stderr"]
    return f"{out}(exit status {found['status']})\n"


def check_page(cases, found, blocks):
    """Fails unless each run, as the tour writes it, is what every
    language's tour prints."""
    for line, result in zip(cases, found, strict=True):
        expected, actual = blocks[line], as_tour(result)
        if actual != expected:
            diff = difflib.unified_diff(
                expected.splitlines(keepends=True), actual.splitlines(keepends=True), "expected.txt", "the page"
            )
            raise SystemExit(f"The page's geo gives otherwise for {line}:\n{''.join(diff)}")


def run_html(line, results):
    """A tour command line as a terminal, from the checked run."""
    found = results[line]
    return term(line, found["stdout"], found["stderr"], found["status"])


def chip_html(label, line, results, kind):
    if line not in results:
        raise SystemExit(f"The globe's example {line!r} isn't one of demos/run.py's CASES.")
    if results[line]["status"] != 0:
        raise SystemExit(f"The globe's example {line!r} fails in the tour.")
    args = args_of(line)
    if kind == "area":
        data = f'data-vertices="{esc("|".join(args[1:]))}"'
    else:
        data = f'data-from="{esc(args[0])}" data-to="{esc(args[1])}"'
    return f'<li><button type="button" class="chip" {data}>{esc(label)}</button></li>'


def globe_parts(results):
    """The globe before any script runs: its first examples, already in
    the inputs, and what the tour prints for them."""
    first, area = POINT_CHIPS[0][1], AREA_CHIPS[0][1]
    start, end = args_of(first)
    out = results[first]["stdout"]
    return {
        "FROM": esc(start),
        "TO": esc(end),
        "VERTICES": esc("|".join(args_of(area)[1:])),
        "POINT_CHIPS": "\n".join(chip_html(label, line, results, "points") for label, line in POINT_CHIPS),
        "AREA_CHIPS": "\n".join(chip_html(label, line, results, "area") for label, line in AREA_CHIPS),
        "OUTPUT": f'<pre class="term" tabindex="0">{esc(out)}</pre>',
    }


# Markdown, the little the pages need of it.


def md_table(text, heading):
    """The rows of the first Markdown table after a line starting with
    `heading`, as lists of cells, without the divider."""
    lines = text.splitlines()
    at = next((i for i, line in enumerate(lines) if line.startswith(heading)), None)
    if at is None:
        raise SystemExit(f"No table after {heading!r}.")
    start = next(i for i in range(at, len(lines)) if lines[i].startswith("|"))
    end = next((i for i in range(start, len(lines)) if not lines[i].startswith("|")), len(lines))
    rows = []
    for line in lines[start:end]:
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if not all(set(c) <= set("-: ") for c in cells):
            rows.append(cells)
    return rows


def inline(text):
    """Markdown's inline code, bold, and links, as HTML; links to the
    repo's files go to GitHub."""
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for part in parts:
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            out.append(f"<code>{esc(part[1:-1])}</code>")
            continue
        part = html.escape(part, quote=False)
        part = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", part)

        def link(m):
            href = m[2]
            if not re.match(r"[a-z]+:", href):
                href = f"{REPO}/blob/main/{(Path('docs') / href).as_posix()}".replace("docs/../", "")
            return f'<a href="{esc(href)}">{m[1]}</a>'

        out.append(re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, part))
    return "".join(out)


def md_section(text, heading):
    """A section's paragraphs and bullet lists, up to the next heading, as
    HTML."""
    lines = text.splitlines()
    at = next((i for i, line in enumerate(lines) if line.strip() == heading), None)
    if at is None:
        raise SystemExit(f"docs/benchmarks.md has no {heading!r}.")
    body = []
    for line in lines[at + 1 :]:
        if line.startswith("#"):
            break
        body.append(line)
    out = []
    for block in "\n".join(body).strip().split("\n\n"):
        if block.startswith("|"):
            continue
        if block.startswith("- "):
            items = re.split(r"\n- ", block[2:])
            out.append("<ul>" + "".join(f"<li>{inline(' '.join(i.split()))}</li>" for i in items) + "</ul>")
        else:
            out.append(f"<p>{inline(' '.join(block.split()))}</p>")
    return "\n".join(out)


def table_html(rows, caption, numeric=()):
    head, *body = rows
    cls = lambda i: ' class="num"' if i in numeric else ""
    out = [f'<table class="suite"><caption class="visually-hidden">{esc(caption)}</caption><thead><tr>']
    out += [f'<th scope="col"{cls(i)}>{inline(c)}</th>' for i, c in enumerate(head)]
    out.append("</tr></thead><tbody>")
    for row in body:
        out.append("<tr>" + "".join(f"<td{cls(i)}>{inline(c)}</td>" for i, c in enumerate(row)) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def accuracy_html():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    rows = md_table(readme, "## Accuracy")
    rows[0] = ["What", "Largest error, on every backend"]
    return table_html(rows, "Largest errors against Karney's test set", numeric=(1,))


def start_html():
    """Getting started in each language: build the library, then depend on
    it the way its tour does."""
    readme = (ROOT / "demos" / "README.md").read_text(encoding="utf-8")
    rows = {row[0]: row for row in md_table(readme, "| Language |")[1:]}
    backends = {"cpp": "cpp", "cs": "csharp", "java": "java", "js": "js", "lua": "lua", "py": "py", "rs": "rust"}
    out = [tabs("start", [(n, id) for n, id, *_ in LANGUAGES])]
    for lang, id, folder, _, _, manifest in LANGUAGES:
        if lang not in rows:
            raise SystemExit(f"demos/README.md's table has no {lang}.")
        if not (TOUR / folder / manifest).exists():
            raise SystemExit(f"demos/tour/{folder}/{manifest} doesn't exist.")
        commands = rows[lang][2].strip("`")
        tour = f"{REPO}/tree/main/demos/tour/{folder}"
        body = (
            '<ol class="steps">'
            f"<li>Build the {esc(lang)} library, from a clone of Geodessa: "
            f'<pre class="output cmdline" tabindex="0"><code>temper build -b {backends[id]}</code></pre>'
            f"It lands in <code>temper.out/{backends[id]}/</code>.</li>"
            f'<li>Depend on it by path, as <a href="{tour}/{manifest}"><code>demos/tour/{folder}/{manifest}</code></a> does.</li>'
            f'<li>Or run the tour, in <a href="{tour}"><code>demos/tour/{folder}</code></a>: '
            f'<pre class="output cmdline" tabindex="0"><code>{esc(commands)}</code></pre></li>'
            "</ol>"
        )
        out.append(panel("start", id, body))
    return "".join(out)


# The benchmarks page.


def rate(text):
    """A figure like `260,000–321,000` as its low and high numbers."""
    low, high = (float(x.replace(",", "")) for x in text.split("–"))
    return low, high


def bench_chart(rows):
    """The benchmark rows as a dot-and-range chart on a log scale, one row
    per language and library: the bar spans the lowest and highest round,
    and the dot marks the runs' medians. Geodessa and GeographicLib in two
    colors, with a legend; each row's numbers in its tooltip and in the
    table below."""
    width, left, right, row_h, top = 800, 300, 24, 30, 34
    lo, hi = 1_000, 1_000_000
    plot = width - left - right

    def x(v):
        import math

        return left + plot * (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))

    height = top + row_h * len(rows) + 30
    out = [
        f'<svg class="bench-chart" viewBox="0 0 {width} {height}" role="img" '
        'aria-label="Inverse problems per second, by language and library, on a log scale; the table below has every number.">'
    ]
    for v, label in [(1_000, "1k"), (10_000, "10k"), (100_000, "100k"), (1_000_000, "1M")]:
        out.append(f'<line class="grid" x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{top - 8}" y2="{height - 26}"/>')
        out.append(f'<text class="tick" x="{x(v):.1f}" y="{height - 8}" text-anchor="middle">{label}</text>')
    for i, (language, library, runs, rounds) in enumerate(rows):
        y = top + row_h * i + row_h / 2
        series = "geodessa" if library == "Geodessa" else "reference"
        (r_lo, r_hi), (m_lo, m_hi) = rate(rounds), rate(runs)
        # GeographicLib's rows by what they compute, without the version.
        name = language if library == "Geodessa" else f"{language}: GeographicLib,{library.split(',', 1)[1]}"
        detail = library if library != "Geodessa" else "Geodessa"
        tip = f"{language}, {detail}: medians {runs}, rounds {rounds} inverse problems/s"
        out.append(f'<g class="row {series}"><title>{esc(tip)}</title>')
        out.append(f'<rect class="hit" x="0" y="{y - row_h / 2:.1f}" width="{width}" height="{row_h}"/>')
        out.append(f'<text class="name" x="{left - 12}" y="{y + 4:.1f}" text-anchor="end">{esc(name)}</text>')
        out.append(f'<line class="range" x1="{x(r_lo):.1f}" x2="{x(r_hi):.1f}" y1="{y:.1f}" y2="{y:.1f}"/>')
        out.append(f'<line class="median" x1="{x(m_lo):.1f}" x2="{x(m_hi):.1f}" y1="{y:.1f}" y2="{y:.1f}"/>')
        out.append(f'<circle class="dot" cx="{x((m_lo * m_hi) ** 0.5):.1f}" cy="{y:.1f}" r="5"/>')
        out.append("</g>")
    out.append("</svg>")
    return "".join(out)


def bench_parts():
    text = (ROOT / "docs" / "benchmarks.md").read_text(encoding="utf-8")
    rows = md_table(text, "## Results")
    body = rows[1:]
    if any(len(r) != 4 for r in body):
        raise SystemExit("docs/benchmarks.md's table should have four columns.")
    return {
        "BENCH_INTRO": "\n".join(
            f"<p>{inline(' '.join(p.split()))}</p>" for p in text.split("## Results")[0].split("\n\n")[1:] if p.strip()
        ),
        "BENCH_RESULTS": md_section(text, "## Results"),
        "BENCH_CHART": bench_chart(body),
        "BENCH_TABLE": table_html(rows, "Inverse problems per second", numeric=(2, 3)),
        "BENCH_MEANING": md_section(text, "## What it means"),
        "BENCH_CAVEATS": md_section(text, "## Caveats"),
    }


# Coastlines.

COASTLINES = DATA / "coastline-110m.json"


# The shape the simplifying and clipping demo starts from: the coastline
# that goes round this point (Alice Springs), Australia's.
SHAPE_INSIDE = (133.9, -23.7)


def coast_lines(packed):
    """The packed coastlines as lists of longitude and latitude pairs, in
    degrees: each line's first pair as is and each next a difference, in
    1/scale degrees."""
    out = []
    for line in packed["lines"]:
        lon = lat = 0
        points = []
        for i in range(0, len(line), 2):
            lon += line[i]
            lat += line[i + 1]
            points.append((lon / packed["scale"], lat / packed["scale"]))
        out.append(points)
    return out


def around(ring, point):
    """Whether a closed ring goes round a point, by crossings."""
    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def shape_json(packed):
    """The demo's shape, as GeoJSON text: the closed coastline round
    SHAPE_INSIDE, as a polygon."""
    rings = [line for line in coast_lines(packed) if line[0] == line[-1] and around(line, SHAPE_INSIDE)]
    if len(rings) != 1:
        raise SystemExit(f"{rel(COASTLINES)} should have one closed coastline round {SHAPE_INSIDE}, not {len(rings)}.")
    shape = {"type": "Polygon", "coordinates": [[list(p) for p in rings[0]]]}
    return json.dumps(shape, separators=(",", ":"))


def coast_parts():
    """Natural Earth's coastlines, as scripts/coastlines.py packs them,
    for the globe to fetch once it's drawn, and one of them for the
    simplifying and clipping demo; without them, the globe shows its
    graticule alone, and the demo doesn't show."""
    if not COASTLINES.exists():
        return {
            "COASTS": "",
            "COAST_NOTE": " The globe has no coastlines yet, only its graticule.",
            "DATA_CREDIT": "",
            "SHAPE": "",
        }
    shutil.copyfile(COASTLINES, OUT / COASTLINES.name)
    packed = json.loads(COASTLINES.read_text(encoding="utf-8"))
    source = packed["source"]
    if not source.startswith("Made with Natural Earth"):
        raise SystemExit(f"{rel(COASTLINES)} should credit Natural Earth.")
    return {
        "COASTS": f' data-coasts="{COASTLINES.name}"',
        "COAST_NOTE": "",
        "DATA_CREDIT": ' Coastlines: made with <a href="https://www.naturalearthdata.com/">Natural Earth</a>, public domain.',
        "SHAPE": esc(shape_json(packed)),
    }


# Files.

# A module's static imports and exports from another module, and its
# imports for effect only, each a statement at the start of a line.
MODULE_REFS = re.compile(r'^(?:import|export)\b[^;"]*?\bfrom\s*"([^"]+)";|^import\s*"([^"]+)";', re.M)


def copy_library():
    """Copies the modules the page loads, from the import map's entries
    and everything they import, into `lib/`, without their source map
    comments, as the maps aren't copied. Fails on an import the map
    doesn't name."""
    todo = [JS / IMPORTS[name] for name in ENTRIES]
    seen = set()
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        text = path.read_text(encoding="utf-8")
        for m in MODULE_REFS.finditer(text):
            spec = m[1] or m[2]
            if spec.startswith("."):
                todo.append((path.parent / spec).resolve())
            elif spec in IMPORTS:
                todo.append(JS / IMPORTS[spec])
            else:
                raise SystemExit(f"{rel(path)} imports {spec}, which the page's import map doesn't name.")
        dest = OUT / "lib" / path.relative_to(JS)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(re.sub(r"\n//# sourceMappingURL=\S+\s*$", "\n", text), encoding="utf-8")
    return sorted(OUT / "lib" / path.relative_to(JS) for path in seen)


def check_import_map(page):
    """The page's import map must name the same files as IMPORTS."""
    m = re.search(r'<script type="importmap">([\s\S]*?)</script>', page)
    imports = json.loads(m[1])["imports"] if m else {}
    if imports != {name: f"./lib/{path}" for name, path in IMPORTS.items()}:
        raise SystemExit(f"index.html's import map isn't IMPORTS: {imports}")


def link_modules(name):
    """Gives each `./x.js` that a built module imports its file's hash, as
    the page's references get theirs."""
    path = OUT / name
    text = path.read_text(encoding="utf-8")

    def hashed(m):
        digest = hashlib.sha256((OUT / m[2]).read_bytes()).hexdigest()[:10]
        return f'{m[1]}"./{m[2]}?v={digest}";'

    path.write_text(re.sub(r'^(import .* from )"\./([\w-]+\.js)";$', hashed, text, flags=re.M), encoding="utf-8")


def fill(page, parts, name):
    for key, value in parts.items():
        if f"<!--{key}-->" not in page:
            raise SystemExit(f"{name} has no <!--{key}-->.")
        page = page.replace(f"<!--{key}-->", value)
    left = re.findall(r"<!--[A-Z_]+-->", page)
    if left:
        raise SystemExit(f"Unfilled in {name}: {', '.join(left)}")
    # Each reference gets its file's hash, so browsers fetch changed files
    # instead of reusing cached ones.
    for ref in ["style.css", "app.js"]:
        digest = hashlib.sha256((OUT / ref).read_bytes()).hexdigest()[:10]
        page = page.replace(f'"{ref}"', f'"{ref}?v={digest}"')
    return page


def sizes(files):
    data = b"".join(f.read_bytes() for f in files)
    return len(data), len(gzip.compress(data, 9))


def check_js():
    """Type-checks the page's scripts."""
    tsc = SITE / "node_modules" / ".bin" / "tsc"
    if not tsc.exists():
        raise SystemExit("Install the site's tools first (npm ci --prefix site), or pass --no-check.")
    if subprocess.run(["npm", "run", "-s", "check"], cwd=SITE).returncode:
        raise SystemExit("The page's scripts don't type-check.")


def main():
    if not (JS / "geodessa" / "geodessa.internal.js").exists():
        raise SystemExit("Build the library first: temper build -b js")
    if "--no-check" not in sys.argv[1:]:
        check_js()

    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    # GitHub Pages serves files as they are, without Jekyll.
    (OUT / ".nojekyll").touch()
    for name in ["style.css", *SCRIPTS]:
        shutil.copyfile(SITE / name, OUT / name)
    # Each module before those that import it, so its hash is final.
    link_modules("shapes.js")
    link_modules("app.js")

    page = (SITE / "index.html").read_text(encoding="utf-8")
    check_import_map(page)
    lib = copy_library()
    # The Node run reads the import map from the built page, so it goes
    # in first, as it is; the full page replaces it below.
    (OUT / "index.html").write_text(page, encoding="utf-8")

    cases = tour_cases()
    blocks = transcript_blocks()
    found = run_page(cases)
    check_page(cases, found, blocks)
    results = dict(zip(cases, found))

    parts = {
        **globe_parts(results),
        **coast_parts(),
        "ACCURACY": accuracy_html(),
        "START": start_html(),
    }
    for name, starts in RUNS.items():
        starts = (starts,) if isinstance(starts, str) else starts
        lines = [next(case for case in cases if case.startswith(start)) for start in starts]
        parts[f"{name.upper()}_CODE"] = lang_code(name)
        parts[f"{name.upper()}_RUN"] = "\n".join(run_html(line, results) for line in lines)
    (OUT / "index.html").write_text(fill(page, parts, "index.html"), encoding="utf-8")

    bench = (SITE / "benchmarks.html").read_text(encoding="utf-8")
    (OUT / "benchmarks.html").write_text(fill(bench, bench_parts(), "benchmarks.html"), encoding="utf-8")

    print(f"The page's geo matches the tour's transcript for all {len(cases)} of its command lines.")
    own = [OUT / "index.html", OUT / "style.css", *(OUT / s for s in SCRIPTS)]
    raw, gz = sizes(own)
    print(f"The home page, with its style and scripts: {raw} bytes, {gz} gzipped")
    raw, gz = sizes(lib)
    print(f"Geodessa and Temper's JS runtime, loaded for the globe: {raw} bytes, {gz} gzipped")
    if (OUT / COASTLINES.name).exists():
        raw, gz = sizes([OUT / COASTLINES.name])
        print(f"Coastlines: {raw} bytes, {gz} gzipped")
    raw, gz = sizes([OUT / "benchmarks.html", OUT / "style.css"])
    print(f"The benchmarks page, with its style: {raw} bytes, {gz} gzipped")
    print(f"Built {rel(OUT)}")


if __name__ == "__main__":
    main()
