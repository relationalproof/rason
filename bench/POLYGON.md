# Direct polygon decoding into a flat vector

This report measures the original array visitor. The [fixed-point
follow-up](FIXED.md) repeats the comparison with faster direct conversion.

On both Canada files in both runs, simdjson On-Demand led and Rason's
direct decoder ranked second. The direct path delivered **25–31% more
throughput** than constructing a Rason index and extracting the same
doubles in the same comparison. It reached 1.29–1.69× the throughput
of typed serde_json and 1.07–1.18× that of typed sonic-rs.

The [previous comparison](COORDINATES.md) required each library to build
a DOM. Here all six libraries can use a known schema. This also speeds
up the competing drivers, so the old ratios do not transfer to this task.

## Full extraction

Each cell is median decimal input MB/s. Direct and Indexed are the
two Rason paths. Compare within each row. Runs 42 and 8259 use the
same files and executables with opposite starting orders.

| File | Run | Direct | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Serde | 42 | 1,142.2 | 883.4 | 677.6 | 1,749.5 | 1,066.7 | 979.2 | 226.9 |
| Serde | 8259 | 995.4 | 794.9 | 615.7 | 1,592.3 | 930.9 | 890.0 | 191.1 |
| sonic-rs | 42 | 1,119.0 | 853.4 | 865.0 | 1,718.4 | 1,013.9 | 979.8 | 206.5 |
| sonic-rs | 8259 | 1,007.6 | 768.0 | 747.9 | 1,548.0 | 856.4 | 886.6 | 183.2 |

The direct decoder beat the indexed path in 55 of 56 same-round pairs,
serde_json in 55, sonic-rs in 49, simd-json in 53, Go in all 56 and
simdjson in one. None of the pairs reached 10× against serde_json.
The two Canada files represent the same geometry. These results give
little information about other schemas or workloads dominated by text.

In the [first](results/polygon-42.json) and [reverse](results/polygon-8259.json)
runs the seven drivers rotated through every position twice per input.
That gave 14 samples per driver per file per run and 392 timings in all.
The [load guard](load_guard.py) retried 43 invocations in the first run
and 164 in the second. Throughput fell for all seven paths in the second
run. Host conditions varied enough to make cross-run comparisons unreliable.

All measurements used logical CPU 8 on a shared machine. A fresh child
warmed up once before timing repeated operations on in-memory data,
targeting 40 ms per sample. Calibration, input loading, result checking
and output were outside the timers. The guard retried invocations above
16 active CPUs or below 75% child CPU share, allowing up to 1,800 seconds
per sample. It does not control frequency, caches or other processes.

## What each driver does

