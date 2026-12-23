// Times geodesic inverse problems in C++: Geodessa alone (see
// ../README.md for why). Run by scripts/bench.py.

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <string>
#include <vector>

#include "geodessa/init.hpp"

int main(int argc, char** argv) {
  if (argc < 4) return 2;
  std::ifstream in(argv[1]);
  double sampleSeconds = std::atof(argv[2]);
  int samples = std::atoi(argv[3]);
  // Geodessa takes points, which callers hold, so they're made once.
  std::vector<std::pair<std::shared_ptr<geodessa::LatLon>, std::shared_ptr<geodessa::LatLon>>> problems;
  double a, b, c, d;
  while (in >> a >> b >> c >> d) problems.emplace_back(geodessa::LatLon::make(a, b), geodessa::LatLon::make(c, d));
  auto geod = geodessa::wgs84()->geodesic();
  auto pass = [&]() {
    double sum = 0;
    for (auto const& p : problems) sum += geod->inverse(p.first, p.second)->s12;
    return sum;
  };
  double checksum = pass();
  std::string rates;
  for (int i = 0; i < samples; i++) {
    auto start = std::chrono::steady_clock::now();
    long n = 0;
    double elapsed = 0;
    volatile double sink = 0;
    do {
      sink = sink + pass();
      n += static_cast<long>(problems.size());
      elapsed = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    } while (elapsed < sampleSeconds);
    char buf[64];
    std::snprintf(buf, sizeof buf, "%s%.1f", i ? "," : "", n / elapsed);
    rates += buf;
  }
  std::printf("geodessa\t%.17g\t%s\n", checksum, rates.c_str());
  return 0;
}
