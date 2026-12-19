# Reading eight fractional digits at a time

The [direct reader](../src/number/fixed.rt) in `a3f1ff0` delivered
**15–18% more throughput** than [the scalar accumulator](FIXED.md)
in `295a378` on the two Canada inputs. It won 45 of 48 paired timings
and retired 12.7–13.5% fewer user instructions. The two files spell
the same geometry differently. They represent one numeric workload.

## Typed polygon throughput

Each entry is median input MB/s. All seven readers produced the same
111,126 binary64 components in coordinate order for each file.

| Canada file | Run | Direct | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Serde | 42 | 1,757.7 | 904.9 | 660.5 | 1,770.1 | 1,081.4 | 1,006.5 | 228.0 |
| sonic-rs | 42 | 1,644.1 | 879.6 | 885.4 | 1,770.6 | 1,029.0 | 1,015.5 | 220.3 |
| Serde | 8259 | 1,730.2 | 899.7 | 673.9 | 1,782.4 | 1,095.1 | 1,047.1 | 235.1 |
| sonic-rs | 8259 | 1,656.5 | 891.3 | 888.1 | 1,788.6 | 1,047.2 | 1,026.2 | 225.9 |

The direct reader ranked second in all four comparisons. Its median
throughput reached 97.1–99.3% of simdjson On-Demand on Serde Canada and
92.6–92.9% on sonic-rs Canada. It won 11 of 56 pairs against simdjson
and all 56 against serde_json. Across the four comparisons, the median
throughput ratio to serde_json ranged from 1.86× to 2.66×. The best
individual pair reached 2.86×. These results do not support a 10× claim.

## Which numbers benefit?

The decoder tries one SIMD block immediately after the decimal point.
It reuses a 32-byte lookahead to skip the load when a delimiter is too
close. Near the end of the input it uses the remaining length instead.
The eight lanes each subtract ASCII zero and check the unsigned result
against nine. The decoder multiplies the digits by decimal place values
and sums them. It appends the result only when the integer part is below
100 billion, keeping the coefficient within 19 digits. The scalar loop
handles the tail or the entire fraction if the check fails.

The files represent the same geometry. Of their 111,126 components,
108,878 in the Serde file and 99,286 in the sonic-rs file have at least
eight fractional digits. For a [controlled comparison](scans.py), each
generated polygon contains 16,384 components. The width sweep fixes
the signs, integer parts and leading fractional digits. The mixed case
chooses from all seven widths independently per component.

Runs 42 and 8259 give the throughput ratio to the previous revision,
computed from median latencies. The next column counts pairs where
Rason finished faster across both runs. The final two columns give
changes in CPU counters for seed 42.

| Input | Run 42 | Run 8259 | Faster pairs | Instructions | Branches |
|---|---:|---:|---:|---:|---:|
| Serde Canada | 1.18× | 1.17× | 24/24 | −13.5% | −23.2% |
| sonic-rs Canada | 1.15× | 1.16× | 21/24 | −12.7% | −22.2% |
| Integer | 1.01× | 0.99× | 8/24 | +1.8% | <0.1% |
| Six fractional digits | 0.94× | 0.96× | 2/24 | +3.0% | +1.7% |
| Seven | 0.93× | 0.98× | 4/24 | +2.9% | +1.6% |
| Eight | 1.30× | 1.34× | 24/24 | −18.0% | −31.3% |
| Nine | 1.30× | 1.32× | 24/24 | −17.2% | −29.9% |
| Twelve | 1.23× | 1.25× | 22/24 | −15.3% | −26.3% |
| Fifteen | 1.08× | 1.13× | 24/24 | −13.7% | −23.5% |
| Sixteen | 1.18× | 1.19× | 23/24 | −13.2% | −22.7% |
| Seventeen | 1.16× | 1.14× | 24/24 | −12.8% | −22.0% |
| Mixed | 1.14× | 1.12× | 22/24 | −12.7% | −22.3% |
| Exponent | 0.99× | 1.00× | 7/24 | <0.1% | <0.1% |
| Long fraction | 0.94× | 0.98× | 3/24 | <0.1% | <0.1% |

Eight- and nine-digit fractions gained 30–34% throughput. Mixed widths
gained 12–14%. The extra checks cost 2–7% throughput on six- and
seven-digit fractions, where the SIMD block could never help. The long
fraction control also lost 2–6% with almost unchanged instruction counts.
The counters alone cannot explain that regression.

