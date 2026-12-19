# Short decimals in direct polygon decoding

Rason `28d4724` delivered **22–26% more throughput** for fixed widths
of one through seven fractional digits compared with `93c85bd`.
It won all 168 pairs at those widths. The two Canada inputs improved
by 3–7%. Comparing directly with the four-digit reader shows the effect of combining
these changes with the [previous SIMD work](TAIL.md).

## Cross-library throughput

The task is to decode a whole document with a known schema and collect
111,126 binary64 components in a flat vector. Each [driver](POLYGON.md#what-each-driver-does)
matched the same 889,008 reference bytes per file. The Canada files
use two decimal spellings of **one geometry**. These data do not
establish performance for arbitrary JSON or building a DOM.

Cells show median input MB/s on logical CPU 8 of a shared Ryzen AI
MAX+ 395. Compare within each row. Direct and Indexed are the two
Rason paths. The [first](results/short-polygon-42.json) and
[reverse](results/short-polygon-8259.json) runs each used two full
rotations of seven drivers, giving 14 measurements per cell.

| File | Run | Direct | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Serde Canada | 42 | 2,403.0 | 916.3 | 661.8 | 1,705.1 | 1,090.1 | 978.9 | 224.3 |
| sonic-rs Canada | 42 | 2,186.2 | 874.2 | 877.1 | 1,747.5 | 1,039.0 | 1,030.2 | 221.3 |
| Serde Canada | 8259 | 2,487.2 | 936.8 | 663.1 | 1,805.6 | 1,115.6 | 1,041.7 | 237.0 |
| sonic-rs Canada | 8259 | 2,144.8 | 870.8 | 830.6 | 1,764.5 | 1,019.9 | 985.9 | 211.4 |

The ratios below divide Rason Direct's median throughput by the
other driver's median throughput for each of the four rows. The
pair counts compare individual timings in the same round.

| Driver | Range of ratios | Rason faster | Rason ≥10× |
|---|---:|---:|---:|
| simdjson On-Demand | 1.22–1.41× | 52/56 | 0/56 |
| sonic-rs | 2.10–2.23× | 56/56 | 0/56 |
| simd-json | 2.12–2.45× | 56/56 | 0/56 |
| serde_json | 2.49–3.75× | 56/56 | 0/56 |
| Go encoding/json | 9.88–10.71× | 56/56 | 38/56 |

The fastest single pair against serde_json reached 5.31×. Its driver
enables `float_roundtrip`. simd-json restores the mutable input each
iteration. simdjson uses a reusable parser and padded input. On the
separate `-0.0` probe, sonic-rs produced positive zero. All other
drivers preserved the sign.

## Comparing Rason revisions

Each entry is the ratio of median throughputs for the current reader
and one older executable on CPU 8. The first comparison isolates this
change against the variable-width reader `93c85bd` in
[run 42](results/short-tails-42.json) and
[run 8259](results/short-tails-8259.json). The second compares directly
with the four-digit reader `96748fa` in
[run 42](results/short-four-42.json) and
[run 8259](results/short-four-8259.json). Each comparison alternated
the two binaries for 12 rounds per run. The second run reversed the
starting order and changed the generated inputs.

| Input or fractional digits | Variable 42 | Variable 8259 | Wins | Four 42 | Four 8259 | Wins |
|---|---:|---:|---:|---:|---:|---:|
| Serde Canada | 1.04× | 1.04× | 21/24 | 1.20× | 1.23× | 24/24 |
| sonic-rs Canada | 1.03× | 1.07× | 20/24 | 1.20× | 1.18× | 24/24 |
| Integer | 1.03× | 1.06× | 18/24 | 1.03× | 1.03× | 23/24 |
| Six-digit control | 1.27× | 1.26× | 24/24 | 1.32× | 1.33× | 24/24 |
| Exponent | 1.07× | 1.00× | 12/24 | 1.01× | 1.00× | 15/24 |
| Long fraction | 1.00× | 1.00× | 15/24 | 1.01× | 1.01× | 19/24 |
| 1 | 1.26× | 1.26× | 24/24 | 1.11× | 1.11× | 24/24 |
| 2 | 1.24× | 1.24× | 24/24 | 1.19× | 1.18× | 24/24 |
| 3 | 1.22× | 1.25× | 24/24 | 1.26× | 1.24× | 24/24 |
| 4 | 1.25× | 1.23× | 24/24 | 1.16× | 1.15× | 23/24 |
| 5 | 1.24× | 1.23× | 24/24 | 1.23× | 1.23× | 24/24 |
| 6 | 1.25× | 1.23× | 24/24 | 1.31× | 1.31× | 24/24 |
| 7 | 1.25× | 1.23× | 24/24 | 1.38× | 1.38× | 24/24 |
| 8 | 1.11× | 1.12× | 23/24 | 1.11× | 1.10× | 24/24 |
| 9 | 1.08× | 1.09× | 22/24 | 1.01× | 1.02× | 21/24 |
| 10 | 1.08× | 1.08× | 24/24 | 1.07× | 1.07× | 24/24 |
| 11 | 1.08× | 1.08× | 24/24 | 1.13× | 1.13× | 24/24 |
| 12 | 1.08× | 1.08× | 23/24 | 1.01× | 1.01× | 22/24 |
| 13 | 1.06× | 1.09× | 24/24 | 1.08× | 1.09× | 24/24 |
| 14 | 1.07× | 1.09× | 23/24 | 1.14× | 1.16× | 24/24 |
| 15 | 1.08× | 1.09× | 23/24 | 1.20× | 1.21× | 24/24 |
| 16 | 1.07× | 1.08× | 24/24 | 1.28× | 1.28× | 24/24 |
| 17 | 1.00× | 1.00× | 5/24 | 1.16× | 1.16× | 24/24 |
| Mixed (7 widths) | 1.09× | 1.08× | 24/24 | 1.50× | 1.47× | 24/24 |
| Mixed (17 widths) | 1.12× | 1.12× | 24/24 | 1.82× | 1.82× | 24/24 |

Against the four-digit reader, the new implementation regained the
short widths that cost more cycles in the [variable-width study](TAIL.md).
Throughput at widths 1, 2 and 4 improved by 11%, 18–19% and 15–16%
respectively. Canada improved by 18–23% across the four comparisons.
With all 17 widths mixed, throughput increased by 82% in each run.

Against the immediate predecessor, the 17-digit case lost 19 of
24 pairs. Its throughput dropped by less than 0.4% in each run,
which rounds to 1.00×. At that width the reader still has a digit
left after two SIMD blocks. The direct division does not apply.

The [generator](scans.py) holds the signs, integer parts and leading
fractional digits constant within a seed. Each synthetic polygon
has 16,384 components. The first mixture samples widths 7, 8, 9, 12,
15, 16 and 17. The second samples 1 through 17. The six-digit control
uses the same values as the exponent and long-fraction controls.

Each timing sample targeted 40 ms after warmup. Loading, calibration
and reference checks occurred outside the timer. The [load guard](load_guard.py)
retried samples above 16 busy CPUs or below 75% child CPU share.
It retried 46 samples across the immediate predecessor comparisons,
18 across the peer runs and none against the four-digit reader.
The guard cannot remove all scheduling and frequency variation.

## Hardware counters

These separate Linux perf runs count user-space events across a whole
process including setup, a warmup and 60 iterations. The [collector](counters.py)
checks full output before each measurement and rejects multiplexed or
incomplete counters. These runs took place under fluctuating host load
without a wall-clock guard. In particular, CPU contention can change
cycle counts even when instruction counts barely move.

Each cell below gives millions of cycles, taking the median across
seven rounds per input on [CPU 13](results/short-peers-13.csv) or
[CPU 10](results/short-peers-10.csv). Every driver occupied each
position once. Compare drivers within a row.

| File | CPU | Direct | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Serde Canada | 13 | 406.9 | 893.7 | 1,344.7 | 566.4 | 813.6 | 860.5 | 3,515.0 |
| sonic-rs Canada | 13 | 430.1 | 942.0 | 1,067.0 | 627.7 | 914.5 | 859.9 | 4,472.9 |
| Serde Canada | 10 | 365.5 | 820.0 | 1,012.9 | 502.8 | 634.8 | 688.7 | 3,188.2 |
| sonic-rs Canada | 10 | 290.1 | 713.8 | 774.2 | 458.8 | 631.3 | 641.7 | 2,992.7 |

For the revision comparison each percentage is a change in median
events from `93c85bd`. Negative values mean fewer events. Misses are
branch mispredictions. [A](results/short-counts-42.csv) used CPU 13
and seed 42. [B](results/short-counts-8259.csv) used CPU 10 and seed
8259. Each run alternated which binary ran first across six pairs
per input.

| Input or fractional digits | Instructions A | Instructions B | Misses A | Misses B | Cycles A | Cycles B | Fewer cycles |
|---|---:|---:|---:|---:|---:|---:|---:|
| Serde Canada | −6.9% | −6.9% | +1.2% | −2.7% | −5.0% | −2.9% | 12/12 |
| sonic-rs Canada | −7.4% | −7.4% | +1.7% | +0.7% | −1.1% | −1.1% | 9/12 |
| Integer | −0.7% | −0.7% | −7.9% | −10.9% | −3.4% | −7.8% | 10/12 |
| Six-digit control | −13.3% | −13.3% | −10.4% | −10.4% | −14.0% | −13.0% | 12/12 |
| Exponent | −1.2% | −1.2% | −0.6% | −0.9% | −2.2% | +0.8% | 8/12 |
| Long fraction | −1.0% | −1.0% | −0.5% | <0.1% | +1.0% | −1.0% | 8/12 |
| 1 | −13.2% | −13.2% | −10.1% | −8.9% | −14.6% | −9.0% | 12/12 |
| 2 | −13.2% | −13.2% | −9.2% | −9.1% | −15.3% | −10.6% | 12/12 |
| 3 | −13.2% | −13.2% | −7.7% | −5.5% | −11.7% | −17.4% | 11/12 |
| 4 | −13.2% | −13.2% | −9.6% | −2.2% | −11.8% | −6.2% | 10/12 |
| 5 | −13.2% | −13.3% | −12.0% | −6.1% | −14.5% | −10.9% | 12/12 |
| 6 | −13.3% | −13.2% | −9.2% | −8.6% | −13.9% | −12.1% | 12/12 |
| 7 | −13.2% | −13.2% | −7.8% | −8.4% | −12.3% | −15.4% | 12/12 |
| 8 | −7.3% | −7.3% | +14.1% | +10.9% | −7.3% | −7.2% | 11/12 |
| 9 | −6.8% | −6.9% | −12.2% | −18.8% | −3.0% | −1.3% | 9/12 |
| 10 | −6.9% | −6.9% | −11.1% | −15.1% | −5.1% | −5.7% | 10/12 |
| 11 | −6.9% | −6.9% | −1.9% | −16.1% | −0.9% | −3.8% | 9/12 |
| 12 | −6.8% | −6.9% | −8.5% | −13.4% | +0.3% | −4.6% | 9/12 |
| 13 | −6.9% | −6.9% | −12.1% | −12.5% | −3.0% | −6.7% | 10/12 |
| 14 | −6.9% | −6.9% | −11.6% | −14.2% | −6.0% | −1.4% | 8/12 |
| 15 | −6.8% | −6.9% | −15.7% | −15.5% | −2.9% | −0.8% | 8/12 |
| 16 | −6.9% | −6.9% | −7.1% | −15.2% | +1.1% | +5.0% | 6/12 |
| 17 | −0.3% | −0.3% | −0.6% | −2.4% | +1.0% | +16.6% | 6/12 |
| Mixed (7 widths) | −6.7% | −6.7% | −4.3% | +3.0% | −9.0% | +9.2% | 8/12 |
| Mixed (17 widths) | −8.9% | −8.8% | −2.6% | −0.8% | −4.2% | −7.1% | 9/12 |

The 17-digit case cost 16.6% more cycles in B with nearly unchanged
instruction counts. Seven mixed widths gave opposite cycle results.
Both workloads showed much closer agreement between guarded timing
runs on CPU 8. The two sets of measurements use different CPUs and
cannot isolate a cause for the variation.

## What changed

The [fixed-point reader](../src/number/fixed.rt) uses a single division
when the unsigned coefficient is at most `2^53` and there are one to
eight decimal places. Both operands are exact binary64 integers. Only
the quotient rounds. The reader reuses the powers of ten already in
the SIMD digit weights. Integers and zero still use a direct cast.
Larger fractions retain the guarded reciprocal path and the full
conversion fallback.

The bound matters. For `90071992.54740993`, casting the coefficient
`9007199254740993` would lose a unit before division and yield the same
answer as `90071992.54740992`. A [regression test](../src/typed_tests.rt)
checks three consecutive binary64 results for adjacent coefficients.

Two further changes also affect longer numbers. Adding 83 to each
lookahead byte modulo 256 maps the range `'-'..='9'` to signed bytes
−128 through −116. One signed comparison detects both ends of that
range. Punctuation inside the range still has to pass the grammar.
When a validated SIMD tail reaches the boundary, the reader can
return immediately. The caller has already ruled out an exponent
marker there. If the lookahead did not run, the boundary is the end
of the input.

[AnTT](../proofs/Boundary.antt) checks the first out-of-range lane
including the all-in-range case. The [arithmetic proof](../proofs/Fixed.antt)
checks the divisor table, uses exact integer conversions and excludes
NaN. The [proof boundary](../CONFORMANCE.md#proof-boundary) describes
which steps still rely on tests. Native tests exercise every possible
byte in each of the 32 lanes. The [integer oracle](check_floats.py)
checked 1,115,154 signed inputs per Rason reader, including one million
midpoint neighbors. All seven drivers agreed on 20 generated polygons.

## Reproduce

Use the [polygon toolchain](POLYGON.md#reproduce) and Linux perf with
access to user events. The commands use the logical CPU numbers on
the measurement host. Run each timing suite separately.

```sh
git worktree add --detach ../rason-before-short 93c85bd
git worktree add --detach ../rason-four-control 96748fa
(cd ../rason-before-short && ./build.sh build //bench:rason_bench)
(cd ../rason-four-control && ./build.sh build //bench:rason_bench)
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --peers --stress
before=../rason-before-short/bazel-bin/bench/rason_bench
four=../rason-four-control/bazel-bin/bench/rason_bench
for seed in 42 8259; do
  set -- --cpu 8 --max-busy 16 --busy-timeout 210 --ms 40 --seed "$seed"
  if [ "$seed" = 8259 ]; then set -- "$@" --reverse; fi
  python3 bench/scans.py --tails --before "$before" --cycles 6 "$@" --out "build/short-tails-$seed.json"
  python3 bench/peers.py --polygon --cycles 2 "$@" --out "build/short-polygon-$seed.json"
done
for seed in 42 8259; do
  set -- --cpu 8 --max-busy 16 --busy-timeout 210 --ms 40 --seed "$seed"
  if [ "$seed" = 8259 ]; then set -- "$@" --reverse; fi
  python3 bench/scans.py --tails --before "$four" --cycles 6 "$@" --out "build/short-four-$seed.json"
done
for seed in 42 8259; do
  cpu=13
  if [ "$seed" = 8259 ]; then cpu=10; fi
  python3 bench/counters.py --cpu "$cpu" --iterations 60 --tails --before "$before" --pairs 6 --seed "$seed" >"build/short-counts-$seed.csv"
  python3 bench/counters.py --rotate --cpu "$cpu" --iterations 60 >"build/short-peers-$cpu.csv"
done
```

Audit the archives without perf or benchmark binaries. Replace
`bench/results/` with `build/` to check a local run.

```sh
python3 bench/report.py bench/results/short-tails-*.json
python3 bench/report.py bench/results/short-four-*.json
python3 bench/report.py --throughput bench/results/short-polygon-*.json
for ref in serde simdjson sonic simd go; do
  python3 bench/report.py --reference "$ref" bench/results/short-polygon-*.json
done
for seed in 42 8259; do
  python3 bench/counters.py --tails --pairs 6 --seed "$seed" --audit "bench/results/short-counts-$seed.csv"
done
for cpu in 13 10; do
  python3 bench/counters.py --rotate --audit "bench/results/short-peers-$cpu.csv"
done
```
