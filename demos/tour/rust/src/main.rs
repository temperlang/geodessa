//! A tour of Geodessa, from Rust: `geo`, a small command that measures
//! the Earth.
//!
//! Given two points, as coordinate strings, it prints the geodesic
//! between them (the shortest path on the WGS84 ellipsoid), the rhumb line
//! (one heading all the way), and the great circle on a sphere of the same
//! mean radius, for comparison. Given `--area` and three or more points,
//! it prints the area and perimeter of the polygon they make, with
//! geodesic edges.
//! Given `--geojson`, a GeoJSON feature collection, and a point, it
//! prints the collection's bounding box, and where the point is in each
//! feature's polygons.
//!
//! The same program exists for each language Geodessa supports, and they
//! all print the same text for the same arguments. See demos/README.md for
//! how to run them.

use std::process::ExitCode;

use geodessa::{
    dms_seconds, format_latitude, format_longitude, geo_json_bounds, parse_geo_json, parse_lat_lon, planar_edges, wgs84,
    EdgeModel, FeatureCollection, GeodessaError, LatLon, MultiPolygon, Polygon, Sphere,
};

const USAGE: &str = "usage: geo FROM TO | geo --area POINT POINT POINT... | geo --geojson GEOJSON POINT\n";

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
    let geojson = args.first().is_some_and(|arg| arg == "--geojson");
    let texts = if geojson { &args[args.len().min(2)..] } else if area { &args[1..] } else { &args[..] };
    if (geojson && args.len() != 3) || (area && texts.len() < 3) || (!area && !geojson && texts.len() != 2) {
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

    if geojson {
        // snippet: geojson
        // GeoJSON, checked by RFC 7946's rules, with the path of any
        // problem; its bounding box, across the antimeridian when that's
        // narrower; and where the point is in each feature's polygons,
        // their edges straight in longitude and latitude, as GeoJSON's are.
        let parsed = match parse_geo_json(args[1].as_str()) {
            Ok(parsed) => parsed,
            Err(GeodessaError::InvalidGeoJson(error)) => {
                eprint!("geo: {}\n", error.to_string());
                return ExitCode::from(2);
            }
            Err(error) => panic!("{error:?}"),
        };
        let Some(collection) = temper_core::cast::<FeatureCollection>(parsed.clone()) else {
            eprint!("geo: not a feature collection\n");
            return ExitCode::from(2);
        };
        let planar = EdgeModel::new(planar_edges());
        match geo_json_bounds(parsed, planar.clone(), Some(true)) {
            Some(b) => println!("bbox      {} to {}", dms(&b.south_west()), dms(&b.north_east())),
            None => println!("bbox      none"),
        }
        for (i, feature) in collection.features().iter().enumerate() {
            let where_ = match feature.geometry() {
                Some(shape) => match (temper_core::cast::<Polygon>(shape.clone()), temper_core::cast::<MultiPolygon>(shape)) {
                    (Some(polygon), _) => polygon.locate(points[0].clone(), planar.clone()).to_string().to_string(),
                    (_, Some(polygons)) => polygons.locate(points[0].clone(), planar.clone()).to_string().to_string(),
                    _ => "not an area".to_string(),
                },
                None => "not an area".to_string(),
            };
            println!("feature {i} {where_}");
        }
        // end snippet
        return ExitCode::SUCCESS;
    }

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
