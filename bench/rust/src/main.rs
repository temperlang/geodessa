//! Times geodesic inverse problems in Rust: Geodessa alone (see
//! ../README.md for why). Run by scripts/bench.py:
//!
//!     cargo build --release && target/release/bench INPUTS SAMPLE_SECONDS SAMPLES

use std::time::Instant;

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let text = std::fs::read_to_string(&args[1]).expect("inputs");
    let sample_seconds: f64 = args[2].parse().expect("seconds");
    let samples: usize = args[3].parse().expect("samples");
    // Geodessa takes points, which callers hold, so they're made once.
    let problems: Vec<(geodessa::LatLon, geodessa::LatLon)> = text
        .lines()
        .filter(|line| !line.trim().is_empty())
        .map(|line| {
            let v: Vec<f64> = line.split_whitespace().map(|x| x.parse().expect("number")).collect();
            (geodessa::LatLon::new(v[0], v[1]), geodessa::LatLon::new(v[2], v[3]))
        })
        .collect();
    let geod = geodessa::wgs84().geodesic();
    let pass = || problems.iter().map(|(a, b)| geod.inverse(a.clone(), b.clone()).s12()).sum::<f64>();
    let checksum = pass();
    let sample = || {
        let start = Instant::now();
        let mut n = 0;
        loop {
            std::hint::black_box(pass());
            n += problems.len();
            let elapsed = start.elapsed().as_secs_f64();
            if elapsed >= sample_seconds {
                return n as f64 / elapsed;
            }
        }
    };
    let rates: Vec<String> = (0..samples).map(|_| format!("{:.1}", sample())).collect();
    println!("geodessa\t{checksum:?}\t{}", rates.join(","));
}
