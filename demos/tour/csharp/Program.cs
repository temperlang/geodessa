// A tour of Geodessa, from C#: `geo`, a small command that measures the
// Earth.
//
// Given two points, as coordinate strings, it prints the geodesic between
// them (the shortest path on the WGS84 ellipsoid), the rhumb line (one
// heading all the way), and the great circle on a sphere of the same mean
// radius, for comparison. Given `--area` and three or more points, it
// prints the area and perimeter of the polygon they make, with geodesic
// edges.
// Given `--geojson`, a GeoJSON feature collection, and a point, it
// prints the collection's bounding box, and where the point is in each
// feature's polygons. Given `--simplify`, a tolerance in meters, and
// GeoJSON, it prints the GeoJSON simplified within that tolerance along
// the ground; given `--clip`, a box's south-west and north-east corners,
// and GeoJSON, the part of the GeoJSON in the box.
//
// The same program exists for each language Geodessa supports, and they all
// print the same text for the same arguments. See demos/README.md for how
// to run them.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using Geodessa;
using static Geodessa.GeodessaGlobal;

const string usage = "usage: geo FROM TO | geo --area POINT POINT POINT... | geo --geojson GEOJSON POINT | geo --simplify METERS GEOJSON | geo --clip SOUTHWEST NORTHEAST GEOJSON\n";

// Prints UTF-8, whatever the console's encoding.
Console.OutputEncoding = new UTF8Encoding(false);
var stderr = new System.IO.StreamWriter(Console.OpenStandardError(), new UTF8Encoding(false)) { AutoFlush = true };

// A number to so many decimals, the same in every culture.
static string Fixed(double x, int digits) => x.ToString("F" + digits, CultureInfo.InvariantCulture);

// A point as degrees, minutes, and seconds, to a tenth of a second.
static string Dms(LatLon point) => $"{FormatLatitude(point.Lat, DmsSeconds, 1)} {FormatLongitude(point.Lon, DmsSeconds, 1)}";

var area = args.Length > 0 && args[0] == "--area";
var geojson = args.Length > 0 && args[0] == "--geojson";
var simplify = args.Length > 0 && args[0] == "--simplify";
var clip = args.Length > 0 && args[0] == "--clip";
// How many arguments each option takes, with the option.
var wanted = geojson || simplify ? 3 : clip ? 4 : 0;
var texts = geojson ? args.Skip(2).ToArray()
    : clip ? args.Skip(1).Take(2).ToArray()
    : simplify ? Array.Empty<string>()
    : area ? args.Skip(1).ToArray()
    : args;
if (wanted > 0 ? args.Length != wanted : area ? texts.Length < 3 : texts.Length != 2)
{
    stderr.Write(usage);
    return 2;
}

// snippet: parse
// Coordinate strings in any common form: decimal degrees, degrees and
// minutes, or degrees, minutes, and seconds, with hemisphere letters or
// signs. A mistake says why and where, in code points.
var points = new List<LatLon>();
foreach (var text in texts)
{
    try
    {
        points.Add(ParseLatLon(text));
    }
    catch (InvalidCoordinate error)
    {
        stderr.Write($"geo: {error.Message}\n  {text}\n  {new string(' ', error.Position)}^\n");
        return 2;
    }
}
// end snippet

if (geojson)
{
    // snippet: geojson
    // GeoJSON, checked by RFC 7946's rules, with the path of any problem;
    // its bounding box, across the antimeridian when that's narrower; and
    // where the point is in each feature's polygons, their edges straight
    // in longitude and latitude, as GeoJSON's are.
    IGeoJson parsed;
    try
    {
        parsed = ParseGeoJson(args[1]);
    }
    catch (InvalidGeoJson error)
    {
        stderr.Write($"geo: {error}\n");
        return 2;
    }
    if (parsed is not FeatureCollection collection)
    {
        stderr.Write("geo: not a feature collection\n");
        return 2;
    }
    var box = GeoJsonBounds(collection, PlanarEdges, true);
    Console.Write(box is null ? "bbox      none\n" : $"bbox      {Dms(box.SouthWest)} to {Dms(box.NorthEast)}\n");
    for (var i = 0; i < collection.Features.Count; i++)
    {
        var where = collection.Features[i].Geometry switch
        {
            Polygon polygon => polygon.Locate(points[0], PlanarEdges).ToString(),
            MultiPolygon polygons => polygons.Locate(points[0], PlanarEdges).ToString(),
            _ => "not an area",
        };
        Console.Write($"feature {i} {where}\n");
    }
    // end snippet
    return 0;
}

if (simplify || clip)
{
    // A tolerance that isn't a number is NaN, which simplification refuses.
    var tolerance = simplify && double.TryParse(args[1], NumberStyles.Float, CultureInfo.InvariantCulture, out var t) ? t : double.NaN;
    // snippet: simplify
    // GeoJSON simplified, dropping positions within so many meters of the
    // geodesics that replace them, or clipped to a box, its edges straight
    // in longitude and latitude, as GeoJSON's are.
    IGeoJson shape;
    try
    {
        shape = ParseGeoJson(args[^1]);
        shape = simplify
            ? SimplifyGeoJson(shape, tolerance, new GeodesicEdgeModel(Wgs84.Geodesic()))
            : ClipGeoJson(shape, new BoundingBox(points[0], points[1]), PlanarEdges);
    }
    catch (GeodessaException error)
    {
        stderr.Write($"geo: {error}\n");
        return 2;
    }
    Console.Write($"{FormatGeoJson(shape)}\n");
    // end snippet
    return 0;
}

var geod = Wgs84.Geodesic();
if (area)
{
    // snippet: area
    // A polygon's area and perimeter, its edges geodesics;
    // counterclockwise is positive.
    var polygon = geod.PolygonArea(points);
    Console.Write($"area      {Fixed(polygon.Area / 1e6, 3)} km²\n");
    Console.Write($"perimeter {Fixed(polygon.Perimeter / 1e3, 3)} km, {polygon.Count} points\n");
    // end snippet
    return 0;
}

// snippet: inverse
// The geodesic, the rhumb line, and a sphere's great circle, from
// one point to the other: distances in meters, azimuths in degrees
// clockwise from north.
var (start, end) = (points[0], points[1]);
var line = geod.Inverse(start, end);
var rhumb = Wgs84.Rhumb().Inverse(start, end);
var sphere = new Sphere(Wgs84.MeanRadius).Distance(start, end);
var difference = (sphere - line.S12) / line.S12 * 100;
Console.Write($"from      {Dms(start)}\n");
Console.Write($"to        {Dms(end)}\n");
Console.Write($"geodesic  {Fixed(line.S12, 3)} m, azimuth {Fixed(line.Azi1, 5)}° to {Fixed(line.Azi2, 5)}°\n");
Console.Write($"rhumb     {Fixed(rhumb.S12, 3)} m, azimuth {Fixed(rhumb.Azi12, 5)}°\n");
Console.Write($"sphere    {Fixed(sphere, 3)} m, {(difference >= 0 ? "+" : "")}{Fixed(difference, 3)}%\n");
// end snippet
return 0;
