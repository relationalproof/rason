# One digit after a full decimal group

The [previous reader](PAIRED.md) improved the two Canada documents,
but it lost every pair at one and nine decimal places. This study
compares the next revisions against that reader (`81bca27`). Each
driver extracts the first polygon into a flat vector of binary64
coordinates. The Canada files are different decimal
spellings of the same geometry. These comparisons cover typed
decoding. They do not measure parsing into a DOM or serialization.

**At nine fractional places the selected reader used 20–26% fewer
cycles in the two runs and won 37 of 40 pairs.** Both runs used
about 16% fewer instructions. The gain depends on the coefficients.
Shuffling values around the new cutoff erased it. Neither Canada
document showed a consistent cycle reduction. Integer inputs and
several shorter widths regressed.

The final version uses a [ten-entry divisor table](../src/number/fixed.rt).
It keeps the original division rule through eight places and extends
it to nine places only for coefficients below `10^15`. This keeps
all 16-digit coefficients on the same path at nine places. We chose
this narrower change because wider division also slowed mixed
inputs in the timed trials.

## Isolating digit collection and conversion

One, nine and seventeen places leave a single digit after zero, one
or two full SIMD groups. The [scalar step](../proofs/Lib.antt)
checks the final byte and verifies the coefficient, number state and
fraction length. Calling it inside the existing width branches gives
each call a known offset. The earlier [shared step](PAIRED.md)
merged the branches first.

A second cost appears when converting the coefficient to binary64.
One floating-point division gives the correctly rounded quotient
when both integer operands are exactly representable. A coefficient
above `2^53` can already round on conversion, so using division
unconditionally would risk rounding twice. Larger coefficients
retain the reciprocal interval check and full decimal fallback.

| [Result prefix](results/) | Revision | What changed |
|---|---|---|
| localdigit | `ad88aa4` | Use a scalar step at the known final position, unchanged conversion |
| divide13 | `7bb1f92` | Allow division through 13 places for coefficients at most `2^53` |
| divide15 | `b3da7c7` | Extend that same test to 15 places |
| decimal15 | `3449248` | Require fewer than `10^15` coefficient units for every division |
| grouped12 | `b876908` | Restore the original limit through eight places, then use the decimal limit for 9–12 |
| indexed12 | `803e4a0` | Look up the divisor and coefficient limit together |
| indexed9 | `0d3354c` | Limit the extra division path to nine places |
| flat9 | `1fe6e53` | Use ten 32-bit divisors and a separate coefficient check for nine places |

## What happens at the cutoffs?

Changing the order of the same coefficients can make the conversion
branch hard to predict. The existing `--coefficients` suite covers
16-digit numbers on both sides of `2^53`. At nine places, `divide15`
saved instructions but used 27–30% more cycles on shuffled inputs.
The [new controls](scans.py) check whether moving the cutoff just
moves the regression.

Run `--cutoffs` with `scans.py`, `counters.py` or `peers.py`.
The 28 documents cross two limits at seven scales in two orders.
Each has 8,192 components with the same offsets relative to the
first coefficient above the limit. These are `10^15` for the
decimal limit and `2^53 + 1` for the binary one. The grouped order
puts the lower half first. The shuffled order uses one permutation
for every scale and both boundaries. Each pair of orders preserves
the exact multiset of numbers.

The decimal cutoff itself caused a penalty at 13 places. With
`decimal15`, shuffling around that cutoff cost 18–28% more cycles
than the baseline and increased branch misses roughly 27-fold.
Keeping a tighter limit on the number of decimal places avoids
that decision at 13 places.

On the final reader, the shuffled decimal boundary at nine places
still cost 1.7% and 2.3% more cycles (3 wins in 12 pairs). At the
binary boundary the changes were +40.1% and −2.9% (4 wins).
The uniform width sweep uses small whole parts and never exercises
either cutoff at nine places.

## Final reader against the previous revision

Each column shows seed 42 on CPU 8 followed by seed 8259 on CPU 9.
The [first](results/flat9-repeat-42.csv) and
[second](results/flat9-repeat-8259.csv) runs each used 20 alternating
pairs and 80 decodes per measured invocation. Changes are ratios of
medians minus one. A win means fewer user-space cycles in that pair.
Host load varied during the runs. Cycle counts include contention
while scheduled and cannot establish elapsed throughput.

