"""A tour of Geodessa, from Python: `geo`, a small command that measures
the Earth.

Given two points, as coordinate strings, it prints the geodesic between
them (the shortest path on the WGS84 ellipsoid), the rhumb line (one
heading all the way), and the great circle on a sphere of the same mean
radius, for comparison. Given `--area` and three or more points, it
prints the area and perimeter of the polygon they make, with geodesic
edges. Given `--geojson`, a GeoJSON feature collection, and a point, it
prints the collection's bounding box, and where the point is in each
feature's polygons. Given `--simplify`, a tolerance in meters, and
GeoJSON, it prints the GeoJSON simplified within that tolerance along
the ground; given `--clip`, a box's south-west and north-east corners,
and GeoJSON, the part of the GeoJSON in the box.

The same program exists for each language Geodessa supports, and they
all print the same text for the same arguments. See demos/README.md for
how to run them.
"""

import sys

from geodessa import (
    BoundingBox,
    FeatureCollection,
    GeodesicEdgeModel,
    InvalidClip,
    InvalidCoordinate,
    InvalidGeoJson,
    InvalidTolerance,
    LatLon,
    MultiPolygon,
    Polygon,
    Sphere,
    clip_geo_json,
    dms_seconds,
    format_geo_json,
    format_latitude,
    format_longitude,
    geo_json_bounds,
    parse_geo_json,
    parse_lat_lon,
    planar_edges,
    simplify_geo_json,
    wgs84,
)

USAGE = "usage: geo FROM TO | geo --area POINT POINT POINT... | geo --geojson GEOJSON POINT | geo --simplify METERS GEOJSON | geo --clip SOUTHWEST NORTHEAST GEOJSON\n"


def dms(point: LatLon) -> str:
    """A point as degrees, minutes, and seconds, to a tenth of a second."""
    return f"{format_latitude(point.lat, dms_seconds, 1)} {format_longitude(point.lon, dms_seconds, 1)}"


def main() -> int:
    args = sys.argv[1:]
    area = bool(args) and args[0] == "--area"
    geojson = bool(args) and args[0] == "--geojson"
    simplify = bool(args) and args[0] == "--simplify"
    clip = bool(args) and args[0] == "--clip"
    texts = args[2:] if geojson else args[1:3] if clip else [] if simplify else args[1:] if area else args
    # How many arguments each option takes, with the option.
    wanted = {"--geojson": 3, "--simplify": 3, "--clip": 4}.get(args[0] if args else "")
    if (wanted and len(args) != wanted) or (area and len(texts) < 3) or (not wanted and not area and len(texts) != 2):
        sys.stderr.write(USAGE)
        return 2

    # snippet: parse
    # Coordinate strings in any common form: decimal degrees, degrees and
    # minutes, or degrees, minutes, and seconds, with hemisphere letters or
    # signs. A mistake says why and where, in code points.
    points = []
    for text in texts:
        try:
            points.append(parse_lat_lon(text))
        except InvalidCoordinate as error:
            sys.stderr.write(f"geo: {error.message}\n  {text}\n  {' ' * error.position}^\n")
            return 2
    # end snippet

    if geojson:
        # snippet: geojson
        # GeoJSON, checked by RFC 7946's rules, with the path of any
        # problem; its bounding box, across the antimeridian when that's
        # narrower; and where the point is in each feature's polygons,
        # their edges straight in longitude and latitude, as GeoJSON's are.
        try:
            collection = parse_geo_json(args[1])
        except InvalidGeoJson as error:
            sys.stderr.write(f"geo: {error.to_string()}\n")
            return 2
        if not isinstance(collection, FeatureCollection):
            sys.stderr.write("geo: not a feature collection\n")
            return 2
        box = geo_json_bounds(collection, planar_edges, True)
        print(f"bbox      {dms(box.south_west)} to {dms(box.north_east)}" if box else "bbox      none")
        for i, feature in enumerate(collection.features):
            shape = feature.geometry
            where = str(shape.locate(points[0], planar_edges)) if isinstance(shape, (Polygon, MultiPolygon)) else "not an area"
            print(f"feature {i} {where}")
        # end snippet
        return 0

    if simplify or clip:
        # A tolerance that isn't a number is NaN, which simplification refuses.
        tolerance = float("nan")
        if simplify:
            try:
                tolerance = float(args[1])
            except ValueError:
                pass
        # snippet: simplify
        # GeoJSON simplified, dropping positions within so many meters of
        # the geodesics that replace them, or clipped to a box, its edges
        # straight in longitude and latitude, as GeoJSON's are.
        try:
            shape = parse_geo_json(args[-1])
            if simplify:
                shape = simplify_geo_json(shape, tolerance, GeodesicEdgeModel(wgs84.geodesic()))
            else:
                shape = clip_geo_json(shape, BoundingBox(points[0], points[1]), planar_edges)
        except (InvalidGeoJson, InvalidTolerance, InvalidClip) as error:
            sys.stderr.write(f"geo: {error.to_string()}\n")
            return 2
        print(format_geo_json(shape))
        # end snippet
        return 0

    geod = wgs84.geodesic()
    if area:
        # snippet: area
        # A polygon's area and perimeter, its edges geodesics;
        # counterclockwise is positive.
        polygon = geod.polygon_area(points)
        print(f"area      {polygon.area / 1e6:.3f} km²")
        print(f"perimeter {polygon.perimeter / 1e3:.3f} km, {polygon.count} points")
        # end snippet
        return 0

    # snippet: inverse
    # The geodesic, the rhumb line, and a sphere's great circle, from
    # one point to the other: distances in meters, azimuths in degrees
    # clockwise from north.
    start, end = points
    line = geod.inverse(start, end)
    rhumb = wgs84.rhumb().inverse(start, end)
    sphere = Sphere(wgs84.mean_radius).distance(start, end)
    print(f"from      {dms(start)}")
    print(f"to        {dms(end)}")
    print(f"geodesic  {line.s12:.3f} m, azimuth {line.azi1:.5f}° to {line.azi2:.5f}°")
    print(f"rhumb     {rhumb.s12:.3f} m, azimuth {rhumb.azi12:.5f}°")
    print(f"sphere    {sphere:.3f} m, {(sphere - line.s12) / line.s12 * 100:+.3f}%")
    # end snippet
    return 0


if __name__ == "__main__":
    sys.exit(main())
