// A tour of Geodessa, from Java: `geo`, a small command that measures the
// Earth.
//
// Given two points, as coordinate strings, it prints the geodesic between
// them (the shortest path on the WGS84 ellipsoid), the rhumb line (one
// heading all the way), and the great circle on a sphere of the same mean
// radius, for comparison. Given `--area` and three or more points, it
// prints the area and perimeter of the polygon they make, with geodesic
// edges.
//
// The same program exists for each language Geodessa supports, and they all
// print the same text for the same arguments. See demos/README.md for how
// to run them.

import static geodessa.GeodessaGlobal.dmsSeconds;
import static geodessa.GeodessaGlobal.formatLatitude;
import static geodessa.GeodessaGlobal.formatLongitude;
import static geodessa.GeodessaGlobal.parseLatLon;
import static geodessa.GeodessaGlobal.wgs84;

import geodessa.Geodesic;
import geodessa.GeodesicResult;
import geodessa.GeodessaException;
import geodessa.InvalidCoordinate;
import geodessa.LatLon;
import geodessa.PolygonResult;
import geodessa.RhumbResult;
import geodessa.Sphere;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class Tour {
    private static final String USAGE = "usage: geo FROM TO | geo --area POINT POINT POINT...\n";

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
        List<String> texts = Arrays.asList(args).subList(area ? 1 : 0, args.length);
        if (area ? texts.size() < 3 : texts.size() != 2) {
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