| Input | Instruction change | Cycle change | Cycle wins |
|---|---:|---:|---:|
| serde-canada | +0.0% / +0.0% | +0.8% / -0.6% | 19/40 |
| sonic-canada | +0.0% / +0.0% | +10.6% / -1.4% | 14/40 |
| integer | +0.0% / +0.0% | +1.4% / +8.0% | 6/40 |
| fixed | +0.5% / +0.5% | +3.8% / +0.4% | 12/40 |
| exponent | +0.0% / +0.0% | +1.1% / -1.7% | 16/40 |
| long | +0.0% / +0.0% | +4.8% / +3.9% | 9/40 |
| width-1 | -13.2% / -13.2% | +24.4% / -2.5% | 22/40 |
| width-2 | +0.5% / +0.5% | -25.4% / +8.0% | 20/40 |
| width-3 | +0.5% / +0.5% | +36.1% / +8.6% | 7/40 |
| width-4 | +0.5% / +0.5% | +0.1% / +6.0% | 17/40 |
| width-5 | +0.5% / +0.5% | +1.3% / +2.1% | 17/40 |
| width-6 | +0.5% / +0.5% | +2.9% / +5.6% | 13/40 |
| width-7 | +0.5% / +0.5% | +5.5% / +5.2% | 7/40 |
| width-8 | +0.5% / +0.5% | +4.0% / +7.0% | 13/40 |
| width-9 | -16.2% / -16.1% | -20.4% / -26.1% | 37/40 |
| width-10 | +0.0% / +0.0% | +1.5% / +4.0% | 16/40 |
| width-11 | +0.0% / +0.0% | +1.0% / -2.2% | 22/40 |
| width-12 | +0.0% / +0.0% | +0.1% / +1.2% | 18/40 |
| width-13 | +0.0% / +0.0% | -0.3% / -2.1% | 25/40 |
| width-14 | +0.0% / +0.0% | +0.7% / +0.7% | 17/40 |
| width-15 | +0.0% / +0.0% | +0.4% / -3.6% | 18/40 |
| width-16 | +0.0% / +0.0% | -1.4% / +0.9% | 17/40 |
| width-17 | +0.0% / +0.0% | -2.4% / -4.0% | 28/40 |
| mixed | -2.2% / -2.2% | -2.8% / -3.5% | 28/40 |
| mixed-all | -1.4% / -1.4% | -8.4% / +0.3% | 26/40 |

The median change within individual nine-place pairs was −19.6%
when the baseline went first (19/20 wins) and −25.1% when the new
reader went first (18/20). The one-place instruction reduction did
not translate into a repeatable cycle improvement. The three-place
and integer losses persisted across both runs despite small or
negligible changes in instruction count.

The [width sweep](scans.py) varies the number of fractional digits
on 16,384 components per document. The mixed case samples 7, 8, 9,
12, 15, 16 and 17 places. The mixed-all case samples 1 through 17.

## Seven readers on the final version

Each entry divides a reader's median cycles by Rason Direct's median
cycles. Values above one favor Direct. Each driver occupied each of
the seven positions once per document and seed, with 20 decodes per
invocation. Columns show CPU 11 with seed 42 and CPU 10 with seed
8259. The [Canada](results/flat9-canada-42.csv) and
[cutoff](results/flat9-cutoffpeers-42.csv) files include all rotations.

| Input | Rason Index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.49× / 2.53× | 3.23× / 3.17× | 2.43× / 2.38× | 2.14× / 2.01× | 2.16× / 2.15× | 11.43× / 11.06× |
| sonic-canada | 2.12× / 2.54× | 2.35× / 2.67× | 2.21× / 2.10× | 1.78× / 1.91× | 1.89× / 1.86× | 9.75× / 10.57× |
| decimal-shuffled-9 | 1.96× / 1.92× | 1.73× / 1.74× | 2.06× / 2.01× | 1.64× / 1.66× | 1.48× / 1.51× | 8.71× / 8.63× |
| binary-shuffled-9 | 2.21× / 2.22× | 2.43× / 2.56× | 2.33× / 2.54× | 1.86× / 1.89× | 1.80× / 1.87× | 9.70× / 9.65× |

The Canada ratios for serde_json range from 2.35× to 3.23× in
cycles. They do not support a 10× speedup claim. The separate
negative-zero probe returned positive zero for sonic-rs and preserved
the sign for the other six readers.

## Elapsed time for the prototypes

