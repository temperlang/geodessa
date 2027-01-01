// A tour of Geodessa, from C++: `geo`, a small command that measures the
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

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

#include "geodessa/init.hpp"

using geodessa::BoundingBox;
using geodessa::FeatureCollection;
using geodessa::GeodesicEdgeModel;
using geodessa::InvalidCoordinate;
using geodessa::InvalidGeoJson;
using geodessa::LatLon;
using geodessa::MultiPolygon;
using geodessa::Polygon;
using geodessa::Sphere;
using geodessa::dmsSeconds;
using geodessa::wgs84;

static char const usage[] = "usage: geo FROM TO | geo --area POINT POINT POINT... | geo --geojson GEOJSON POINT | geo --simplify METERS GEOJSON | geo --clip SOUTHWEST NORTHEAST GEOJSON\n";

// A number, as printf formats it.
static std::string format(char const * spec, double x) {
  char text[64];
  std::snprintf(text, sizeof text, spec, x);
  return text;
}

// A point as degrees, minutes, and seconds, to a tenth of a second.
static std::string dms(std::shared_ptr<LatLon> const & point) {
  return geodessa::formatLatitude(point->lat, dmsSeconds(), 1).str() + " " +
         geodessa::formatLongitude(point->lon, dmsSeconds(), 1).str();
}

int main(int argc, char ** argv) {
  std::vector<std::string> args(argv + 1, argv + argc);
  bool area = !args.empty() && args[0] == "--area";
  bool geojson = !args.empty() && args[0] == "--geojson";
  bool simplify = !args.empty() && args[0] == "--simplify";
  bool clip = !args.empty() && args[0] == "--clip";
  // How many arguments each option takes, with the option.
  std::size_t wanted = geojson || simplify ? 3 : clip ? 4 : 0;
  // The coordinate strings, from and to.
  std::size_t from = std::min(args.size(), geojson ? 2 : area || clip ? 1 : simplify ? args.size() : 0);
  std::size_t to = clip ? std::min<std::size_t>(3, args.size()) : args.size();
  std::vector<std::string> texts(args.begin() + from, args.begin() + to);
  if (wanted ? args.size() != wanted : area ? texts.size() < 3 : texts.size() != 2) {
    std::cerr << usage;
    return 2;
  }

  // snippet: parse
  // Coordinate strings in any common form: decimal degrees, degrees and
  // minutes, or degrees, minutes, and seconds, with hemisphere letters or
  // signs. A mistake says why and where, in code points. Temper's errors
  // come back in an Expected, the error or the value.
  auto points = std::make_shared<std::vector<std::shared_ptr<LatLon>>>();
  for (auto const & text : texts) {
    auto parsed = geodessa::parseLatLon(text);
    if (!parsed.has_value()) {
      auto error = std::dynamic_pointer_cast<InvalidCoordinate>(parsed.error());
      std::cerr << "geo: " << error->message.str() << "\n  " << text << "\n  "
                << std::string(error->position, ' ') << "^\n";
      return 2;
    }
    points->push_back(parsed.value());
  }
  // end snippet

  if (geojson) {
    // snippet: geojson
    // GeoJSON, checked by RFC 7946's rules, with the path of any problem;
    // its bounding box, across the antimeridian when that's narrower; and
    // where the point is in each feature's polygons, their edges straight
    // in longitude and latitude, as GeoJSON's are.
    auto parsed = geodessa::parseGeoJson(args[1]);
    if (!parsed.has_value()) {
      auto error = std::dynamic_pointer_cast<InvalidGeoJson>(parsed.error());
      std::cerr << "geo: " << error->toString().str() << "\n";
      return 2;
    }
    auto collection = std::dynamic_pointer_cast<FeatureCollection>(parsed.value());
    if (!collection) {
      std::cerr << "geo: not a feature collection\n";
      return 2;
    }
    auto planar = geodessa::planarEdges();
    auto box = geodessa::geoJsonBounds(collection, planar, true);
    std::cout << "bbox      " << (box ? dms(box->southWest) + " to " + dms(box->northEast) : "none") << "\n";
    auto const & features = *collection->features;
    for (std::size_t i = 0; i < features.size(); i++) {
      auto shape = features[i]->geometry;
      std::string where = "not an area";
      if (auto polygon = std::dynamic_pointer_cast<Polygon>(shape)) {
        where = polygon->locate((*points)[0], planar)->toString().str();
      } else if (auto polygons = std::dynamic_pointer_cast<MultiPolygon>(shape)) {
        where = polygons->locate((*points)[0], planar)->toString().str();
      }
      std::cout << "feature " << i << " " << where << "\n";
    }
    // end snippet
    return 0;
  }

  if (simplify || clip) {
    // A tolerance that isn't a number is NaN, which simplification refuses.
    double tolerance = std::nan("");
    if (simplify && !args[1].empty()) {
      char * end = nullptr;
      double x = std::strtod(args[1].c_str(), &end);
      if (*end == '\0') tolerance = x;
    }
    // snippet: simplify
    // GeoJSON simplified, dropping positions within so many meters of the
    // geodesics that replace them, or clipped to a box, its edges straight
    // in longitude and latitude, as GeoJSON's are.
    auto shape = geodessa::parseGeoJson(args.back());
    if (shape.has_value()) {
      shape = simplify ? geodessa::simplifyGeoJson(shape.value(), tolerance, GeodesicEdgeModel::make(wgs84()->geodesic()))
                       : geodessa::clipGeoJson(shape.value(), BoundingBox::make((*points)[0], (*points)[1]),
                                               geodessa::planarEdges());
    }
    if (!shape.has_value()) {
      // GeoJSON's mistakes say where, as their toString gives them.
      auto invalid = std::dynamic_pointer_cast<InvalidGeoJson>(shape.error());
      std::cerr << "geo: " << (invalid ? invalid->toString() : shape.error()->get_message()).str() << "\n";
      return 2;
    }
    std::cout << geodessa::formatGeoJson(shape.value()).value().str() << "\n";
    // end snippet
    return 0;
  }

  auto geod = wgs84()->geodesic();
  if (area) {
    // snippet: area
    // A polygon's area and perimeter, its edges geodesics;
    // counterclockwise is positive.
    auto polygon = geod->polygonArea(points);
    std::cout << "area      " << format("%.3f", polygon->area / 1e6) << " km²\n";
    std::cout << "perimeter " << format("%.3f", polygon->perimeter / 1e3) << " km, " << polygon->count
              << " points\n";
    // end snippet
    return 0;
  }

  // snippet: inverse
  // The geodesic, the rhumb line, and a sphere's great circle, from
  // one point to the other: distances in meters, azimuths in degrees
  // clockwise from north.
  auto start = (*points)[0];
  auto end = (*points)[1];
  auto line = geod->inverse(start, end);
  auto rhumb = wgs84()->rhumb()->inverse(start, end);
  double sphere = Sphere::make(wgs84()->meanRadius)->distance(start, end);
  std::cout << "from      " << dms(start) << "\n";
  std::cout << "to        " << dms(end) << "\n";
  std::cout << "geodesic  " << format("%.3f", line->s12) << " m, azimuth " << format("%.5f", line->azi1)
            << "° to " << format("%.5f", line->azi2) << "°\n";
  std::cout << "rhumb     " << format("%.3f", rhumb->s12) << " m, azimuth " << format("%.5f", rhumb->azi12) << "°\n";
  std::cout << "sphere    " << format("%.3f", sphere) << " m, "
            << format("%+.3f", (sphere - line->s12) / line->s12 * 100) << "%\n";
  // end snippet
  return 0;
}
