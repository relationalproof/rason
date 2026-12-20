# Resolving binary64 midpoints without rescanning

On a generated polygon whose decimal coordinates are immediately
beside rounding midpoints, the [direct reader](../src/number/fixed.rt)
used **48.51% fewer instructions and 39.12% fewer cycles** than
[`905bdb3`](REDUCTION.md). It won all 80 alternating pairs on four
logical CPUs. On the two Canada files the cycle changes were −1.84%
and +0.67%. The fixed six-place control cost 4.48% more cycles.

This experiment measures complete, validated extraction of a flat
vector of binary64 coordinates. It targets a rare case in that task.
The [CSV archive](results/) includes ordinary inputs and regressions.

## Why the reader can decide

The reciprocal multiplication estimates a decimal coefficient divided
by a power of ten. Let `N` be the coefficient after normalization, `p`
the number of decimal places, `b` the exponent bias from the table
and `h` the high product word. In high-word units the exact magnitude is

```text
x = N × 2^(1023 − b) / 10^p
h < x < h + 2
```

Rounding to 53 significant bits gives spacing `s` of 1024 or 2048.
The old code declined a narrow interval containing a midpoint. Direct
decoding could then scan and convert the token again. Since midpoints
are integers in these units, the only interior candidate is `h + 1`.
The new code compares `N × 2^(1023 − b)` and `(h + 1) × 10^p` in
unsigned 128-bit arithmetic. The smaller numerator selects the lower
significand, the larger selects its successor, and equality selects
the even neighbor. No division or second input pass is needed.

