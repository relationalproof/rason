#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
./build.sh build //bench:rason_bench
RUSTFLAGS="-C target-cpu=native" cargo build --release --locked --manifest-path bench/rust/Cargo.toml --target-dir build/serde
rustc +nightly-2026-08-15 --edition=2024 -O -C target-feature=+avx2 -C lto -C codegen-units=1 \
    bench/control.rs -o build/byte-control
go build -o build/go-bench bench/go.go