The [Canada inputs](PEERS.md#shared-datasets) each contain a single
feature with 480 rings, 55,563 positions and 111,126 numbers. Every
timed iteration starts with the complete JSON bytes and returns one
contiguous vector of binary64 values in ring, position and component
order. Ring boundaries are discarded. These are extraction benchmarks
on known inputs. They do not test full GeoJSON conformance.

- [Rason](src/polygon.rt) derives decoders for the outer records and
  uses [array visitors](../API.md#visit-an-array-without-a-temporary-vector)
  for the polygon. Each position appends to one shared vector and must
  contribute exactly two numbers. The parser still recognizes the JSON
  number and calls Rattle's binary64 parser on the validated token.
  The separate [indexed control](src/coordinates.rt) builds a complete
  `Document`, then visits the coordinate subtree. It assumes the known
  array shape.
- [serde_json, sonic-rs and simd-json](rust/src/polygon.rs) use the
  same derived records and Serde sequence visitor. A seed lends the
  vector to each ring. Each position decodes as `[f64; 2]` on the stack.
  serde_json enables `float_roundtrip`. simd-json reuses scratch buffers
  and restores its mutable input inside the timer.
- [simdjson](simdjson.cpp) uses On-Demand with padded input and a
  reusable parser. It visits each member, consumes unknown values,
  checks the pair width and verifies the end of the document.
- [Go](go.go) uses `encoding/json` to unmarshal the selected fields
  into structs with a slice of rings of fixed-size pairs. It then
  flattens the pairs into the output slice. This driver allocates the
  ring slices and copies the components again. The measured cost
  includes both steps and normal garbage collection.

## Correctness

Before timing each file the [runner](peers.py) requires every driver
to return all 889,008 bytes of the [reference vector](polygon.py) in
little-endian order. The two files yield the same vector despite their
different coordinate spellings. Every timed driver matched it exactly.
The [auditor](report.py) reconstructs the input and output digests and
checks the recorded timing arithmetic.

The separate negative-zero probe includes an unrelated number, multiple
rings and a subnormal. The sonic-rs 0.5.12 typed driver returned positive
zero for `-0.0`. The others preserved its sign. A sign change on either
timed file would still fail the full byte comparison.

All seven paths also matched on 20 generated inputs with six ring
lengths, extra nested fields, escaped keys and varying whitespace.
Both Rason decoders passed [24,564 generated rounding cases](check_floats.py).
The direct driver also rejects malformed pairs, missing or duplicate
geometry fields, overflows, extra features and trailing data. Unknown
fields still go through syntax validation. The [native tests](../src/direct_tests.rt)
exercise the same array loop with borrowed text, ignored values, failed
callbacks and the nesting limit.

## Where the time goes

The stage runs repeat the two complete Rason paths. They also time
two controls with prepared inputs. **Project** starts with an existing
index and includes walking the nodes, converting the number tokens
and building the result vector. **Collect** starts with an existing
vector of doubles and pushes its elements into a fresh vector. Output
destruction is inside each loop. All four return the same bytes.

Each cell is median microseconds per document. Lower is faster.
Project and Collect do no JSON parsing during timing, so their rates
would be misleading as parser throughput. The stages run independently
with different working sets. Subtracting the medians cannot isolate an
exact cost for any operation.

| File | Run | Direct | Indexed | Project | Collect |
|---|---:|---:|---:|---:|---:|
| Serde | 42 | 2,294.9 | 2,808.1 | 2,040.3 | 18.5 |
| Serde | 8259 | 2,228.3 | 2,747.5 | 1,996.1 | 19.0 |
| sonic-rs | 42 | 2,143.8 | 2,838.8 | 1,912.5 | 19.6 |
| sonic-rs | 8259 | 1,766.5 | 2,295.6 | 1,584.6 | 15.9 |

With the index already built, projection took 1.58–2.04 ms. Copying
already converted numbers into a growing vector took only 16–20 µs.
The direct path improved throughput by 22–32% over the full indexed
path in this smaller field. It led in all 32 same-round pairs.

The [first](results/stages-42.json) and [reverse](results/stages-8259.json)
stage runs used the same Rason executable, rotating the four paths twice
per input. Each path contributed eight samples per file in each run.
We retained 128 timings and retried 35 and 15 invocations respectively.

## Instruction counts

Linux `perf stat` measured user-space instructions and branches on
logical CPU 5. Each row counts the entire process, including startup,
input handling, any preparation, a warmup and 120 measured iterations.
Both counters ran for 100% of the requested time. `document` builds
an index without collecting numbers, `coordinates` includes conversion
from the index, and `polygon` decodes directly.

| Mode | Serde instructions | Serde branches | sonic-rs instructions | sonic-rs branches |
|---|---:|---:|---:|---:|
| `document` | 2,423,444,315 | 604,971,094 | 2,423,409,666 | 604,964,286 |
| `coordinates` | 8,025,607,509 | 1,726,273,176 | 7,466,737,973 | 1,676,936,056 |
| `polygon` | 7,157,222,915 | 1,522,149,581 | 6,598,325,650 | 1,472,805,211 |
| `project` | 5,622,396,597 | 1,126,352,311 | 5,063,561,155 | 1,077,022,051 |
| `collect` | 75,216,537 | 14,945,318 | 70,596,222 | 14,537,255 |

Direct decoding executed 10.8% fewer instructions on Serde Canada and
11.6% fewer on sonic-rs Canada than the indexed extraction path.
Building a vector from prepared doubles used roughly 1% of the
instructions in the direct path, even including its one-time setup.
The larger cost lies in reading tokens and converting them to doubles.
A faster decimal reader would still have to preserve rounding on both
sides of a midpoint and handle large exponents.

### Existing typed records

`Vec<T>` now uses the same array visitor. We also checked the effect
on the [typed Git Tree workload](PEERS.md#what-the-drivers-do) at seed
42. Both executables produced the expected fields on all ten layouts.
Instruction counts fell by 2–4% for owned strings and 7–12% for borrowed
strings. These are whole-binary counts including code layout effects.
They do not establish a corresponding change in throughput.

| Layout | Owned before | Owned after | Borrowed before | Borrowed after |
|---|---:|---:|---:|---:|
| Original | 393,541,479 | 381,092,855 | 369,133,285 | 326,826,448 |
| Compact | 365,515,737 | 352,265,525 | 340,663,111 | 300,594,995 |
| Shuffled | 443,479,983 | 432,918,918 | 422,212,935 | 382,145,328 |
| Escaped | 539,359,190 | 525,920,711 | 541,144,353 | 501,250,964 |
| Extended | 554,372,389 | 541,368,813 | 529,039,901 | 488,225,396 |

The [declaration order and integer checks](github.py) covered 840 field
orders and 4,342 unsigned integers. All non-Go drivers rejected 62 invalid
inputs in both ownership modes.

## Reproduce

Start from revision `a74ec82` with the [peer build prerequisites](PEERS.md#reproduce).
These runs used the [shared Ryzen AI MAX+ 395](README.md#measured-environment),
Rattle `3237c1496` with normal proofs, O3 and whole-program optimization,
Rust 1.99.1 with [locked dependencies](rust/Cargo.lock), Go 1.27.3, GCC
16.2.1 and simdjson 5.2.0. Use an available CPU on your machine.

```sh
./test.sh
bench/build-peers.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --peers
for suite in polygon stages; do
  python3 bench/peers.py --"$suite" --cpu 8 --max-busy 16 --busy-timeout 1800 --cycles 2 --ms 40 --seed 42 --out "build/$suite-42.json"
  python3 bench/peers.py --"$suite" --cpu 8 --max-busy 16 --busy-timeout 1800 --cycles 2 --ms 40 --seed 8259 --reverse --out "build/$suite-8259.json"
  python3 bench/report.py "build/$suite-42.json" "build/$suite-8259.json"
done
```

Audit the archived samples from a checkout that includes the reports.

```sh
python3 bench/report.py --throughput bench/results/polygon-42.json bench/results/polygon-8259.json
python3 bench/report.py --reference indexed bench/results/polygon-42.json bench/results/polygon-8259.json
python3 bench/report.py --latency bench/results/stages-42.json bench/results/stages-8259.json
```

After building and fetching the inputs, reproduce the hardware counters
on Linux with the following commands.

```sh
for file in serde-canada sonic-canada; do
  for mode in document polygon coordinates project collect; do
    perf stat -x, -e instructions:u,branches:u -- taskset -c 5 bazel-bin/bench/rason_bench "$mode" 120 < "build/common/$file.json" >/dev/null
  done
done
```

To compare the Git Tree instruction counts against `9afde59`, build the
earlier driver in a sibling worktree and use 200 iterations after warmup.

```sh
git worktree add --detach ../rason-before-visitor 9afde59
(cd ../rason-before-visitor && ./build.sh build //bench:rason_bench)
mkdir -p build/visitor-inputs
PYTHONPATH=bench python3 - <<'PY'
from pathlib import Path
from github import layouts
for name, data in layouts(42):
    Path("build/visitor-inputs", name + ".json").write_bytes(data)
PY
for file in build/visitor-inputs/*.json; do
  for mode in github github-borrow; do
    for driver in ../rason-before-visitor/bazel-bin/bench/rason_bench bazel-bin/bench/rason_bench; do
      perf stat -x, -e instructions:u,branches:u -- taskset -c 5 "$driver" "$mode" 200 < "$file" >/dev/null
    done
  done
done
```
