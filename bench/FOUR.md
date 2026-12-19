# Four-digit SIMD reduction for typed JSON numbers

Rason `e53cdaf` delivered **13–17% more throughput** on Canada than
[the previous eight-digit reader](EIGHT.md) in `db948f6`. It won
46 of 48 paired timings. On logical CPU 8, Rason's median throughput
was **1.03–1.13× simdjson On-Demand** and **2.03–2.96× serde_json**.
The randomized width controls exposed a 4–8% regression.

## Extracting a polygon

The input is a complete JSON document with a known schema. Each
[driver](POLYGON.md#what-each-driver-does) writes 111,126 binary64
coordinates into a flat vector. Both Canada files represent the same
geometry with different decimal spellings. These results describe one
numeric workload on one shared Ryzen AI MAX+ 395.

Each cell gives median input MB/s. Direct and Indexed use Rason.
The serde_json driver enables `float_roundtrip`. The simd-json driver
restores its mutable input for every iteration. The [reference check](polygon.py)
compared all 889,008 output bytes from each driver on both files.
On a separate `-0.0` probe, sonic-rs returned positive zero. All
other drivers preserved its sign.

| File | CPU | Run | Direct | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Serde | 8 | 42 | 2,071.3 | 945.8 | 704.1 | 1,829.4 | 1,116.5 | 1,072.7 | 241.6 |
| sonic-rs | 8 | 42 | 1,910.8 | 912.6 | 928.1 | 1,824.7 | 1,070.0 | 1,058.8 | 233.4 |
| Serde | 8 | 8259 | 2,066.2 | 937.1 | 698.4 | 1,822.5 | 1,122.2 | 1,060.3 | 238.7 |
| sonic-rs | 8 | 8259 | 1,883.4 | 911.5 | 926.0 | 1,822.1 | 1,055.5 | 1,061.3 | 230.5 |
| Serde | 13 | 42 | 2,040.9 | 928.0 | 696.4 | 1,806.1 | 1,115.6 | 1,027.6 | 237.9 |
| sonic-rs | 13 | 42 | 1,821.0 | 871.4 | 895.3 | 1,685.1 | 997.9 | 1,008.9 | 219.5 |

On CPU 8, Rason won 55 of 56 pairs against simdjson and 56 of 56
against serde_json. On CPU 13 the first run reproduced the direction
of both comparisons. Across the three completed runs, Rason won 81
of 84 pairs against simdjson. Individual ratios ranged from 0.67× to
1.54×. The fastest single pair against serde_json reached 4.20×.
These data do not establish a 10× speedup or a general DOM parsing lead.

## Where the change helps

The [direct reader](../src/number/fixed.rt) can consume one group of
eight digits after the decimal point. It now tries one group of four
at the resulting position, including when the first group did not fit.
The scalar loop finishes the fraction. If appending a block would risk
exceeding 19 significant digits, the reader checks digits individually
and falls back to general conversion when needed.

The [paired comparisons](results/four-tails-42.json) and their
[reverse](results/four-tails-8259.json) use `db948f6` as the baseline.
Each generated polygon contains 16,384 components. For each seed, widths
1–17 keep the signs, integer parts and leading digits fixed. The first
mixture chooses among widths 7, 8, 9, 12, 15, 16 and 17. The other
chooses among all 17 widths. The six-digit control uses the same values
as the exponent and long-fraction controls.

Runs 42 and 8259 show the ratio of median throughputs. The next column
counts paired wins across both runs. The last two columns show the
change in total user instructions and branches summed over the two
[counter runs](results/four-counts-42.csv) with [different seeds](results/four-counts-8259.csv).

| Fraction digits or input | Run 42 | Run 8259 | Faster pairs | Instructions | Branches |
|---|---:|---:|---:|---:|---:|
| Serde Canada | 1.14× | 1.17× | 23/24 | −3.4% | −12.3% |
| sonic-rs Canada | 1.13× | 1.15× | 23/24 | −3.5% | −12.8% |
| Integer | 0.99× | 0.97× | 5/24 | +0.4% | <0.1% |
| Six-digit control | 1.08× | 1.09× | 20/24 | −4.1% | −13.6% |
| Exponent | 1.01× | 0.99× | 11/24 | <0.1% | <0.1% |
| Long fraction | 1.02× | 1.00× | 11/24 | <0.1% | <0.1% |
| 1 | 0.99× | 0.98× | 7/24 | +1.5% | +2.3% |
| 2 | 0.96× | 0.99× | 6/24 | +1.4% | +2.1% |
| 3 | 1.03× | 0.99× | 6/24 | +1.3% | +2.0% |
| 4 | 1.12× | 1.13× | 24/24 | −4.5% | −15.1% |
| 5 | 1.10× | 1.11× | 24/24 | −4.3% | −14.3% |
| 6 | 1.09× | 1.10× | 24/24 | −4.1% | −13.6% |
| 7 | 1.09× | 1.09× | 22/24 | −3.9% | −12.9% |
| 8 | 0.97× | 0.98× | 6/24 | +1.3% | +2.3% |
| 9 | 1.00× | 0.97× | 6/24 | +1.2% | +2.1% |
| 10 | 0.98× | 0.97× | 3/24 | +1.1% | +2.0% |
| 11 | 0.97× | 0.98× | 5/24 | +1.1% | +1.9% |
| 12 | 1.16× | 1.15× | 23/24 | −3.8% | −14.3% |
| 13 | 1.14× | 1.15× | 24/24 | −3.6% | −13.6% |
| 14 | 1.12× | 1.13× | 24/24 | −3.5% | −12.9% |
| 15 | 1.13× | 1.14× | 23/24 | −3.4% | −12.3% |
| 16 | 1.13× | 1.14× | 24/24 | −3.2% | −11.8% |
| 17 | 1.13× | 1.14× | 23/24 | −3.1% | −11.3% |
| Mixed (7 widths) | 0.95× | 0.96× | 2/24 | −2.4% | −9.3% |
| Mixed (17 widths) | 0.95× | 0.92× | 0/24 | −1.9% | −7.7% |

The new reduction helped most at widths 4–7 and 12–17. Widths 1–3
and 8–11 incur an extra check and have too few remaining digits to use
the reduction. The six-digit control gained 8–9% and the uniform
seven-digit case gained 9%. Random widths lost 4–8% throughput,
even with fewer instructions and branches.

For the seven-width mixture, branch mispredictions rose by 14.4% and
5.3% on CPU 13. For the full mixture they rose by 17.9% and 18.0%.
A [separate check on CPU 8](results/four-counts-cpu8-42.csv) with seed
42 showed increases of 14.9% and 17.2% respectively. The additional
decision about consuming four digits may be harder to predict for
irregular input. Process-wide counters cannot isolate the cause.

## How the implementation was checked

An initial four-lane implementation compiled into separate byte
comparisons and stack traffic. The new version loads eight bytes when
the input has room. The four extra lanes have a validation limit of
255 and a weight of zero. The compiler emitted vector comparisons and
16-bit multiplies for this version. Near the end of a slice with fewer
than eight bytes remaining, the scalar loop reads the digits.

The [four-digit proof](../proofs/Four.antt) checks that every four-digit
prefix passes, regardless of the next four bytes. On success the number
automaton, coefficient and fractional length agree with scalar parsing.
The [proof boundary](../CONFORMANCE.md#proof-boundary) describes which
parts of final floating-point conversion rely on testing. The tests
cover all 10,000 decimal blocks and all 256 byte substitutions in each
of the eight lanes, including positions that should have no effect.

Both Rason paths matched an integer [rounding oracle](check_floats.py)
on 1,114,770 signed inputs. All seven drivers agreed on 20 generated
polygons with varied ring sizes and extra fields.

## Method

The two CPU 8 [peer runs](results/four-polygon-42.json) in
[opposite orders](results/four-polygon-8259.json) and the
[CPU 13 cross-check](results/four-polygon-cpu13-42.json) rotate
seven drivers for 14 rounds per file. They recorded 588 samples with
0, 1 and 20 retries respectively. The 25 revision workloads alternate
two drivers for 12 rounds per input on CPU 8. They recorded another
1,200 samples with 9 and 25 retries.

We stopped two additional runs due to sustained contention, one on
CPU 5 and one in reversed order on CPU 13. We excluded both incomplete
runs. Only CPU 8 has results for both driver orders.

Each sample targeted 40 ms after one warmup. Input loading, calibration
and reference checks occur outside the timer. The [load guard](load_guard.py)
retried samples above 16 busy CPUs or below 75% child CPU share.
Frequency changes and contention can still affect measurements.

The [peer counters](results/four-peer-misses.csv) and both revision runs
use Linux `perf stat` on CPU 13, with a separate revision cross-check
on CPU 8 for seed 42. Each row covers a whole process
with setup, a warmup and 120 iterations. The counter runs are separate
from the timing samples. Each CSV records the hashes of the executable,
input and expected output.

## Reproduce

Use the [build prerequisites](| Serde | 8 | 42 | 2,071.3 | 945.8 | 704.1 | 1,829.4 | 1,116.5 | 1,072.7 | 241.6 |
| sonic-rs | 8 | 42 | 1,910.8 | 912.6 | 928.1 | 1,824.7 | 1,070.0 | 1,058.8 | 233.4 |
| Serde | 8 | 8259 | 2,066.2 | 937.1 | 698.4 | 1,822.5 | 1,122.2 | 1,060.3 | 238.7 |
| sonic-rs | 8 | 8259 | 1,883.4 | 911.5 | 926.0 | 1,822.1 | 1,055.5 | 1,061.3 | 230.5 |
| Serde | 13 | 42 | 2,040.9 | 928.0 | 696.4 | 1,806.1 | 1,115.6 | 1,027.6 | 237.9 |
| sonic-rs | 13 | 42 | 1,821.0 | 871.4 | 895.3 | 1,685.1 | 997.9 | 1,008.9 | 219.5 |.md#reproduce) and the
[polygon toolchain](POLYGON.md#reproduce). Choose CPU numbers and a
load threshold suitable for the host.

```sh
git worktree add --detach ../rason-before-four db948f6
(cd ../rason-before-four && ./build.sh build //bench:rason_bench)
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --peers --stress

before=../rason-before-four/bazel-bin/bench/rason_bench
for seed in 42 8259; do
  set -- --max-busy 16 --busy-timeout 1800 --ms 40 --seed "$seed"
  if [ "$seed" = 8259 ]; then set -- "$@" --reverse; fi
  python3 bench/scans.py --tails --cpu 8 --before "$before" --cycles 6 "$@" --out "build/four-tails-$seed.json"
  python3 bench/peers.py --polygon --cpu 8 --cycles 2 "$@" --out "build/four-polygon-$seed.json"
  if [ "$seed" = 42 ]; then
    python3 bench/peers.py --polygon --cpu 13 --cycles 2 "$@" --out "build/four-polygon-cpu13-$seed.json"
  fi
  python3 bench/counters.py --cpu 13 --misses --tails --before "$before" --seed "$seed" >"build/four-counts-$seed.csv"
done
python3 bench/counters.py --cpu 8 --misses --tails --before "$before" --seed 42 >build/four-counts-cpu8-42.csv
python3 bench/counters.py --cpu 13 --misses >build/four-peer-misses.csv
```

Audit the archived samples without benchmark executables or perf access.
Replace `bench/results/` with `build/` to audit local runs.

```sh
python3 bench/report.py bench/results/four-tails-*.json
python3 bench/report.py --throughput bench/results/four-polygon-*.json
python3 bench/report.py --reference simdjson bench/results/four-polygon-*.json
python3 bench/counters.py --audit bench/results/four-counts-cpu8-42.csv --tails
for seed in 42 8259; do
  python3 bench/counters.py --audit "bench/results/four-counts-$seed.csv" --tails --seed "$seed"
done
python3 bench/counters.py --audit bench/results/four-peer-misses.csv
```
