//! A tour of Geodessa, from Rust: `geo`, a small command that measures
//! the Earth.
//!
//! Given two points, as coordinate strings, it prints the geodesic
//! between them (the shortest path on the WGS84 ellipsoid), the rhumb line
//! (one heading all the way), and the great circle on a sphere of the same
//! mean radius, for comparison. Given `--area` and three or more points,
//! it prints the area and perimeter of the polygon they make, with
//! geodesic edges.
//!
//! The same program exists for each language Geodessa supports, and they
//! all print the same text for the same arguments. See demos/README.md for
//! how to run them.

use std::process::ExitCode;

use geodessa::{dms_seconds, format_latitude, format_longitude, parse_lat_lon, wgs84, GeodessaError, LatLon, Sphere};

const USAGE: &str = "usage: geo FROM TO | geo --area POINT POINT POINT...\n";

/// A point as degrees, minutes, and seconds, to a tenth of a second.
fn dms(point: &LatLon) -> String {
    format!(
        "{} {}",
        format_latitude(point.lat(), dms_seconds(), 1, None),
        format_longitude(point.lon(), dms_seconds(), 1, None)
    )
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let area = args.first().is_some_and(|arg| arg == "--area");
    let texts = if area { &args[1..] } else { &args[..] };
    if (area && texts.len() < 3) || (!area && texts.len() != 2) {
        eprint!("{USAGE}");
        return ExitCode::from(2);
    }

    // snippet: parse
    // Coordinate strings in any common form: decimal degrees, degrees and
    // minutes, or degrees, minutes, and seconds, with hemisphere letters or
    // signs. A mistake says why and where, in code points.
    let mut points = Vec::new();
    for text in texts {
        match parse_lat_lon(text.as_str()) {
            Ok(point) => points.push(point),
            Err(GeodessaError::InvalidCoordinate(error)) => {
                eprint!("geo: {}\n  {text}\n  {}^\n", error.message(), " ".repeat(error.position() as usize));
                return ExitCode::from(2);
            }
            Err(error) => panic!("{error:?}"),
        }
    }
    // end snippet

    let geod = wgs84().geodesic();
    if area {
        // snippet: area
        // A polygon's area and perimeter, its edges geodesics;
        // counterclockwise is positive.
        let polygon = geod.polygon_area(points);
        println!("area      {:.3} km²", polygon.area() / 1e6);
        println!("perimeter {:.3} km, {} points", polygon.perimeter() / 1e3, polygon.count());
        // end snippet
        return ExitCode::SUCCESS;
    }

    // snippet: inverse
    // The geodesic, the rhumb line, and a sphere's great circle, from
    // one point to the other: distances in meters, azimuths in degrees
    // clockwise from north.
    let (start, end) = (points[0].clone(), points[1].clone());
    let line = geod.inverse(start.clone(), end.clone());
    let rhumb = wgs84().rhumb().inverse(start.clone(), end.clone());
    let sphere = Sphere::new(wgs84().mean_radius()).distance(start.clone(), end.clone());
    println!("from      {}", dms(&start));
    println!("to        {}", dms(&end));
    println!("geodesic  {:.3} m, azimuth {:.5}° to {:.5}°", line.s12(), line.azi1(), line.azi2());
    println!("rhumb     {:.3} m, azimuth {:.5}°", rhumb.s12(), rhumb.azi12());
    println!("sphere    {:.3} m, {:+.3}%", sphere, (sphere - line.s12()) / line.s12() * 100.0);
    // end snippet
    ExitCode::SUCCESS
}
