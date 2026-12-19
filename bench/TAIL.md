# Variable-width SIMD decoding of decimal fractions

Rason `9953a93` used **20% fewer user-space CPU cycles** for the
seven-width mixture and **29–30% fewer** for the seventeen-width
mixture than the [previous reader](FOUR.md) in `96748fa`. It used fewer
cycles in all 24 pairs on those two inputs. The two Canada fixtures
needed 8–12% fewer cycles in the median, with wins in 23 of 24 pairs.
The results also show regressions for several short, fixed widths.

These are Linux performance counters on a busy, shared Ryzen AI MAX+ 395.
They measure work while the process runs in user space. They cannot tell
us the wall-clock throughput of this revision. Sustained host load kept
the new timing run from satisfying the original load guard. The [earlier MB/s
results](FOUR.md) apply to the previous revision only.

## Why vary the width?

The previous reader could process eight digits, then four, then finish
one digit at a time. A mixture of lengths made the branch outcomes and
loop counts less predictable. With seventeen widths, the new reader
executed about 1% more instructions and incurred 58–59% fewer branch
misses. That pattern is consistent with spending less time recovering
from mispredictions. The counters cover a whole process and cannot
attribute the saving to an individual branch.

The [reader](../src/number/fixed.rt) uses the existing lookahead to
estimate the remaining digits. It tries a full eight-digit block, then
a variable block of one to eight digits. Both use the same reduction.
For example, with a width of three the active lanes must contain digits
and have weights 100, 10 and 1. The other five lanes accept any byte
and contribute zero. The weight immediately before the window gives
the scale factor 1,000 for the accumulated prefix.

Each load requires eight available bytes. If a load would cross the
end of the input, the coefficient is too large, or validation fails,
the scalar reader resumes from the same position. The lookahead never
authorizes a digit or advances the cursor.

## Revision measurements

Each percentage is the change in the median event count relative to
the previous revision. Negative values mean fewer events. The final
column counts pairs where Rason used fewer cycles. Columns A and B
refer to separate runs with different seeds and cores.

* [A](results/tail-counts-42.csv) used seed 42 on CPU 13.
* [B](results/tail-counts-8259.csv) used seed 8259 on CPU 10.

Each of the 25 workloads ran six pairs per run, alternating which
binary ran first. The 600 process measurements include setup, one
warmup and 60 decodes. Each process ran on the indicated logical CPU.
We recorded user instructions, branches, branch misses and cycles.
The [collector](counters.py) rejects incomplete or multiplexed events
and checks every driver's complete output before collecting counters.

| Fraction digits or input | Instructions A | Instructions B | Misses A | Misses B | Cycles A | Cycles B | Fewer cycles |
|---|---:|---:|---:|---:|---:|---:|---:|
| Serde Canada | −7.0% | −7.0% | −72.8% | −72.1% | −12.1% | −10.8% | 11/12 |
| sonic-rs Canada | −3.9% | −3.9% | −51.6% | −52.0% | −9.9% | −8.3% | 12/12 |
| Integer | −0.4% | −0.4% | +6.2% | +4.3% | +4.3% | −1.6% | 5/12 |
| Six-digit control | −3.5% | −3.5% | −9.1% | −3.8% | −9.2% | −5.2% | 10/12 |
| Exponent | <0.1% | <0.1% | <0.1% | <0.1% | −6.6% | +3.9% | 5/12 |
| Long fraction | <0.1% | <0.1% | −1.5% | +1.6% | −2.3% | +10.0% | 7/12 |
| 1 | +20.1% | +20.1% | −2.2% | −9.2% | +15.5% | −15.0% | 3/12 |
| 2 | +13.1% | +13.1% | −8.4% | −6.9% | +5.1% | +10.3% | 2/12 |
| 3 | +6.8% | +6.8% | −13.6% | −7.6% | +0.8% | +2.0% | 3/12 |
| 4 | +7.3% | +7.3% | +3.2% | +3.3% | +8.6% | +6.6% | 2/12 |
| 5 | +1.6% | +1.6% | −3.1% | −2.5% | +1.8% | −0.6% | 5/12 |
| 6 | −3.5% | −3.5% | −1.0% | −1.3% | −1.9% | −5.6% | 8/12 |
| 7 | −8.1% | −8.1% | −5.7% | −7.3% | −9.2% | −11.3% | 12/12 |
| 8 | −1.7% | −1.7% | +1.8% | +14.2% | +1.5% | +13.6% | 6/12 |
| 9 | +15.4% | +15.4% | −10.7% | −8.3% | +7.9% | +8.3% | 1/12 |
| 10 | +9.8% | +9.8% | −10.8% | −11.6% | +3.3% | +3.9% | 2/12 |
| 11 | +4.7% | +4.7% | −18.7% | −13.2% | −5.5% | −3.5% | 11/12 |
| 12 | +5.0% | +5.0% | −3.5% | −5.1% | +2.5% | +3.5% | 5/12 |
| 13 | +0.3% | +0.3% | −6.7% | −7.5% | −1.0% | −1.9% | 9/12 |
| 14 | −3.9% | −3.9% | −14.6% | −9.7% | −9.0% | −7.4% | 12/12 |
| 15 | −7.9% | −7.9% | −11.2% | −12.0% | −10.7% | −12.5% | 12/12 |
| 16 | −11.5% | −11.5% | −22.0% | −18.1% | −14.8% | −4.2% | 9/12 |
| 17 | −11.1% | −11.1% | −15.8% | −8.8% | −15.7% | −13.1% | 9/12 |
| Mixed (7 widths) | −3.7% | −3.7% | −48.0% | −44.8% | −19.8% | −20.0% | 12/12 |
| Mixed (17 widths) | +1.2% | +1.1% | −59.0% | −58.0% | −29.3% | −29.5% | 12/12 |

