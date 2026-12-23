# /// script
# requires-python = ">=3.11"
# ///
"""Packs Natural Earth's 110m coastlines for the site's globe.

    uv run scripts/coastlines.py [ne_110m_coastline.geojson]

Reads the GeoJSON from Natural Earth's repo at a pinned commit (or from
the file given, which must be the same bytes), and writes
`site/data/coastline-110m.json`: each line a flat list of integers,
longitude and latitude in hundredths of a degree, the first pair as is
and each next one as its difference from the one before: about a
quarter of the source's size, gzipped too. The site's build copies it
as it is. Natural
Earth is public domain ("Made with Natural Earth"); see NOTICE.
"""

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data" / "coastline-110m.json"

COMMIT = "ca96624a56bd078437bca8184e78163e5039ad19"  # natural-earth-vector, 2022-06-02
URL = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{COMMIT}/geojson/ne_110m_coastline.geojson"
SHA256 = "851f581ff5ffb844deed8ae1a9ce22e3c4bb3d74fa342cadb5d8e39b41ae7c3c"
SCALE = 100


def source() -> bytes:
    if len(sys.argv) > 1:
        data = Path(sys.argv[1]).read_bytes()
    else:
        with urllib.request.urlopen(URL) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit(f"Not the pinned file: {URL}")
    return data


def pack(geojson: dict) -> list[list[int]]:
    lines = []
    for feature in geojson["features"]:
        geometry = feature["geometry"]
        parts = [geometry["coordinates"]] if geometry["type"] == "LineString" else geometry["coordinates"]
        for part in parts:
            flat = []
            last = (0, 0)
            for lon, lat, *_ in part:
                point = (round(lon * SCALE), round(lat * SCALE))
                if flat and point == last:
                    continue
                flat += [point[0] - last[0], point[1] - last[1]]
                last = point
            if len(flat) >= 4:
                lines.append(flat)
    return lines


def main() -> None:
    lines = pack(json.loads(source()))
    packed = {
        "source": "Made with Natural Earth: ne_110m_coastline, public domain",
        "url": URL,
        "scale": SCALE,
        "lines": lines,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(packed, separators=(",", ":"))
    # One line per coastline, for readable diffs.
    text = text.replace("],[", "],\n[")
    OUT.write_text(text + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(lines)} lines, {sum(len(l) for l in lines) // 2} points")


if __name__ == "__main__":
    main()