The timing guard requires at most 16 busy CPUs across the host
and at least 75% child CPU time during each invocation. Both final
runs (revision comparison and seven readers) timed out waiting for
acceptable load within 120 seconds. There is no final MB/s result.

These measurements belong to earlier revisions. Each cell gives
baseline time divided by prototype time per document, using medians
for seeds 42 and 8259, followed by the total pairs won out of 16.
Higher ratios favor the prototype. Each seed used eight rounds with
a 30 ms target. The second seed reversed the starting order.
The scalar step ran on CPUs 8 and 9, the other comparisons on 3 and 5.

| Input | localdigit | grouped12 | indexed12 | indexed9 |
|---|---:|---:|---:|---:|
| serde-canada | 1.00× / 1.00× (8) | 0.92× / 0.98× (5) | 0.98× / 0.98× (3) | 0.99× / 1.00× (7) |
| sonic-canada | 0.97× / 0.97× (3) | 0.91× / 0.97× (6) | 0.96× / 0.97× (3) | 0.97× / 1.06× (4) |
| integer | 0.93× / 0.90× (5) | 0.94× / 0.95× (5) | 0.96× / 0.96× (1) | 0.96× / 0.62× (2) |
| width-1 | 1.09× / 1.02× (13) | 1.12× / 1.14× (16) | 1.01× / 1.05× (12) | 1.04× / 1.04× (14) |
| width-3 | 0.98× / 0.97× (5) | 1.00× / 0.98× (5) | 1.00× / 0.96× (4) | 1.01× / 1.06× (10) |
| width-9 | 0.97× / 0.98× (1) | 1.20× / 1.32× (16) | 1.22× / 1.18× (16) | 1.29× / 1.22× (16) |
| width-10 | 0.99× / 0.98× (4) | 1.06× / 1.11× (15) | 1.15× / 1.16× (16) | 0.88× / 0.82× (4) |
| width-11 | 0.97× / 1.02× (6) | 1.18× / 1.16× (14) | 1.15× / 1.17× (16) | 1.29× / 1.01× (7) |
| width-12 | 0.98× / 1.01× (4) | 1.21× / 1.12× (16) | 1.16× / 1.15× (16) | 1.02× / 0.92× (7) |
| mixed | 1.01× / 1.04× (11) | 0.77× / 0.92× (3) | 0.89× / 0.93× (1) | 1.02× / 1.06× (13) |
| mixed-all | 1.00× / 1.01× (12) | 0.92× / 0.89× (1) | 0.87× / 0.86× (3) | 0.98× / 0.89× (8) |

In the [first](results/indexed12-polygon-42.json) and
[second](results/indexed12-polygon-8259.json) seven-reader timing
runs, indexed12 decoded serde-canada at 2,562.5 and 2,646.0 MB/s
and sonic-canada at 2,262.3 and 2,319.3 MB/s. These runs used 14
rounds per seed. Use the following command for every reader.

```bash
python3 bench/report.py bench/results/indexed12-polygon-*.json --throughput
```

## Correctness and reproduction