The [revision counters](results/eight-counters.csv) show a saving of
about 52 instructions per component from eight through seventeen digits.
The absolute saving stays roughly constant because only the first eight
digits use the vector reduction.

## Cross-library counters

The table shows billions of user instructions for the whole process.
Each [driver](POLYGON.md#what-each-driver-does) read the full JSON and
produced 889,008 bytes of binary64 coordinates matching the [reference](polygon.py).
The serde_json build enabled `float_roundtrip`. The simd-json measurement
includes restoring mutable input. A separate `-0.0` probe returned positive
zero from sonic-rs and negative zero from all other paths.

| Canada file | Rason direct | Rason indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|
| Serde | 4.380 | 8.025 | 9.011 | 3.928 | 6.694 | 5.594 | 31.542 |
| sonic-rs | 4.200 | 7.467 | 7.112 | 3.479 | 6.279 | 4.985 | 30.526 |

In the [peer counters](results/eight-peer-counters.csv), Rason direct
still executed 11.5–20.7% more instructions and 43–46% more branches
than simdjson On-Demand. Counts include setup, one warmup and 120 timed
decodes per process. Linux `perf stat` counted user-space instructions
and branches on logical CPU 5 of a shared Ryzen AI MAX+ 395. Each row
comes from one invocation. Host load varied during collection.

## Timing method

The [peer comparison](results/eight-polygon-42.json) and its
[reversed run](results/eight-polygon-8259.json) rotate the seven drivers
over 14 rounds per file. The [revision comparison](results/eight-fractions-42.json)
and [reverse](results/eight-fractions-8259.json) alternate two drivers over
12 rounds per input. The 1,064 samples ran on logical CPU 8, targeting
40 ms each after one warmup. Input loading, calibration and output
checks happen outside the timer.

The [load guard](load_guard.py) retried samples above 16 busy CPUs
or below 75% child CPU share. Runs 42 and 8259 required 13 and 25
retries for peers and 49 and 1 for revisions. The shared host still
introduces variability in frequency and contention.

## Correctness

The [proofs](https://github.com/relationalproof/rason/blob/db948f6/proofs/Eight.antt) cover digit validation and the exact
coefficient update. The [proof boundary](../CONFORMANCE.md#proof-boundary)
describes the remaining checks for binary64 conversion. Tests substitute
every byte in every lane, then exercise cursor offsets, malformed tokens,
negative zero and the 19-digit limit through the reader.

Both Rason paths matched an integer-based [rounding oracle](check_floats.py)
on 1,114,770 signed inputs, including one million around random midpoints.
All seven paths agreed on 20 additional generated polygons.

## Reproduce

Use the [build prerequisites](PEERS.md#reproduce) and the
[polygon toolchain](POLYGON.md#reproduce). The CSV audits rebuild the
inputs and expected bytes and check the driver sets, counts and consistency
of recorded binary hashes. They can run without the executables or Linux
performance counter access.

```sh
python3 bench/counters.py --audit bench/results/eight-counters.csv
python3 bench/counters.py --audit bench/results/eight-peer-counters.csv

git worktree add --detach ../rason-before-eight 295a378
(cd ../rason-before-eight && ./build.sh build //bench:rason_bench)
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --peers --stress

before=../rason-before-eight/bazel-bin/bench/rason_bench
python3 bench/counters.py --cpu 5 --before "$before" > build/eight-counters.csv
python3 bench/counters.py --cpu 5 > build/eight-peer-counters.csv
```

For wall-clock measurements, choose a CPU and load limit appropriate
for your host. These commands compare both revisions and all seven
drivers in separate runs. To audit the archived timings instead, run the
last three commands with `bench/results/` in place of `build/`.

```sh
for seed in 42 8259; do
  set -- --cpu 8 --max-busy 16 --busy-timeout 1800 --ms 40 --seed "$seed"
  if [ "$seed" = 8259 ]; then set -- "$@" --reverse; fi
  python3 bench/peers.py --polygon --cycles 2 "$@" --out "build/eight-polygon-$seed.json"
  python3 bench/scans.py --fractions --before "$before" --cycles 6 "$@" --out "build/eight-fractions-$seed.json"
done

python3 bench/report.py build/eight-fractions-*.json
python3 bench/report.py --throughput build/eight-polygon-*.json
python3 bench/report.py --reference simdjson build/eight-polygon-*.json
```
