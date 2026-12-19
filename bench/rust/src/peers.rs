//! Same typed targets as the serde_json driver. Both libraries also have
//! their own DOMs. Only the correctness run serializes the result.
use crate::github::{Borrowed, Owned};
use std::hint::black_box;
use std::io::{self, Write};
use std::time::Instant;

pub fn measure(mode: &str, data: &[u8], count: usize) {
    macro_rules! sonic {
        ($ty:ty) => {{
            let Ok(warm) = sonic_rs::from_slice::<$ty>(data) else {
                std::process::exit(1);
            };
            if count == 0 {
                io::stdout()
                    .lock()
                    .write_all(&sonic_rs::to_vec(&warm).unwrap())
                    .unwrap();
                return;
            }
            drop(warm);
            let start = Instant::now();
            for _ in 0..count {
                black_box(sonic_rs::from_slice::<$ty>(black_box(data)).unwrap());
            }
            start.elapsed().as_nanos()
        }};
    }

    // simd-json unescapes strings in place. Always restore the original
    // bytes, even when a fixture appears to contain no escapes.
    macro_rules! mutable {
        ($parse:expr) => {{
            let mut input = data.to_vec();
            let mut buffers = simd_json::Buffers::new(data.len());
            let Ok(warm) = $parse(&mut input, &mut buffers) else {
                std::process::exit(1);
            };
            if count == 0 {
                serde_json::to_writer(io::stdout().lock(), &warm).unwrap();
                return;
            }
            drop(warm);
            // The optional in-place control times only the parse and drop.
            // A fresh copy still precedes every iteration outside that timer.
            if mode.ends_with("-inplace") {
                let mut elapsed = std::time::Duration::ZERO;
                for _ in 0..count {
                    input.copy_from_slice(black_box(data));
                    let start = Instant::now();
                    black_box($parse(black_box(&mut input), &mut buffers).unwrap());
                    elapsed += start.elapsed();
                }
                println!("{}", elapsed.as_nanos());
                return;
            }
            let start = Instant::now();
            for _ in 0..count {
                input.copy_from_slice(black_box(data));
                black_box($parse(black_box(&mut input), &mut buffers).unwrap());
            }
            start.elapsed().as_nanos()
        }};
    }

    let ns = match mode.strip_suffix("-inplace").unwrap_or(mode) {
        "sonic-dom" => sonic!(sonic_rs::Value),
        "sonic-github" => sonic!(Owned),
        "sonic-github-borrow" => sonic!(Borrowed),
        "simd-dom" => mutable!(simd_json::to_owned_value_with_buffers),
        "simd-borrow" => mutable!(simd_json::to_borrowed_value_with_buffers),
        "simd-github" => mutable!(simd_json::serde::from_slice_with_buffers::<Owned>),
        "simd-github-borrow" => mutable!(simd_json::serde::from_slice_with_buffers::<Borrowed>),
        _ => std::process::exit(2),
    };
    println!("{ns}");
}
