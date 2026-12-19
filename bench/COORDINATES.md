# Parsing Canada and collecting binary64 coordinates

Rason ranked third in both runs on both files. Building a full index and
collecting doubles reached **2.54–3.34×** the throughput of serde_json.
simdjson led, followed by sonic-rs. Rason reached 61–65% of simdjson's
throughput.

The [index-only comparison](ARRAYS.md#six-library-comparison) measured
9.72× and 10.83× on Serde Canada. That workload preserves numeric tokens
for later use. The new measurements include access to every coordinate
as a double. Use these results for a consumer that needs all the numbers.
The two experiments used different binaries, so subtracting the times
would not isolate conversion cost.

## Throughput

Each cell is a run median in decimal input MB/s. The last column divides
Rason's throughput by serde_json's within the same run. The inputs differ
in byte length even though they yield identical vectors.

| File | Run | Rason | serde_json | simdjson | sonic-rs | simd-json | Go | Rason / serde_json |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Serde Canada | 42 | 954.7 | 286.0 | 1,533.8 | 1,226.3 | 525.1 | 79.2 | 3.34× |
| Serde Canada | 8259 | 967.9 | 292.8 | 1,483.9 | 1,247.2 | 531.4 | 80.5 | 3.31× |
| sonic-rs Canada | 42 | 959.2 | 378.3 | 1,548.9 | 1,228.8 | 524.9 | 79.2 | 2.54× |
| sonic-rs Canada | 8259 | 968.9 | 363.1 | 1,583.6 | 1,254.7 | 519.4 | 78.4 | 2.67× |

Rason took 2.33–2.36 ms on Serde Canada and 2.16–2.18 ms on sonic-rs
Canada. Pairing samples by round gave a median ratio of 3.18× on Serde
Canada and 2.59× on sonic-rs Canada. None of the 48 pairs reached 10×
relative to serde_json.

The [first run](results/coordinates-42.json) and [reverse run](results/coordinates-8259.json)
used the same four executables on logical CPU 8 of a Ryzen AI MAX+ 395.
Each run rotated through the six starting positions twice per file,
giving 12 samples per library per file and 288 timings overall. The seed
labels identify runs. The input bytes stay fixed. Each child warmed up
once and timed repeated parses from memory, targeting 40 ms per sample.
Calibration, input loading, checking and printing were outside the timer.

The [load guard](load_guard.py) retried 14 invocations in the first run
and 10 in the second. It rejects samples above 16 busy CPUs or below
75% child CPU share and allows up to 1,800 seconds for each sample.
The host was shared, so CPU frequency and contention could still vary.

## What each driver returns

Both [Canada inputs](PEERS.md#shared-datasets) contain one feature, a
polygon with 480 rings and 55,563 positions. Each driver parses the entire
file into its native DOM and collects every component under
`features[0].geometry.coordinates` into a fresh, contiguous vector of
111,126 doubles in source order. These drivers assume the fixture shape.
They do not validate GeoJSON or retain ring boundaries in the output.

- [Rason](src/coordinates.rt) indexes the original bytes, walks the
  coordinate subtree in preorder and calls `Document::as_f64` for every
  number. The [binary64 conversion](../API.md#finite-binary64-values)
  and vector construction are inside the timer.
- [serde_json, sonic-rs and simd-json](rust/src/coordinates.rs) build
  native DOMs. serde_json enables `float_roundtrip` to match the
  [reference](PEERS.md#correctness-checks). simd-json builds an owned
  DOM, reuses scratch buffers and restores its mutable input inside the
  timer.
- [simdjson](simdjson.cpp) uses its DOM API with reusable parser storage
  and padded input. [Go](go.go) uses `encoding/json` with dynamically
  typed members and normal garbage collection.

The shared output makes the result useful for consumers doing numerical
work. The libraries still differ in how much they allocate, what the DOM
retains and whether they reuse parser memory.

## Bitwise checks

With the iteration count set to zero, each driver writes the little-endian
bytes of every double. The [runner](peers.py) compares all 889,008 bytes
with [Python's reference](polygon.py) before timing a file. A different
length, order, rounding or sign of zero fails the check. Both files
produced the same SHA-256 digest across all six libraries.

```text
de8763002e24b45247a42f8f19552b30b855926d102b5fcb1d99f80916dea77b
```

A separate untimed probe includes a number outside the polygon, multiple
rings, `-0.0`, a subnormal and integer coordinates. The sonic-rs 0.5.12
DOM driver returned positive zero for `-0.0` in this probe. The other
five drivers preserved the sign. The runner records the sign separately
and rejects any other change in the probe.

The [rounding check](check_floats.py) constructs decimal strings with
integer arithmetic. It chooses adjacent binary64 values at every finite
exponent and samples the quarter, halfway and three-quarter positions.
The expected bit patterns include ties in both directions, signed zero
and transitions between exponents. All 24,564 signed cases matched Rason.

## Where the additional work goes

We counted user-space instructions and branches in a separate Linux
`perf stat` run. Each process read the input, warmed up once and ran 200
iterations on logical CPU 5. All counters ran for 100% of the requested
time. These counts include startup. The two modes use the same executable.

| Input | Mode | Instructions | Branches |
|---|---|---:|---:|
| Serde Canada | Index | 4,025,538,514 | 1,004,913,047 |
| Serde Canada | Index and collect doubles | 12,722,080,806 | 2,698,974,571 |
| sonic-rs Canada | Index | 4,025,482,970 | 1,004,903,656 |
| sonic-rs Canada | Index and collect doubles | 11,829,740,737 | 2,608,006,818 |

Collecting doubles raised total instructions to 3.16× and 2.94× the
index-only counts. This includes traversing the nodes, converting the
tokens, growing the vector and dropping it. A separate cycle profile
attributed about 65% of samples on each input to `coordinates::read`,
including inlined work.

### Twitter and CITM

On the same binary we sampled indexed parsing with `perf record` at
4,000 Hz over 1,700 iterations per file. The host was busy during profiling.
Percentages are approximate shares of user cycles attributed to each
symbol, including work inlined there. A dash indicates a share below
the 1% reporting threshold.

| File | Samples | Object reader | Long whitespace | Separate string reader |
|---|---:|---:|---:|---:|
| Serde Twitter | 2,028 | 54.61% | 14.17% | 7.86% |
| Serde CITM | 4,652 | 49.78% | 20.51% | — |
| sonic-rs Twitter | 1,466 | 53.96% | — | 13.42% |
| sonic-rs CITM | 2,462 | 63.44% | — | 1.48% |

The object reader includes key scanning. A small share in the separate
string function cannot establish a low total cost for strings. The
difference between the indented and compact files suggests measuring
whitespace handling separately from key and value decoding.

## Reproduce

Use revision `7c1a884` and the [peer build prerequisites](PEERS.md#reproduce).
The [host and compiler settings](README.md#measured-environment) also apply
here, with Rattle `3237c1496`, Rust 1.99.1, Go 1.27.3, GCC 16.2.1,
simdjson 5.2.0 and the [locked Rust dependencies](rust/Cargo.lock).
Run from the repository root.

```sh
./test.sh
bench/build-peers.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py
python3 bench/peers.py --coordinates --cpu 8 --max-busy 16 --busy-timeout 1800 --cycles 2 --ms 40 --seed 42 --out build/coordinates-42.json
python3 bench/peers.py --coordinates --cpu 8 --max-busy 16 --busy-timeout 1800 --cycles 2 --ms 40 --seed 8259 --reverse --out build/coordinates-8259.json
python3 bench/report.py --throughput build/coordinates-42.json build/coordinates-8259.json
```

The [audit tool](report.py) reconstructs input and output digests, checks
sample counts and recomputes throughput and ratios from the published
timings. It does not need the driver binaries.

```sh
python3 bench/report.py --throughput bench/results/coordinates-42.json bench/results/coordinates-8259.json
python3 bench/report.py bench/results/coordinates-42.json bench/results/coordinates-8259.json
python3 bench/report.py --reference simdjson bench/results/coordinates-42.json bench/results/coordinates-8259.json
```

For the hardware counters and sample profiles, choose an available CPU
and run the following after fetching the fixtures.

```sh
for file in serde-canada sonic-canada serde-twitter serde-citm_catalog sonic-twitter sonic-citm_catalog; do
  modes=document
  case "$file" in *-canada) modes="document coordinates" ;; esac
  for mode in $modes; do
    input="build/common/$file.json"
    profile="build/$file-$mode.perf"
    perf stat -x, -e instructions:u,branches:u -- taskset -c 5 bazel-bin/bench/rason_bench "$mode" 200 < "$input" >/dev/null
    perf record -e cycles:u -F 4000 -o "$profile" -- taskset -c 5 bazel-bin/bench/rason_bench "$mode" 1700 < "$input" >/dev/null
    perf report --stdio --no-children --percent-limit 1 -i "$profile"
  done
done
```