The selected implementation adds half a spacing to `h`, so the low
bits can detect a crossing and the upper bits give the ordinary
rounded result. The [AnTT proofs](../proofs/Fixed.antt) bound the
product to leave room for the addition, identify the midpoint on a
narrow rejection, check the denominators and establish the resolver's
choice, including ties. For a discarded suffix, the interval can be
as wide as 18 units. The reader still checks the wider interval and
can compare the retained endpoints or defer to the full converter.
See [the verification boundary](../CONFORMANCE.md#proof-boundary)
for the scope of the arithmetic proofs and end-to-end testing.

## Controls

The [generator](scans.py) samples 2,048 adjacent binary64 pairs in
`[64, 100)` per seed. Their spacing is 2⁻⁴⁶. The midpoint between
`n / 2^46` and `(n + 1) / 2^46` is `(2n + 1) / 2^47`. Set
`q = floor((2n + 1) × 10^17 / 2^47)`. All spellings have two integer
digits and 17 fractional digits.

* **Near** uses coefficients `q` and `q + 1`.
* **Far** uses `q − 355` and `q + 356`. Both remain on their original
  sides of the midpoint and within the same rounding bins.
* **Grouped**, **alternating** and **shuffled** put half of the pairs
  near the midpoint and half farther away.

All five polygons per seed have the same byte count and identical
decoded bits. [Tests](test_scans.py) recover each midpoint from its
two adjacent outputs and check the decimal offsets. For seeds 42 and
8259 all seven drivers and the timing reference matched the independent
[integer rounding oracle](check_floats.py) on 40,960 components.
The [native cases](../src/typed_tests.rt) also test exact positive
and negative ties, where the lower and upper neighbors alternate in
parity. A [scale-19 test](../src/number/fixed.rt) includes a carry
into the next binade.

## Candidate selection

Each screening run compares a candidate to the same `shift8`
baseline (`905bdb3`). The reader names below are file prefixes.

| Reader | Revision | Change |
|---|---|---|
| guard9 | `2439f18` | Test nine low bits before checking the midpoint |
| exact9 | `450fd9a` | Add the exact resolver to guard9 |
| exactmid | `593be49` | Remove the extra low-bit branch |
| inmiddle | `8d20fa6` | Inline the resolver |
| oddmid | `07d01ab` | Share an aligned word and test parity |
| halfup | `e3b16dc` | Translate by half a spacing before checking the low bits |

The preliminary branch performed poorly on the far control. Many
values around a quarter spacing also passed the low-bit filter.
The aligned version added 2.0–2.3% instructions on Canada. We chose
`halfup` for its lower instruction count on both files and its
reduction in cycles near midpoints. It still rounds ties to even.
The binary matched the rebuild after adding the tests (SHA-256
`a09adf70792b6ac8f3540400ed6759c3fc7579e18c758e9bfb82755810f159d3`).

## Paired counter results

The table pools 20 alternating pairs per seed in the `repeat` and
`confirm` runs (and `repeatmid`, `confirmmid`). The four seeds were
42, 8259, 1337 and 65537. Canada stays fixed across seeds. Each
column reports the median of per-pair changes, candidate divided by
baseline minus one. Negative values mean less work. Each order has
40 observations. Wins count pairs with fewer user-space cycles.

| Input | Instructions | Cycles | Baseline first | Candidate first | Wins |
|---|---:|---:|---:|---:|---:|
| serde-canada | -0.94% | -1.84% | -1.41% | -3.52% | 45/80 |
| sonic-canada | -1.00% | +0.67% | -0.31% | +1.05% | 36/80 |
| integer | +0.57% | +3.80% | +3.80% | +3.84% | 33/80 |
| fixed | -0.51% | +4.48% | +4.36% | +5.07% | 19/80 |
| exponent | -0.00% | -2.14% | -1.17% | -2.78% | 49/80 |
| long | -1.22% | +1.96% | -0.68% | +3.22% | 37/80 |
| width-1 | -0.65% | +2.76% | +1.29% | +3.33% | 31/80 |
| width-2 | -0.51% | +2.96% | +3.13% | +2.70% | 20/80 |
| width-3 | -0.51% | +3.95% | +3.95% | +3.86% | 13/80 |
| width-4 | -0.51% | +4.00% | +4.35% | +3.76% | 8/80 |
| width-5 | -0.51% | +3.12% | +2.48% | +4.57% | 19/80 |
| width-6 | -0.51% | +3.29% | +2.80% | +4.45% | 22/80 |
| width-7 | -0.51% | +2.99% | +2.93% | +3.79% | 22/80 |
| width-8 | -0.51% | +3.21% | +3.81% | +2.81% | 19/80 |
| width-9 | -0.51% | +2.64% | +2.28% | +2.74% | 21/80 |
| width-10 | -1.05% | -2.45% | -2.57% | -2.05% | 65/80 |
| width-11 | -1.07% | -2.84% | -3.05% | -2.73% | 65/80 |
| width-12 | -1.11% | -3.21% | -3.01% | -3.30% | 59/80 |
| width-13 | -1.04% | -2.82% | -2.97% | -2.47% | 62/80 |
| width-14 | -1.08% | -2.80% | -2.40% | -3.47% | 60/80 |
| width-15 | -1.16% | -3.04% | -3.23% | -2.89% | 69/80 |
| width-16 | -1.09% | -2.82% | -2.45% | -2.98% | 66/80 |
| width-17 | -1.13% | -0.97% | -1.56% | +0.10% | 49/80 |
| mixed | -0.86% | +0.64% | +1.00% | +0.52% | 29/80 |
| mixed-all | -0.80% | +1.38% | +2.00% | +1.15% | 32/80 |
| midpoint-far | -0.92% | -4.72% | -5.11% | -4.72% | 53/80 |
| midpoint-near | -48.51% | -39.12% | -37.78% | -40.11% | 80/80 |
| midpoint-grouped | -32.88% | -27.47% | -27.36% | -28.74% | 74/80 |
| midpoint-alternating | -32.80% | -27.26% | -28.19% | -26.90% | 75/80 |
| midpoint-shuffled | -32.67% | -26.62% | -26.16% | -27.32% | 74/80 |

The 10–17 place sweep saved cycles in all eight rows. The one- to
nine-place controls and integers regressed. These shorter decimals
normally take the exact division path. The measurements do not
isolate the cause of that regression.

## Seven readers

Each driver ran in all seven positions with 30 iterations per
position. Entries divide each driver's median cycles by Direct's
median on CPU 12 / CPU 13. Higher values favor Direct. All measured
outputs agreed. In the independent [negative zero probe](POLYGON.md#correctness),
sonic-rs returned positive zero and the other six preserved the sign.

| Input | Index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.80× / 2.88× | 3.47× / 3.44× | 2.18× / 2.21× | 2.29× / 2.26× | 2.28× / 2.37× | 13.16× / 12.98× |
| sonic-canada | 2.59× / 2.64× | 2.37× / 2.47× | 1.90× / 1.94× | 2.12× / 2.16× | 2.05× / 2.10× | 11.98× / 12.08× |
| midpoint-far | 2.41× / 2.54× | 3.21× / 3.15× | 2.69× / 2.72× | 2.56× / 2.67× | 3.28× / 3.34× | 12.00× / 12.21× |
| midpoint-near | 2.53× / 2.47× | 5.99× / 5.83× | 2.27× / 2.06× | 12.46× / 12.45× | 2.60× / 2.62× | 10.29× / 9.93× |
| midpoint-grouped | 2.56× / 2.50× | 4.87× / 4.74× | 2.46× / 2.44× | 8.43× / 8.20× | 3.08× / 2.96× | 10.69× / 10.08× |
| midpoint-alternating | 2.47× / 2.49× | 4.75× / 4.67× | 2.56× / 2.50× | 8.14× / 8.18× | 2.98× / 2.86× | 11.35× / 10.90× |
| midpoint-shuffled | 2.42× / 2.37× | 4.34× / 4.47× | 2.33× / 2.35× | 7.72× / 7.62× | 2.68× / 2.68× | 10.14× / 10.48× |

The largest serde_json ratio was 5.99× on the deliberately difficult
near control. The same comparison on Canada ranged from 2.37× to
3.47×. The sonic-rs ratio above 12× is specific to the near control.
Cycle ratios cannot establish a tenfold throughput advantage.

## Guarded timings

The following throughputs are relative to `905bdb3`. Each cell is
the median of 16 elapsed-time ratios from two seeds, reversing the
starting order for the second run. The candidates ran on different
cores on a shared host. Compare each with its own baseline and treat
small differences cautiously.

| Candidate | Far | Near | Grouped | Alternating | Shuffled | serde-canada | sonic-canada |
|---|---:|---:|---:|---:|---:|---:|---:|
| exactmid | 0.96× | 1.61× | 1.33× | 1.31× | 1.30× | 1.02× | 0.99× |
| inmiddle | 0.99× | 1.68× | 1.35× | 1.37× | 1.38× | 0.93× | 0.98× |
| oddmid | 0.99× | 1.62× | 1.35× | 1.35× | 1.32× | 0.98× | 0.98× |

The selected `halfup` build and the seven-driver rotation exceeded
the 120-second load-guard timeout on the initial elapsed-time runs
and the retries. We kept the 16-busy-CPU limit and report only
hardware counters for those comparisons. The table above is for
earlier builds, including their Canada regressions.

## Reproduce

Use the [peer build prerequisites](PEERS.md#reproduce) and run these
Bash commands at the root of this checkout. The [corpus loader](common.py)
fetches pinned input files as needed. This machine ran Linux on a
shared Ryzen AI MAX+ 395. Builds used Rattle `3237c1496`, O3,
whole-program optimization and normal proof checking. Keep the harness
from this checkout when comparing older executables.

```bash
set -e
mkdir -p build
bench/build-peers.sh
./build.sh build //bench:rason_bench
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers

save_reader() {
  git worktree add --detach "../round-$1" "$2"
  (cd "../round-$1" && ./build.sh build //bench:rason_bench)
  cp "../round-$1/bazel-bin/bench/rason_bench" "build/$1"
}

save_reader shift8 905bdb3
save_reader guard9 2439f18
save_reader exact9 450fd9a
save_reader exactmid 593be49
save_reader inmiddle 8d20fa6
save_reader oddmid 07d01ab
save_reader halfup e3b16dc
cmp build/halfup bazel-bin/bench/rason_bench
```

Choose available logical CPUs on your machine. These examples run
sequentially. The original runs overlapped seeds and several suites.

### Counter runs

```bash
# File prefix, suite, baseline, candidate, pairs, iterations, first CPU, file suffix
compare_readers() {
  for seed in "${seeds[@]}"; do
    cpu=$7
    if [ "$seed" = "${seeds[1]}" ]; then cpu=$((cpu + 1)); fi
    python3 bench/counters.py "--$2" --before "build/$3" --candidate "build/$4" \
      --pairs "$5" --iterations "$6" --cpu "$cpu" --seed "$seed" >"build/$1-$8-$seed.csv"
  done
}
seeds=(42 8259)
for tag in guard9 exact9 exactmid inmiddle oddmid halfup; do
  compare_readers "$tag" tails shift8 "$tag" 6 60 6 tails
  compare_readers "$tag" widths shift8 "$tag" 6 100 8 widths
  compare_readers "$tag" scale shift8 "$tag" 6 60 10 scale
  compare_readers "$tag" midpoints shift8 "$tag" 10 50 18 midpoints
done
compare_readers halfup tails shift8 halfup 20 80 2 repeat
compare_readers halfup midpoints shift8 halfup 20 80 4 repeatmid
seeds=(1337 65537)
compare_readers halfup tails shift8 halfup 20 80 14 confirm
compare_readers halfup midpoints shift8 halfup 20 80 16 confirmmid
# Use the selected Rason executable for both Direct and Index.
cmp build/halfup bazel-bin/bench/rason_bench
for seed in 42 8259; do
  cpu=12
  if [ "$seed" = 8259 ]; then cpu=13; fi
  python3 bench/counters.py --rotate --iterations 30 --cpu "$cpu" --seed "$seed" >"build/halfup-canada-$seed.csv"
  python3 bench/counters.py --rotate --midpoints --iterations 30 --cpu "$cpu" --seed "$seed" >"build/halfup-midpeers-$seed.csv"
done
```

### Elapsed time

```bash
time_reader() {
  local tag=$1 suite=$2 cpu=$3
  for seed in 42 8259; do
    opts=()
    if [ "$seed" = 8259 ]; then opts=(--reverse); cpu=$((cpu+1)); fi
    python3 bench/scans.py "--$suite" --before build/shift8 --candidate "build/$tag" \
      --cpu "$cpu" --seed "$seed" --ms 30 --cycles 4 --max-busy 16 --busy-timeout 120 \
      "${opts[@]}" --out "build/$tag-$suite-$seed.json"
  done
}
time_reader exactmid midpoints 24
time_reader exactmid tails 26
time_reader inmiddle midpoints 24
time_reader inmiddle tails 20
time_reader oddmid midpoints 30
time_reader oddmid tails 28
time_reader halfup midpoints 24
time_reader halfup tails 26
for suite in polygon midpoints; do
  cpu=8
  if [ "$suite" = midpoints ]; then cpu=10; fi
  for seed in 42 8259; do
    opts=()
    if [ "$seed" = 8259 ]; then opts=(--reverse); cpu=$((cpu+1)); fi
    python3 bench/peers.py "--$suite" --cpu "$cpu" --seed "$seed" --ms 40 \
      --cycles 3 --max-busy 16 --busy-timeout 120 "${opts[@]}" \
      --out "build/peers-$suite-$seed.json"
  done
done
```

## Audit the saved results

Check the 60 CSV files (18,638 observations) against the pinned inputs.
The last command shows within-pair cycle changes for one seed. To
combine seeds use the [paired calculation](REDUCTION.md#audit-the-saved-results)
with `repeat` and `confirm` pooled and likewise for `repeatmid` and
`confirmmid`. Each group has 40 pairs in each order.

```bash
set -e
for file in bench/results/{guard9,exact9,exactmid,inmiddle,oddmid,halfup}-*.csv; do
  stem=${file%.csv}
  seed=${stem##*-}
  stem=${stem%-*}
  suite=${stem##*-}
  case "$suite" in
    midpoints) args=(--midpoints --pairs 10) ;;
    repeat|confirm) args=(--tails --pairs 20) ;;
    repeatmid|confirmmid) args=(--midpoints --pairs 20) ;;
    canada) args=(--rotate) ;;
    midpeers) args=(--midpoints --rotate) ;;
    *) args=("--$suite" --pairs 6) ;;
  esac
  python3 bench/counters.py "${args[@]}" --seed "$seed" --audit "$file"
done
for tag in exactmid inmiddle oddmid; do
  for suite in midpoints tails; do
    python3 bench/report.py bench/results/"$tag-$suite"-*.json
  done
done
python3 bench/counters.py --midpoints --pairs 20 --by-order --seed 42 \
  --audit bench/results/halfup-repeatmid-42.csv
```
