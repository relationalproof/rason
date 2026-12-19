# Decoding a GitHub response into structs

See [generated Git Tree decoders](DERIVE.md) for the follow-up with
Rattle derives and single-pass unsigned integers.

The [Git Trees response](https://api.github.com/repos/simdjson/simdjson/git/trees/25783549e0da9d2a0e63ea8dc8d872b86a546726?recursive=1)
has 929 entries. Every decoder reads the top-level SHA, URL, entry list and
truncation flag. Each entry contains a path, mode, type, SHA and URL. The
size field occurs in 829 entries. It is an optional unsigned 64-bit integer.

- **Owned** uses Rason `String`, serde_json with derived `String` fields,
  and Go `encoding/json` with a tagged struct.
- **Borrowed** uses Rason `direct::Text` and serde_json with
  `#[serde(borrow)] Cow<'a, str>`. Both borrow raw strings and own decoded
  escapes. Go is only measured in the owned group.
- **Before** uses the Rason direct decoder from `68e2a82`, with the same
  field types. That revision scans every key and constructs a temporary
  `Value` for unknown fields. The newer decoder reuses up to eight previous
  keys and uses a discard sink on unknown fields. Only `extended` contains
  unknown fields.

The [current Rattle](src/github.rt), [Rust](rust/src/github.rs) and [Go](go.go)
drivers serialize every decoded field for an untimed comparison with
Python. Absent sizes become null. Additional fields are intentionally
excluded from this schema. Boundary checks cover null, zero and the
maximum u64. In these archived runs Rust and Rason rejected 20 invalid
examples per ownership mode, including duplicate fields, missing keys,
overflow and broken syntax. The [current suite](HEADERS.md) adds 42
mutations of a repeated key and its surrounding syntax. Go permits missing
fields and duplicate keys. The comparison uses valid documents common to
all drivers.

## Inputs and method

[The runner](github.py) reads the [pinned fixture](documents.py) and
generates four variants. Compact JSON removes indentation. Shuffled
JSON randomizes field order within each entry of the compact input.
Escaped JSON replaces a letter of the path key and URL prefixes with
Unicode escapes. Extended JSON adds one nested unknown object per entry.
The seeds affect only shuffled order. Other cases are repeats on identical
bytes. Compare layouts by latency as well as MB/s since lengths vary.

Each sample reads the same document repeatedly on logical CPU 8. Parsing
includes fresh result construction and disposal in Rattle and Rust.
Go uses normal GC and `runtime.KeepAlive`. The runner targets 75 ms per
sample and rotates order for 12 rounds per run. Process setup, I/O,
warming, calibration and correctness checks are outside the timers.
See [host and toolchain](README.md#measured-environment). Measurements
use revision `adc3053` with the same serde_json version and Serde derives.
The [dynamic tree comparison](DOCUMENTS.md) times a different output type.

## Reproduce

Use the [build prerequisites](README.md#reproduce) from the repository root.
For the optional prior driver, use an unused sibling worktree name.

```sh
./test.sh
bench/build.sh
cargo test --manifest-path bench/rust/Cargo.toml --locked --target-dir build/serde
git worktree add --detach ../rason-direct-before 68e2a82
(cd ../rason-direct-before && ./build.sh build //bench:rason_bench)
cp ../rason-direct-before/bazel-bin/bench/rason_bench build/gh-direct
git worktree remove ../rason-direct-before
for seed in 42 8259; do
    python3 bench/github.py --cpu 8 --rounds 12 --ms 75 --seed "$seed" \
        --before build/gh-direct --out "build/github-$seed.json"
done
```

Omit the worktree steps and `--before` to compare only current parsers.
Audit the archived [first](results/github-42.json) and
[second](results/github-8259.json) runs with Python. A fresh checkout
needs network access to cache the pinned response.

```sh
python3 bench/report.py bench/results/github-{42,8259}.json
python3 bench/report.py --reference before bench/results/github-{42,8259}.json
```

## Results

The first four numeric columns show decimal input MB/s for seed 42.
The ratios are serde_json median time per document divided by Rason
median time per document. Dashes indicate the absence of a borrowing
Go implementation.

| Layout | Rason | Rust | Go | Before | Ratio 42 | Ratio 8259 |
|---|---:|---:|---:|---:|---:|---:|
| `owned/original` | 2,498.5 | 1,022.6 | 525.5 | 2,195.5 | 2.44× | 2.45× |
| `owned/compact` | 2,566.3 | 897.6 | 457.1 | 2,225.9 | 2.86× | 2.89× |
| `owned/shuffled` | 1,745.3 | 716.3 | 372.9 | 1,786.9 | 2.44× | 2.48× |
| `owned/escaped` | 2,038.4 | 812.5 | 341.2 | 1,857.5 | 2.51× | 2.51× |
| `owned/extended` | 2,076.0 | 908.7 | 420.3 | 1,253.0 | 2.28× | 2.30× |
| `borrowed/original` | 2,755.3 | 1,466.5 | – | 2,342.7 | 1.88× | 1.88× |
| `borrowed/compact` | 2,900.4 | 1,361.4 | – | 2,453.1 | 2.13× | 2.16× |
| `borrowed/shuffled` | 1,785.9 | 1,117.5 | – | 1,831.6 | 1.60× | 1.59× |
| `borrowed/escaped` | 2,195.6 | 1,038.7 | – | 1,955.8 | 2.11× | 2.14× |
| `borrowed/extended` | 2,285.6 | 1,254.6 | – | 1,316.5 | 1.82× | 1.78× |

For the original 278,910 bytes, seed 42 took about 112 µs in the owned
Rattle path, 273 µs in owned Rust and 531 µs in Go. The borrowing paths
took 101 µs in Rattle and 190 µs in Rust. Across all ten cases, none of
the 24 paired samples per case reached 10× against the corresponding
typed serde_json parser.

Relative to the first Rason direct decoder, borrowed throughput rose
17–18% for the original ordering and 70–74% for the extended case.
The extended comparison combines key reuse with the ability to discard
a value without constructing it. Random key order reduced throughput
by 2–5% against the earlier Rason implementation. The key slots live
for one decode and never retain data across calls.

A separate four-round experiment built a vector of 32-byte masks for
quotes, backslashes and control bytes before reading each document.
Including that pass, the original response dropped from 2,265 to
2,042 MB/s for owned strings and from 2,802 to 2,736 MB/s for borrowed
strings. The implementation retains on-demand SIMD scanning. This
exploratory variant is outside the archived runs and covers string
boundaries only.