The [divisor proof](../proofs/Fixed.antt) checks the actual table
entries, the operand bounds for exact integer conversion, and the
nonzero divisor used to exclude NaN. See the [proof boundary](../CONFORMANCE.md#proof-boundary)
for the remaining assumptions. [Native tests](../src/typed_tests.rt)
pin both signs of the numbers next to each limit, with and without
enough trailing bytes for the 32-byte lookahead. The
[integer oracle](check_floats.py) rounds exact rational numbers using
integer division. All seven readers and the timing reference must
match it on 458,752 components in the new suite.

The machine ran Linux on a Ryzen AI MAX+ 395 with Rattle `3237c1496`.
Peer versions were serde_json 1.0.157 with `float_roundtrip`, simdjson
5.2.0 On-Demand, sonic-rs 0.5.12, simd-json 0.19.0 and Go 1.27.3.
See [setup](POLYGON.md#reproduce) and [driver details](POLYGON.md#what-each-driver-does).
The [corpus loader](common.py) fetches and verifies missing files
on first use. The following commands use the current benchmark
harness with saved executables for each revision.
Use available CPU IDs on your machine.

```bash
set -e
mkdir -p build
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers

# Run once for each recorded commit, including the baseline.
save_reader() {
  git worktree add --detach "../rason-$1" "$2"
  (cd "../rason-$1" && ./build.sh build //bench:rason_bench)
  cp "../rason-$1/bazel-bin/bench/rason_bench" "build/$1"
}
save_reader base 81bca27
save_reader localdigit ad88aa4
save_reader divide13 7bb1f92
save_reader divide15 b3da7c7
save_reader decimal15 3449248
save_reader grouped12 b876908
save_reader indexed12 803e4a0
save_reader indexed9 0d3354c
save_reader flat9 1fe6e53
```

### Revision comparisons

Perf counts user-space events, including startup and warmup. The
two seeds ran concurrently on separate logical CPUs. Some suites
overlapped. Each pair reverses the preceding pair's execution order.
The commands below run sequentially for convenience.

```bash
set -e
for tag in localdigit divide13 divide15 decimal15 grouped12 indexed12 indexed9 flat9; do
  for seed in 42 8259; do
    count=13 short=6 repeat=8
    if [ "$seed" = 8259 ]; then count=12 short=7 repeat=9; fi
    if [ "$tag" = localdigit ]; then short=$count; fi
    compare() {
      python3 bench/counters.py "--$1" --before build/base --candidate "build/$tag" --cpu "$2" --pairs "$3" --iterations "$4" --seed "$seed" >"build/$tag-$5-$seed.csv"
    }
    compare tails "$short" 6 60 tails
    if [ "$tag" != localdigit ]; then compare coefficients "$count" 6 60 coefficients; fi
    case "$tag" in
      decimal15|grouped12|indexed12|indexed9|flat9) compare cutoffs "$count" 6 60 cutoffs ;;
    esac
    case "$tag" in
      divide13|grouped12) compare floats "$repeat" 20 80 controls ;;
      flat9) compare tails "$repeat" 20 80 repeat ;;
    esac
  done
done
```

Use the same executable for every sample. `--candidate` selects a
saved binary with `--before`. Without it the current build is used.
The timing runner rechecks both hashes before writing its report.

```bash
tag=flat9
python3 bench/scans.py --tails --candidate "build/$tag" --before build/base --cycles 4 --ms 30 --cpu 3 --seed 42 --max-busy 16 --busy-timeout 120 --out "build/$tag-tails-42.json"
python3 bench/scans.py --tails --candidate "build/$tag" --before build/base --cycles 4 --ms 30 --cpu 5 --seed 8259 --reverse --max-busy 16 --busy-timeout 120 --out "build/$tag-tails-8259.json"
```

### Seven readers

These commands use the active benchmark executable. Check out the
chosen revision's reader and rebuild before running them. The
indexed12 and flat9 timing commands use the same settings.

```bash
set -e
./build.sh build //bench:rason_bench
python3 bench/peers.py --polygon --cycles 2 --ms 30 --cpu 2 --seed 42 --max-busy 16 --busy-timeout 120 --out build/flat9-polygon-42.json
python3 bench/peers.py --polygon --cycles 2 --ms 30 --cpu 4 --seed 8259 --reverse --max-busy 16 --busy-timeout 120 --out build/flat9-polygon-8259.json
for seed in 42 8259; do
  cpu=11
  if [ "$seed" = 8259 ]; then cpu=10; fi
  python3 bench/counters.py --rotate --iterations 20 --cpu "$cpu" --seed "$seed" >"build/flat9-canada-$seed.csv"
  python3 bench/counters.py --rotate --cutoffs --iterations 20 --cpu "$cpu" --seed "$seed" >"build/flat9-cutoffpeers-$seed.csv"
done
```

### Audit the saved results

With the corpus available, the following Bash commands check all
50 counter files (18,092 rows) and read the ten timing reports.
They need no performance counters.

```bash
set -e
for f in bench/results/{localdigit,divide13,divide15,decimal15,grouped12,indexed12,indexed9,flat9}-*.csv; do
  stem=${f%.csv}
  seed=${stem##*-}
  stem=${stem%-*}
  suite=${stem##*-}
  case "$suite" in
    controls) options=(--floats --pairs 20) ;;
    repeat) options=(--tails --pairs 20) ;;
    canada) options=(--rotate) ;;
    cutoffpeers) options=(--cutoffs --rotate) ;;
    *) options=("--$suite" --pairs 6) ;;
  esac
  python3 bench/counters.py "${options[@]}" --seed "$seed" --audit "$f"
done
for f in bench/results/{localdigit,grouped12,indexed12,indexed9,flat9}-*.json; do
  if [ -f "$f" ]; then python3 bench/report.py "$f" >/dev/null; fi
done
```
