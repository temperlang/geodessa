-- Times geodesic inverse problems in Lua: Geodessa alone, as Lua has no
-- usual geodesic library to compare with. Run by scripts/bench.py from
-- this directory; see ../README.md. Times are the process's CPU time
-- (os.clock), as plain Lua has no finer wall clock; the bench is
-- single-threaded, so they match closely.
--
--     lua bench.lua INPUTS SAMPLE_SECONDS SAMPLES

package.path = "../../temper.out/lua/?/init.lua;../../temper.out/lua/?.lua;" .. package.path

local geodessa = require("geodessa")
local wgs84, LatLon = geodessa.wgs84, geodessa.LatLon

local inputs, sampleSeconds, samples = arg[1], tonumber(arg[2]), tonumber(arg[3])
local problems = {}
for line in io.lines(inputs) do
  local p = {}
  for x in string.gmatch(line, "%S+") do p[#p + 1] = tonumber(x) end
  -- Geodessa takes points, which callers hold, so they're made once.
  if #p == 4 then problems[#problems + 1] = { LatLon(p[1], p[2]), LatLon(p[3], p[4]) } end
end

local geod = wgs84:geodesic()

local function pass()
  local sum = 0.0
  for i = 1, #problems do
    local p = problems[i]
    sum = sum + geod:inverse(p[1], p[2]).s12
  end
  return sum
end

local function sample(seconds)
  local start = os.clock()
  local n = 0
  local elapsed
  repeat
    pass()
    n = n + #problems
    elapsed = os.clock() - start
  until elapsed >= seconds
  return n / elapsed
end

local checksum = pass()
local rates = {}
for i = 1, samples do rates[i] = string.format("%.1f", sample(sampleSeconds)) end
print("geodessa\t" .. string.format("%.17g", checksum) .. "\t" .. table.concat(rates, ","))
