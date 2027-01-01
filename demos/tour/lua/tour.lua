-- A tour of Geodessa, from Lua: `geo`, a small command that measures the
-- Earth.
--
-- Given two points, as coordinate strings, it prints the geodesic between
-- them (the shortest path on the WGS84 ellipsoid), the rhumb line (one
-- heading all the way), and the great circle on a sphere of the same mean
-- radius, for comparison. Given `--area` and three or more points, it
-- prints the area and perimeter of the polygon they make, with geodesic
-- edges.
-- Given `--geojson`, a GeoJSON feature collection, and a point, it
-- prints the collection's bounding box, and where the point is in each
-- feature's polygons. Given `--simplify`, a tolerance in meters, and
-- GeoJSON, it prints the GeoJSON simplified within that tolerance along
-- the ground; given `--clip`, a box's south-west and north-east corners,
-- and GeoJSON, the part of the GeoJSON in the box.
--
-- The same program exists for each language Geodessa supports, and they
-- all print the same text for the same arguments. See demos/README.md for
-- how to run them.

local geodessa = require("geodessa")
local temper = require("temper-core")
local wgs84, dmsSeconds = geodessa.wgs84, geodessa.dmsSeconds

local usage = "usage: geo FROM TO | geo --area POINT POINT POINT... | geo --geojson GEOJSON POINT | geo --simplify METERS GEOJSON | geo --clip SOUTHWEST NORTHEAST GEOJSON\n"

-- A point as degrees, minutes, and seconds, to a tenth of a second.
local function dms(point)
  return geodessa.formatLatitude(point.lat, dmsSeconds, 1) .. " " .. geodessa.formatLongitude(point.lon, dmsSeconds, 1)
end

local args = { ... }
local area = args[1] == "--area"
local geojson = args[1] == "--geojson"
local simplify = args[1] == "--simplify"
local clip = args[1] == "--clip"
-- How many arguments each option takes, with the option.
local wanted = ({ ["--geojson"] = 3, ["--simplify"] = 3, ["--clip"] = 4 })[args[1]]
local texts = {}
local first, last = 1, #args
if geojson then
  first = 3
elseif clip then
  first, last = 2, 3
elseif simplify then
  first = #args + 1
elseif area then
  first = 2
end
for i = first, last do
  texts[#texts + 1] = args[i]
end
if (wanted and #args ~= wanted) or (area and #texts < 3) or (not wanted and not area and #texts ~= 2) then
  io.stderr:write(usage)
  os.exit(2)
end

-- snippet: parse
-- Coordinate strings in any common form: decimal degrees, degrees and
-- minutes, or degrees, minutes, and seconds, with hemisphere letters or
-- signs. A mistake says why and where, in code points. Temper's errors
-- are thrown as values, which pcall gives back.
local points = {}
for _, text in ipairs(texts) do
  local ok, result = pcall(geodessa.parseLatLon, text)
  if ok then
    points[#points + 1] = result
  elseif temper.instance_of(result, geodessa.InvalidCoordinate) then
    io.stderr:write("geo: ", result.message, "\n  ", text, "\n  ", (" "):rep(result.position), "^\n")
    os.exit(2)
  else
    error(result, 0)
  end
end
-- end snippet

if geojson then
  -- snippet: geojson
  -- GeoJSON, checked by RFC 7946's rules, with the path of any problem;
  -- its bounding box, across the antimeridian when that's narrower; and
  -- where the point is in each feature's polygons, their edges straight
  -- in longitude and latitude, as GeoJSON's are.
  local ok, collection = pcall(geodessa.parseGeoJson, args[2])
  if not ok then
    if not temper.instance_of(collection, geodessa.InvalidGeoJson) then error(collection, 0) end
    io.stderr:write("geo: ", collection:toString(), "\n")
    os.exit(2)
  end
  if not temper.instance_of(collection, geodessa.FeatureCollection) then
    io.stderr:write("geo: not a feature collection\n")
    os.exit(2)
  end
  local planar = geodessa.planarEdges
  local box = geodessa.geoJsonBounds(collection, planar, true)
  print(box and ("bbox      " .. dms(box.southWest) .. " to " .. dms(box.northEast)) or "bbox      none")
  for i, feature in ipairs(collection.features) do
    local shape = feature.geometry
    local where = "not an area"
    if temper.instance_of(shape, geodessa.Polygon) or temper.instance_of(shape, geodessa.MultiPolygon) then
      where = shape:locate(points[1], planar):toString()
    end
    print(("feature %d %s"):format(i - 1, where))
  end
  -- end snippet
  os.exit(0)
end

if simplify or clip then
  -- A tolerance that isn't a number is NaN, which simplification refuses.
  local tolerance = simplify and tonumber(args[2]) or 0 / 0
  -- snippet: simplify
  -- GeoJSON simplified, dropping positions within so many meters of the
  -- geodesics that replace them, or clipped to a box, its edges straight
  -- in longitude and latitude, as GeoJSON's are.
  local ok, shape = pcall(function()
    local shape = geodessa.parseGeoJson(args[#args])
    if simplify then
      return geodessa.simplifyGeoJson(shape, tolerance, geodessa.GeodesicEdgeModel(wgs84:geodesic()))
    end
    return geodessa.clipGeoJson(shape, geodessa.BoundingBox(points[1], points[2]), geodessa.planarEdges)
  end)
  if not ok then
    for _, kind in ipairs({ geodessa.InvalidGeoJson, geodessa.InvalidTolerance, geodessa.InvalidClip }) do
      if temper.instance_of(shape, kind) then
        io.stderr:write("geo: ", shape:toString(), "\n")
        os.exit(2)
      end
    end
    error(shape, 0)
  end
  print(geodessa.formatGeoJson(shape))
  -- end snippet
  os.exit(0)
end

local geod = wgs84:geodesic()
if area then
  -- snippet: area
  -- A polygon's area and perimeter, its edges geodesics;
  -- counterclockwise is positive.
  local polygon = geod:polygonArea(points)
  print(("area      %.3f km²"):format(polygon.area / 1e6))
  print(("perimeter %.3f km, %d points"):format(polygon.perimeter / 1e3, polygon.count))
  -- end snippet
  os.exit(0)
end

-- snippet: inverse
-- The geodesic, the rhumb line, and a sphere's great circle, from
-- one point to the other: distances in meters, azimuths in degrees
-- clockwise from north.
local start, finish = points[1], points[2]
local line = geod:inverse(start, finish)
local rhumb = wgs84:rhumb():inverse(start, finish)
local sphere = geodessa.Sphere(wgs84.meanRadius):distance(start, finish)
print("from      " .. dms(start))
print("to        " .. dms(finish))
print(("geodesic  %.3f m, azimuth %.5f° to %.5f°"):format(line.s12, line.azi1, line.azi2))
print(("rhumb     %.3f m, azimuth %.5f°"):format(rhumb.s12, rhumb.azi12))
print(("sphere    %.3f m, %+.3f%%"):format(sphere, (sphere - line.s12) / line.s12 * 100))
-- end snippet
