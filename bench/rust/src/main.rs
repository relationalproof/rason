#[cfg(feature = "peers")]
mod coordinates;
mod github;
#[cfg(feature = "peers")]
mod peers;
#[cfg(feature = "peers")]
mod polygon;
use serde_json::{Value, from_slice, to_vec};
use std::hint::black_box;
use std::io::{self, Read, Write};
use std::time::Instant;

fn main() {
    let mut args = std::env::args().skip(1);
    let mode = args.next().unwrap();
    let count: usize = args.next().unwrap().parse().unwrap();
    let mut data = Vec::new();
    io::stdin().read_to_end(&mut data).unwrap();
    let input = data.as_slice();
    let ns = match mode.as_str() {
        "github" => return github::measure::<github::Owned>(input, count),
        "github-borrow" => return github::measure::<github::Borrowed>(input, count),
        "bytes" => {
            let Ok(bytes) = from_slice::<Vec<u8>>(input) else {
                std::process::exit(1);
            };
            if count == 0 {
                io::stdout().write_all(&bytes).unwrap();
                return;
            }
            drop(bytes);
            let start = Instant::now();
            for _ in 0..count {
                black_box(from_slice::<Vec<u8>>(black_box(input)).unwrap());
            }
            start.elapsed().as_nanos()
        }
        "parse" | "write" => {
            let tree: Value = from_slice(input).unwrap();
            let encoded = to_vec(&tree).unwrap();
            if count == 0 {
                io::stdout().write_all(&encoded).unwrap();
                return;
            }
            drop(encoded);
            if mode == "parse" {
                drop(tree);
                let start = Instant::now();
                for _ in 0..count {
                    black_box(from_slice::<Value>(black_box(input)).unwrap());
                }
                start.elapsed().as_nanos()
            } else {
                let start = Instant::now();
                for _ in 0..count {
                    black_box(to_vec(black_box(&tree)).unwrap());
                }
                start.elapsed().as_nanos()
            }
        }
        #[cfg(feature = "peers")]
        "coordinates" | "simd-coordinates" | "sonic-coordinates" | "polygon" | "sonic-polygon"
        | "simd-polygon" => {
            return coordinates::run(&mode, input, count);
        }
        #[cfg(feature = "peers")]
        _ => return peers::measure(&mode, input, count),
        #[cfg(not(feature = "peers"))]
        _ => std::process::exit(2),
    };
    println!("{ns}");
}
