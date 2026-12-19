# Direct binary64 decoding with a fixed-point fast path

Rason `5ad5119` delivered **23–32% more throughput** than `f3782f2`
when decoding the two Canada files into a flat vector of doubles. The
new version won 46 of 48 paired Canada timings. It ranked second in
both six-library runs, reaching 80–85% of simdjson On-Demand throughput
and 1.58–2.18× the throughput of serde_json with `float_roundtrip`.

## Typed extraction across libraries

Each cell is median input MB/s. Each operation reads the full JSON and
produces 111,126 binary64 components in coordinate order. Direct and
Indexed are the two Rason paths. The [driver descriptions](POLYGON.md#what-each-driver-does)
still apply, with the direct number conversion change described below.

| Canada file | Run | Direct | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Serde | 42 | 1,478.6 | 901.1 | 677.9 | 1,771.2 | 1,078.0 | 1,020.5 | 232.0 |
| Serde | 8259 | 1,503.5 | 925.9 | 690.2 | 1,771.3 | 1,105.6 | 1,044.9 | 236.0 |
| sonic-rs | 42 | 1,406.1 | 879.2 | 879.1 | 1,750.6 | 1,027.5 | 999.9 | 213.9 |
| sonic-rs | 8259 | 1,385.6 | 874.4 | 876.2 | 1,735.9 | 1,021.7 | 1,005.4 | 218.0 |

All drivers matched the full 889,008-byte [reference](polygon.py) before
timing. The two files spell the same geometry differently. They test
one numeric workload. The direct path beat serde_json in 56 of 56 pairs
and simdjson in 2 of 56. Its best individual ratio to serde_json was
2.96×. These measurements do not support a 10× claim. The separate
negative-zero probe still found that sonic-rs returned positive zero
for `-0.0`. All other paths preserved its sign.

## What changed from the previous revision

The two-revision comparison ran separately. Each throughput ratio divides
the previous median latency by the new median latency within the same run.
The last column comes from [hardware counters](results/fixed-counters.csv)
using seed 42 on CPU 5, including process setup, one warmup and 120 timed
iterations for each binary.

| Input | Run 42 | Run 8259 | Change in user instructions |
|---|---:|---:|---:|
| Serde Canada | 1.32× | 1.23× | −29.3% |
| sonic-rs Canada | 1.25× | 1.27× | −27.1% |
| Integer | 1.80× | 1.81× | −42.9% |
| Six fractional digits | 1.54× | 1.52× | −33.0% |
| Exponent | 1.01× | 0.99× | +4.7% |
| Long fraction | 1.01× | 1.01× | +2.8% |

Each [generated input](scans.py) contains 16,384 numbers. Within a seed,
the last three forms encode identical values as fixed decimals, integer
coefficients with `e-6`, or decimals padded with 32 trailing zeros.
The integer control uses the unscaled coefficients. Exponents and long
fractions cost extra instructions and showed little change in throughput.
A single long-fraction pair fell to 0.66×. The repeated measurements
do not establish a speedup for those fallback paths.

## Measurements and checks

The [first](results/fixed-floats-42.json) and [reversed](results/fixed-floats-8259.json)
revision runs alternate two binaries for 12 rounds per fixture. The
[peer runs](results/fixed-polygon-42.json) and their [reverse](results/fixed-polygon-8259.json)
rotate seven drivers for 14 rounds per fixture. All 680 samples used
logical CPU 8 on a shared Ryzen AI MAX+ 395, targeting 40 ms each.
Each process warms up once. Loading, calibration and comparison happen
outside the timer. The [load guard](load_guard.py) retried 8 and 22
revision samples and 3 and 13 peer samples above 16 busy CPUs or below
75% child CPU share. Host frequency and contention can still vary.

The [rounding checks](check_floats.py) compute reference bits with integer
arithmetic. Both Rason paths passed 24,564 signed values around ties,
90,206 signed fixed-point cases and a further million signed inputs near
random midpoints across 20 decimal scales. All seven drivers matched on
20 additional polygons with varying ring sizes, whitespace and extra fields.

## How the decoder works

The [direct reader](../src/number/fixed.rt) accumulates the unsigned
coefficient while validating the digits. For nonzero fractions with
up to 19 decimal places, it normalizes the coefficient and multiplies
by a precomputed reciprocal. The high 64 bits of that product locate
the answer within an open interval two units wide. The decoder uses
the result only if that interval lies between two rounding midpoints.
The [proof boundary](../CONFORMANCE.md#proof-boundary) covers the table,
the product interval and the rounding test. Final assembly of the
binary64 bits and dispatch between parsers are tested.

An early 32-byte SIMD check helps the decoder skip speculative work
on long tokens and exponents. It never accepts input. When the fast
path declines a token, the existing JSON scanner and Rattle converter
restart at the original offset. The indexed and owned readers still
preserve number spellings.

## Reproduce

Use the [peer build prerequisites](PEERS.md#reproduce) and a sibling
worktree for the previous revision. These runs used the same
[toolchain and peers](POLYGON.md#reproduce) as the earlier polygon
comparison. The JSON reports include executable hashes. Change the
CPU numbers to available logical processors on your host.

```sh
git worktree add --detach ../rason-before-fixed f3782f2
(cd ../rason-before-fixed && ./build.sh build //bench:rason_bench)
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --peers --stress

before=../rason-before-fixed/bazel-bin/bench/rason_bench
for seed in 42 8259; do
  set -- --cpu 8 --max-busy 16 --busy-timeout 1800 --ms 40 --seed "$seed"
  if [ "$seed" = 8259 ]; then set -- "$@" --reverse; fi
  python3 bench/scans.py --floats --before "$before" --cycles 6 "$@" --out "build/fixed-floats-$seed.json"
  python3 bench/peers.py --polygon --cycles 2 "$@" --out "build/fixed-polygon-$seed.json"
done

python3 bench/report.py bench/results/fixed-floats-*.json
python3 bench/report.py --throughput bench/results/fixed-polygon-*.json
python3 bench/report.py --reference simdjson bench/results/fixed-polygon-*.json
```

The final three commands audit the archived inputs, reference digests,
sample counts, throughput and ratios. To audit local results, replace
`bench/results/` with `build/`. Reproduce the Linux counters separately.

```sh
mkdir -p build/float-inputs
PYTHONPATH=bench python3 - <<'PY'
from pathlib import Path
from scans import float_inputs
for name, data in float_inputs(42):
    Path("build/float-inputs", name + ".json").write_bytes(data)
PY
for file in build/float-inputs/*.json; do
  for driver in "$before" bazel-bin/bench/rason_bench; do
    perf stat -x, -e instructions:u,branches:u -- taskset -c 5 "$driver" polygon 120 < "$file" >/dev/null
  done
done
```
