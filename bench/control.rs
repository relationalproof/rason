// Same digit-comma fast path in Rust. No serde_json code in this control.
#![feature(portable_simd)]
use std::hint::black_box;
use std::io::{self, Read, Write};
use std::simd::prelude::*;
use std::time::Instant;

fn space(mut s: &[u8]) -> &[u8] {
    while let [b' ' | b'\n' | b'\t' | b'\r', tail @ ..] = s {
        s = tail;
    }
    s
}

fn parse(input: &[u8]) -> Option<Vec<u8>> {
    let mut s = space(space(input).strip_prefix(b"[")?);
    let mut out = Vec::with_capacity(input.len() / 2);
    if !s.starts_with(b"]") {
        while s.len() >= 64 {
            let (digits, commas) = u8x32::from_slice(s).deinterleave(u8x32::from_slice(&s[32..]));
            let values = digits - u8x32::splat(b'0');
            if commas != u8x32::splat(b',') || values.simd_gt(u8x32::splat(9)).any() {
                break;
            }
            out.extend_from_slice(values.as_array());
            s = &s[64..];
        }
        loop {
            s = space(s);
            let mut number = 0u8;
            if let Some(rest) = s.strip_prefix(b"0") {
                s = rest;
            } else {
                if !s.first()?.is_ascii_digit() {
                    return None;
                }
                while let [c @ b'0'..=b'9', tail @ ..] = s {
                    number = number.checked_mul(10)?.checked_add(*c - b'0')?;
                    s = tail;
                }
            }
            out.push(number);
            s = space(s);
            if s.starts_with(b"]") {
                break;
            }
            s = s.strip_prefix(b",")?;
        }
    }
    space(s.strip_prefix(b"]")?).is_empty().then_some(out)
}

fn main() {
    let count: usize = std::env::args().nth(2).unwrap().parse().unwrap();
    let mut data = Vec::new();
    io::stdin().read_to_end(&mut data).unwrap();
    let input = data.as_slice();
    let Some(bytes) = parse(input) else {
        std::process::exit(1);
    };
    if count == 0 {
        io::stdout().write_all(&bytes).unwrap();
        return;
    }
    drop(bytes);
    let start = Instant::now();
    for _ in 0..count {
        black_box(parse(black_box(input)).unwrap());
    }
    let ns = start.elapsed().as_nanos();
    println!("{ns}");
}
