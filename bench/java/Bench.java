// Times geodesic inverse problems in Java: Geodessa alone (see
// ../README.md for why). Run by scripts/bench.py, which compiles it
// with the Java that `temper build -b java` generates at the repo's top.

import geodessa.Geodesic;
import geodessa.GeodessaGlobal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public final class Bench {
  public static void main(String[] args) throws Exception {
    List<double[]> problems = new ArrayList<>();
    for (String line : Files.readAllLines(Path.of(args[0]))) {
      if (line.isBlank()) continue;
      String[] parts = line.trim().split(" ");
      double[] p = new double[4];
      for (int i = 0; i < 4; i++) p[i] = Double.parseDouble(parts[i]);
      problems.add(p);
    }
    double sampleSeconds = Double.parseDouble(args[1]);
    int samples = Integer.parseInt(args[2]);
    Geodesic geod = GeodessaGlobal.wgs84.geodesic();
    double checksum = pass(geod, problems);
    // A second for the JIT.
    sample(geod, problems, 1.0);
    StringBuilder rates = new StringBuilder();
    for (int i = 0; i < samples; i++) {
      if (i > 0) rates.append(',');
      rates.append(String.format(java.util.Locale.ROOT, "%.1f", sample(geod, problems, sampleSeconds)));
    }
    System.out.println("geodessa\t" + checksum + "\t" + rates);
  }

  static double pass(Geodesic geod, List<double[]> problems) {
    double sum = 0;
    for (double[] p : problems) sum += geod.inverse(p[0], p[1], p[2], p[3]).s12;
    return sum;
  }

  static volatile double sink;

  static double sample(Geodesic geod, List<double[]> problems, double seconds) {
    long start = System.nanoTime();
    long n = 0;
    double elapsed;
    do {
      sink += pass(geod, problems);
      n += problems.size();
      elapsed = (System.nanoTime() - start) / 1e9;
    } while (elapsed < seconds);
    return n / elapsed;
  }
}
