//! Extract polygon components through the DOM or a typed sequence visitor.
use crate::polygon::Collection;
use std::hint::black_box;
use std::io::{self, Write};
use std::time::Instant;

macro_rules! collect_polygon {
    ($tree:expr, $convert:ident) => {{
        let rings = &$tree["features"][0]["geometry"]["coordinates"];
        let mut values = Vec::new();
        for ring in rings.as_array().unwrap().iter() {
            for point in ring.as_array().unwrap().iter() {
                for component in point.as_array().unwrap().iter() {
                    values.push(component.$convert().unwrap());
                }
            }
        }
        values
    }};
}

fn measure(mut read: impl FnMut() -> Vec<f64>, count: usize) {
    let warm = read();
    if count == 0 {
        let mut out = io::BufWriter::new(io::stdout().lock());
        for value in warm {
            out.write_all(&value.to_le_bytes()).unwrap();
        }
        out.flush().unwrap();
        return;
    }
    drop(warm);
    let start = Instant::now();
    for _ in 0..count {
        black_box(read());
    }
    println!("{}", start.elapsed().as_nanos());
}

pub fn run(mode: &str, data: &[u8], count: usize) {
    match mode {
        "polygon" => measure(
            || {
                serde_json::from_slice::<Collection>(black_box(data))
                    .unwrap()
                    .components()
            },
            count,
        ),
        "sonic-polygon" => measure(
            || {
                sonic_rs::from_slice::<Collection>(black_box(data))
                    .unwrap()
                    .components()
            },
            count,
        ),
        "coordinates" => measure(
            || {
                let root: serde_json::Value = serde_json::from_slice(black_box(data)).unwrap();
                collect_polygon!(root, as_f64)
            },
            count,
        ),
        "sonic-coordinates" => measure(
            || {
                use sonic_rs::{JsonContainerTrait, JsonValueTrait};
                let root: sonic_rs::Value = sonic_rs::from_slice(black_box(data)).unwrap();
                collect_polygon!(root, as_f64)
            },
            count,
        ),
        "simd-coordinates" | "simd-polygon" => {
            use simd_json::prelude::*;
            let mut input = data.to_vec();
            let mut buffers = simd_json::Buffers::new(data.len());
            measure(
                || {
                    input.copy_from_slice(black_box(data));
                    if mode == "simd-polygon" {
                        return simd_json::serde::from_slice_with_buffers::<Collection>(
                            &mut input,
                            &mut buffers,
                        )
                        .unwrap()
                        .components();
                    }
                    let root =
                        simd_json::to_owned_value_with_buffers(&mut input, &mut buffers).unwrap();
                    collect_polygon!(root, cast_f64)
                },
                count,
            )
        }
        _ => std::process::exit(2),
    }
}