The [generator](scans.py) keeps the signs, integer parts and leading
digits fixed for widths 1–17. Each polygon contains 16,384 components.
The first mixture chooses among 7, 8, 9, 12, 15, 16 and 17 digits.
The second samples all 17 widths. The six-digit control shares values
with the exponent and long-fraction controls.

Processing only one or two active lanes can cost extra work. A single
fractional digit requires 20% more instructions. The two cycle medians
for that case moved in opposite directions. Four and nine digits cost
about 7–9% more cycles in both runs. Even the exponent and long controls
show some variation in cycles with stable instruction counts. Host
contention, cache effects and scheduling limit the precision of the
cycle comparisons.

## Cross-library check

The two Canada inputs use different spellings of the same geometry.
All seven [drivers](POLYGON.md#what-each-driver-does) matched all
889,008 output bytes. The table gives billions of retired user
instructions from [one measurement per driver](results/tail-peers.csv)
on CPU 13 with the same iteration count. Instruction counts alone
cannot rank the libraries by speed.

| File | Rason direct | Rason indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|
| Serde Canada | 1.985 | 4.046 | 4.543 | 2.183 | 3.375 | 2.820 | 15.909 |
| sonic-rs Canada | 1.963 | 3.764 | 3.586 | 1.942 | 3.166 | 2.513 | 15.391 |

## Correctness

The [AnTT proof](../proofs/Tail.antt) checks every possible width against
the tables in the implementation. Arbitrary values in inactive lanes
cannot invalidate a digit prefix or affect its coefficient. It also
checks the power of ten, the decimal scale and the number automaton.
The [proof boundary](../CONFORMANCE.md#proof-boundary) explains the
remaining reliance on tests for final binary64 conversion.

The block tests cover all 10,000 four-digit values and 16,384 byte
substitutions across widths and lane positions. Another 816 inputs
substitute punctuation that passes the lookahead range check. The
direct and owned readers reject each at the same offset.
The direct reader and
indexed reader matched the integer [rounding oracle](check_floats.py)
on 1,114,770 signed inputs. All seven drivers matched on 20 generated
polygons.

## Reproduce

Use the [polygon toolchain](POLYGON.md#reproduce) and Linux perf with
permission to count user events. Choose available logical CPUs.

```sh
git worktree add --detach ../rason-before-tail 96748fa
(cd ../rason-before-tail && ./build.sh build //bench:rason_bench)
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --peers --stress
before=../rason-before-tail/bazel-bin/bench/rason_bench
for seed in 42 8259; do
  cpu=13
  if [ "$seed" = 8259 ]; then cpu=10; fi
  python3 bench/counters.py --cpu "$cpu" --iterations 60 --tails --before "$before" --pairs 6 --seed "$seed" >"build/tail-counts-$seed.csv"
done
python3 bench/counters.py --cpu 13 --iterations 60 --misses >build/tail-peers.csv
```

The audit regenerates input and output hashes and verifies CPU, iteration
count, driver order, recorded executable hash consistency and complete
pairs. It does not need perf or the executables. To audit local results,
replace `bench/results/` with `build/`.

```sh
for seed in 42 8259; do
  python3 bench/counters.py --tails --pairs 6 --seed "$seed" --audit "bench/results/tail-counts-$seed.csv"
done
python3 bench/counters.py --audit bench/results/tail-peers.csv
```

For wall-clock comparisons use the same [load guard](load_guard.py)
as in the previous benchmark. It requires at least 75% child CPU share
and at most 16 busy CPUs on this host.

```sh
for seed in 42 8259; do
  set -- --cpu 8 --max-busy 16 --busy-timeout 1800 --ms 40 --seed "$seed"
  if [ "$seed" = 8259 ]; then set -- "$@" --reverse; fi
  python3 bench/scans.py --tails --before "$before" --cycles 6 "$@" --out "build/tail-widths-$seed.json"
  python3 bench/peers.py --polygon --cycles 2 "$@" --out "build/tail-polygon-$seed.json"
done
python3 bench/report.py build/tail-widths-*.json
python3 bench/report.py --throughput build/tail-polygon-*.json
```
