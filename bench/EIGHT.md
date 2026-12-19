# Reading eight fractional digits at a time

The [direct reader](../src/number/fixed.rt) in `a3f1ff0` retired
**12.7–13.5% fewer user instructions** than [the scalar accumulator](FIXED.md)
in `295a378` on the two Canada inputs. The benefit depends on the spelling
of the numbers. On six- and seven-digit fractions it used about 3% more
instructions. These counters measure CPU work. Throughput also depends
on instruction cost, parallelism and memory access.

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

| Input | Change in instructions | Change in branches |
|---|---:|---:|
| Serde Canada | −13.5% | −23.2% |
| sonic-rs Canada | −12.7% | −22.2% |
| Integer | +1.8% | <0.1% |
| Six fractional digits | +3.0% | +1.7% |
| Seven | +2.9% | +1.6% |
| Eight | −18.0% | −31.3% |
| Nine | −17.2% | −29.9% |
| Twelve | −15.3% | −26.3% |
| Fifteen | −13.7% | −23.5% |
| Sixteen | −13.2% | −22.7% |
| Seventeen | −12.8% | −22.0% |
| Mixed | −12.7% | −22.3% |
| Exponent | <0.1% | <0.1% |
| Long fraction | <0.1% | <0.1% |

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

## Correctness

The [proofs](../proofs/Eight.antt) cover digit validation and the exact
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
drivers in separate runs.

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
