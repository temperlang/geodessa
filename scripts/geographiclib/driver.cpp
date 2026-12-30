// GeographicLib's answers, one query per line on stdin, for fuzz.py;
// built by check.py against GeographicLib's own sources (MIT).
#include <GeographicLib/TransverseMercator.hpp>
#include <GeographicLib/PolarStereographic.hpp>
#include <GeographicLib/UTMUPS.hpp>
#include <GeographicLib/MGRS.hpp>
#include <iostream>
#include <sstream>
#include <cstdio>
#include <cmath>
#include <vector>
using namespace GeographicLib; using namespace std;
static double num(const string& s){ return strtod(s.c_str(), nullptr); }
int main(){
  string line;
  while (getline(cin, line)) {
    istringstream is(line); string cmd; is >> cmd; vector<string> a; string t; while (is >> t) a.push_back(t);
    try {
      char buf[512];
      if (cmd == "tm" || cmd == "tmr") {
        TransverseMercator tm(num(a[0]), num(a[1]), num(a[2]));
        double o1,o2,g,k;
        if (cmd == "tm") tm.Forward(num(a[3]), num(a[4]), num(a[5]), o1, o2, g, k);
        else tm.Reverse(num(a[3]), num(a[4]), num(a[5]), o1, o2, g, k);
        snprintf(buf, sizeof buf, "%.17g %.17g %.17g %.17g", o1, o2, g, k);
      } else if (cmd == "ps" || cmd == "psr") {
        PolarStereographic ps(num(a[0]), num(a[1]), num(a[2]));
        double o1,o2,g,k; bool n = a[3] == "1";
        if (cmd == "ps") ps.Forward(n, num(a[4]), num(a[5]), o1, o2, g, k);
        else ps.Reverse(n, num(a[4]), num(a[5]), o1, o2, g, k);
        snprintf(buf, sizeof buf, "%.17g %.17g %.17g %.17g", o1, o2, g, k);
      } else if (cmd == "utm") {
        int zone; bool n; double x,y,g,k;
        UTMUPS::Forward(num(a[0]), num(a[1]), zone, n, x, y, g, k, atoi(a[2].c_str()), a[3] == "1");
        snprintf(buf, sizeof buf, "%d %d %.17g %.17g %.17g %.17g", zone, int(n), x, y, g, k);
      } else if (cmd == "utmr") {
        double lat, lon, g, k;
        UTMUPS::Reverse(atoi(a[0].c_str()), a[1] == "1", num(a[2]), num(a[3]), lat, lon, g, k, a[4] == "1");
        snprintf(buf, sizeof buf, "%.17g %.17g %.17g %.17g", lat, lon, g, k);
      } else if (cmd == "mgrs") {
        string m;
        if (a[4] == "none") MGRS::Forward(atoi(a[0].c_str()), a[1] == "1", num(a[2]), num(a[3]), atoi(a[5].c_str()), m);
        else MGRS::Forward(atoi(a[0].c_str()), a[1] == "1", num(a[2]), num(a[3]), num(a[4]), atoi(a[5].c_str()), m);
        snprintf(buf, sizeof buf, "%s", m.c_str());
      } else if (cmd == "mgrsr") {
        int zone, prec; bool n; double x, y;
        MGRS::Reverse(a[0], zone, n, x, y, prec, a[1] == "1");
        snprintf(buf, sizeof buf, "%d %d %.17g %.17g %d", zone, int(n), x, y, prec);
      } else if (cmd == "check") { MGRS::Check(); snprintf(buf, sizeof buf, "ok"); }
      else snprintf(buf, sizeof buf, "ERR unknown");
      cout << buf << "\n";
    } catch (const exception& e) { cout << "ERR " << e.what() << "\n"; }
  }
}
