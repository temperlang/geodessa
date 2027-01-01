// A tour of Geodessa, from Java: `geo`, a small command that measures the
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

import static geodessa.GeodessaGlobal.clipGeoJson;
import static geodessa.GeodessaGlobal.dmsSeconds;
import static geodessa.GeodessaGlobal.formatGeoJson;
import static geodessa.GeodessaGlobal.formatLatitude;
import static geodessa.GeodessaGlobal.formatLongitude;
import static geodessa.GeodessaGlobal.geoJsonBounds;
import static geodessa.GeodessaGlobal.parseGeoJson;
import static geodessa.GeodessaGlobal.parseLatLon;
import static geodessa.GeodessaGlobal.planarEdges;
import static geodessa.GeodessaGlobal.simplifyGeoJson;
import static geodessa.GeodessaGlobal.wgs84;

import geodessa.BoundingBox;
import geodessa.Feature;
import geodessa.FeatureCollection;
import geodessa.GeoJson;
import geodessa.Geodesic;
import geodessa.GeodesicEdgeModel;
import geodessa.GeodesicResult;
import geodessa.GeodessaException;
import geodessa.Geometry;
import geodessa.InvalidCoordinate;
import geodessa.InvalidGeoJson;
import geodessa.LatLon;
import geodessa.MultiPolygon;
import geodessa.Polygon;
import geodessa.PolygonResult;
import geodessa.RhumbResult;
import geodessa.Sphere;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class Tour {
    private static final String USAGE = "usage: geo FROM TO | geo --area POINT POINT POINT... | geo --geojson GEOJSON POINT | geo --simplify METERS GEOJSON | geo --clip SOUTHWEST NORTHEAST GEOJSON\n";

    // A number to so many decimals, rounded from its exact value, as C's
    // printf rounds it.
    private static String fixed(double x, int digits) {
        return new BigDecimal(x).setScale(digits, RoundingMode.HALF_EVEN).toPlainString();
    }

    // A point as degrees, minutes, and seconds, to a tenth of a second.
    private static String dms(LatLon point) {
        return formatLatitude(point.getLat(), dmsSeconds, 1) + " " + formatLongitude(point.getLon(), dmsSeconds, 1);
    }

    public static void main(String[] args) throws GeodessaException {
        boolean area = args.length > 0 && args[0].equals("--area");
        boolean geojson = args.length > 0 && args[0].equals("--geojson");
        boolean simplify = args.length > 0 && args[0].equals("--simplify");
        boolean clip = args.length > 0 && args[0].equals("--clip");
        // How many arguments each option takes, with the option.
        int wanted = geojson || simplify ? 3 : clip ? 4 : 0;
        int from = Math.min(args.length, geojson ? 2 : area || clip ? 1 : simplify ? args.length : 0);
        List<String> texts = Arrays.asList(args).subList(from, clip ? Math.min(3, args.length) : args.length);
        if (wanted > 0 ? args.length != wanted : area ? texts.size() < 3 : texts.size() != 2) {
            System.err.print(USAGE);
            System.exit(2);
        }

        // snippet: parse
        // Coordinate strings in any common form: decimal degrees, degrees and
        // minutes, or degrees, minutes, and seconds, with hemisphere letters or
        // signs. A mistake says why and where, in code points.
        List<LatLon> points = new ArrayList<>();
        for (String text : texts) {
            try {
                points.add(parseLatLon(text));
            } catch (InvalidCoordinate error) {
                System.err.print("geo: " + error.getMessage() + "\n  " + text + "\n  "
                        + " ".repeat(error.getPosition()) + "^\n");
                System.exit(2);
            }
        }
        // end snippet

        if (geojson) {
            // snippet: geojson
            // GeoJSON, checked by RFC 7946's rules, with the path of any
            // problem; its bounding box, across the antimeridian when that's
            // narrower; and where the point is in each feature's polygons,
            // their edges straight in longitude and latitude, as GeoJSON's are.
            GeoJson parsed = null;
            try {
                parsed = parseGeoJson(args[1]);
            } catch (InvalidGeoJson error) {
                System.err.print("geo: " + error.toString() + "\n");
                System.exit(2);
            }
            if (!(parsed instanceof FeatureCollection)) {
                System.err.print("geo: not a feature collection\n");
                System.exit(2);
            }
            FeatureCollection collection = (FeatureCollection) parsed;
            BoundingBox box = geoJsonBounds(collection, planarEdges, true);
            System.out.println(box == null ? "bbox      none"
                    : "bbox      " + dms(box.getSouthWest()) + " to " + dms(box.getNorthEast()));
            List<Feature> features = collection.getFeatures();
            for (int i = 0; i < features.size(); i++) {
                Geometry shape = features.get(i).getGeometry();
                String where = "not an area";
                if (shape instanceof Polygon) {
                    where = ((Polygon) shape).locate(points.get(0), planarEdges).toString();
                } else if (shape instanceof MultiPolygon) {
                    where = ((MultiPolygon) shape).locate(points.get(0), planarEdges).toString();
                }
                System.out.println("feature " + i + " " + where);
            }
            // end snippet
            return;
        }

        if (simplify || clip) {
            // A tolerance that isn't a number is NaN, which simplification refuses.
            double tolerance = Double.NaN;
            try {
                if (simplify) tolerance = Double.parseDouble(args[1]);
            } catch (NumberFormatException error) {
                // Stays NaN.
            }
            // snippet: simplify
            // GeoJSON simplified, dropping positions within so many meters of
            // the geodesics that replace them, or clipped to a box, its edges
            // straight in longitude and latitude, as GeoJSON's are.
            GeoJson shape = null;
            try {
                shape = parseGeoJson(args[args.length - 1]);
                shape = simplify
                        ? simplifyGeoJson(shape, tolerance, new GeodesicEdgeModel(wgs84.geodesic()))
                        : clipGeoJson(shape, new BoundingBox(points.get(0), points.get(1)), planarEdges);
            } catch (GeodessaException error) {
                System.err.print("geo: " + error.toString() + "\n");
                System.exit(2);
            }
            System.out.println(formatGeoJson(shape));
            // end snippet
            return;
        }

        Geodesic geod = wgs84.geodesic();
        if (area) {
            // snippet: area
            // A polygon's area and perimeter, its edges geodesics;
            // counterclockwise is positive.
            PolygonResult polygon = geod.polygonArea(points);
            System.out.print("area      " + fixed(polygon.getArea() / 1e6, 3) + " km²\n");
            System.out.print("perimeter " + fixed(polygon.getPerimeter() / 1e3, 3) + " km, " + polygon.getCount() + " points\n");
            // end snippet
            return;
        }

        // snippet: inverse
        // The geodesic, the rhumb line, and a sphere's great circle, from
        // one point to the other: distances in meters, azimuths in degrees
        // clockwise from north.
        LatLon start = points.get(0);
        LatLon end = points.get(1);
        GeodesicResult line = geod.inverse(start, end);
        RhumbResult rhumb = wgs84.rhumb().inverse(start, end);
        double sphere = new Sphere(wgs84.meanRadius).distance(start, end);
        double difference = (sphere - line.getS12()) / line.getS12() * 100;
        System.out.print("from      " + dms(start) + "\n");
        System.out.print("to        " + dms(end) + "\n");
        System.out.print("geodesic  " + fixed(line.getS12(), 3) + " m, azimuth " + fixed(line.getAzi1(), 5) + "° to "
                + fixed(line.getAzi2(), 5) + "°\n");
        System.out.print("rhumb     " + fixed(rhumb.getS12(), 3) + " m, azimuth " + fixed(rhumb.getAzi12(), 5) + "°\n");
        System.out.print("sphere    " + fixed(sphere, 3) + " m, " + (difference >= 0 ? "+" : "") + fixed(difference, 3) + "%\n");
        // end snippet
    }
}
