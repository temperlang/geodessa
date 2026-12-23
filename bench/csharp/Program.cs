// Times geodesic inverse problems in C#: Geodessa alone (see
// ../README.md for why). Run by scripts/bench.py:
//
//     dotnet build -c Release && dotnet bin/Release/net6.0/Bench.dll INPUTS SAMPLE_SECONDS SAMPLES

using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;

var problems = File.ReadAllLines(args[0])
    .Where(line => line.Trim().Length > 0)
    .Select(line => line.Split(' ').Select(x => double.Parse(x, CultureInfo.InvariantCulture)).ToArray())
    // Geodessa takes points, which callers hold, so they're made once.
    .Select(p => (new Geodessa.LatLon(p[0], p[1]), new Geodessa.LatLon(p[2], p[3])))
    .ToArray();
double sampleSeconds = double.Parse(args[1], CultureInfo.InvariantCulture);
int samples = int.Parse(args[2], CultureInfo.InvariantCulture);
var geod = Geodessa.GeodessaGlobal.Wgs84.Geodesic();

double Pass()
{
    double sum = 0;
    foreach (var (a, b) in problems) sum += geod.Inverse(a, b).S12;
    return sum;
}

double Sample(double seconds)
{
    var watch = Stopwatch.StartNew();
    long n = 0;
    double elapsed;
    do
    {
        Pass();
        n += problems.Length;
        elapsed = watch.Elapsed.TotalSeconds;
    } while (elapsed < seconds);
    return n / elapsed;
}

double checksum = Pass();
// A second for the JIT.
Sample(1.0);
var rates = Enumerable.Range(0, samples).Select(_ => Sample(sampleSeconds).ToString("F1", CultureInfo.InvariantCulture));
Console.WriteLine($"geodessa\t{checksum.ToString("R", CultureInfo.InvariantCulture)}\t{string.Join(",", rates)}");
