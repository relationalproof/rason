# Exact division for short JSON decimals

The [midpoint optimization](MIDPOINTS.md) increased CPU cycles by
4.48% on the six-place polygon. We reproduced that cost and tried
six variants of the [direct typed reader](../src/number/fixed.rt).
Storing exact binary64 divisors saved **1.53% of instructions** on
that input. The cycle change was smaller at −0.79%. We kept
the original early zero check after seeing a disagreement between
cycle counts and [elapsed time](#elapsed-time) on the version that
deferred it. The evidence here concerns typed polygon decoding on
one shared host.

## What changed

Each table row now stores an exact binary64 power of ten. The hot
path can divide by a loaded operand without converting an integer
divisor. For one through eight fractional places the numerator may
be at most `2^53`. At nine places it must be below `10^15`. The
[AnTT proof](../proofs/Fixed.antt) checks the representation of each
entry, uses exact conversion of the numerator and cancels binary
scale factors. The division returns exactly one binary64 rounding of
the rational magnitude, including zero. The sign is applied later.
The proof is local to this operation. The reciprocal and fallback
readers have [separate checks](../CONFORMANCE.md).

The shipped reader handles zero with integers before looking up the
divisor. The tests cover both signs with 0–62 places across lookahead
boundaries, all table entries and the first unsupported reciprocal
scale. The final digit also gets a stronger precondition. The short
SIMD prefix fits by construction, leaving only the 17-place caller
with a runtime prefix bound to check.

## Candidate selection

The first check (`prior`) compared the midpoint reader (`halfup`)
against its predecessor (`shift8`). Six-place decimals cost 4.19%
more cycles and lost 20/20 pairs. For the screens below we used
`halfup` as the baseline, two seeds and six alternating pairs per
seed on each of the tails, compact and width suites. The midpoint
suite used ten pairs per seed. Percentages in this table are rounded
changes in median instruction counts for the six-place polygon.

| Candidate | Change | Instructions |
|---|---|---:|
| headroom | Give the last digit a proven prefix bound | 0.0% |
| doubles | Also store binary64 divisors | −1.5% |
| latezero | Also defer the zero check | −3.6% |
| joinlast | Combine the last digit and SIMD validation after latezero | −0.5% |
| scalefirst | Check scale before integer dispatch after latezero | −3.6% |
| onetest | Test places 1–9 together before integer dispatch | −4.1% |

The last two variants each lost 11/12 cycle pairs on serde-canada.
We extended the counter comparison for both `latezero` and
`doubles`. Adding the rounding proof and tests left both benchmark
executables byte-identical to the screened candidates.

## Paired counters

For each observation divide new by old and subtract one. The table
pools 80 pairs per input across seeds 42, 8259, 1337 and 65537 on
four logical CPUs. The order columns split cycle changes by which
reader ran first. Negative values favor the candidate. All changes
are medians. Wins count pairs with strictly fewer cycles.

### Shipped reader with early zero check

| Input | Instructions | Cycles | Old first | New first | Wins |
|---|---:|---:|---:|---:|---:|
| serde-canada | -0.03% | -2.71% | -2.94% | -2.61% | 56/80 |
| sonic-canada | -0.15% | -1.05% | -1.30% | -0.06% | 46/80 |
| integer | +0.00% | -2.83% | -2.83% | -3.56% | 54/80 |
| fixed | -1.53% | -0.79% | -1.96% | -0.25% | 47/80 |
| exponent | +0.00% | +1.55% | +1.44% | +2.08% | 29/80 |
| long | -0.00% | -1.03% | -1.00% | -1.53% | 49/80 |
| width-1 | -1.96% | -2.64% | -2.81% | -2.37% | 62/80 |
| width-2 | -1.53% | -1.58% | -1.97% | -1.46% | 53/80 |
| width-3 | -1.53% | -1.72% | -1.54% | -2.25% | 55/80 |
| width-4 | -1.53% | -1.79% | -1.43% | -1.85% | 60/80 |
| width-5 | -1.53% | -1.48% | -1.80% | -0.57% | 44/80 |
| width-6 | -1.53% | -1.39% | -1.82% | -1.18% | 54/80 |
| width-7 | -1.53% | -0.89% | -0.14% | -1.53% | 49/80 |
| width-8 | -1.53% | -2.24% | -2.87% | -1.02% | 60/80 |
| width-9 | -1.53% | -1.60% | -1.83% | -1.29% | 56/80 |
| width-10 | -0.00% | -0.87% | -1.09% | -0.68% | 46/80 |
| width-11 | +0.00% | -0.08% | -0.04% | -1.29% | 42/80 |
| width-12 | -0.00% | -0.04% | +0.45% | -1.19% | 40/80 |
| width-13 | +0.00% | -1.28% | -0.90% | -1.55% | 47/80 |
| width-14 | -0.00% | +0.05% | +1.02% | -0.31% | 39/80 |
| width-15 | -0.00% | -1.05% | -1.00% | -1.28% | 50/80 |
| width-16 | +0.00% | -0.40% | -0.59% | -0.11% | 45/80 |
| width-17 | -0.00% | -1.47% | -0.78% | -1.87% | 56/80 |
| mixed | -0.62% | -2.55% | -2.35% | -2.56% | 56/80 |
| mixed-all | -0.79% | -2.82% | -3.08% | -2.38% | 63/80 |
| midpoint-far | +0.00% | -1.49% | -2.33% | -1.20% | 44/80 |
| midpoint-near | +0.00% | -0.33% | -0.08% | -0.54% | 45/80 |
| midpoint-grouped | +0.00% | -1.31% | -0.88% | -1.48% | 49/80 |
| midpoint-alternating | +0.00% | -0.12% | +0.77% | -0.94% | 42/80 |
| midpoint-shuffled | +0.00% | -1.49% | -2.25% | +0.07% | 46/80 |

Six-place decimals used 1.53% fewer instructions. The cycle change
was small at −0.79% with 47/80 wins. The two mixed controls saved
2.55% and 2.82% of cycles. Exponents cost 1.55% more. Changes this
small on a busy host need independent confirmation.

Against the earlier `shift8` executable, the `doubles-previous` runs
used 4.27% and 4.20% fewer cycles on the two Canada inputs, but the
six-place control still used 2.99% more cycles with 15/40 wins. The
original regression remains open.

### Experimental reader with deferred zero check

| Input | Instructions | Cycles | Old first | New first | Wins |
|---|---:|---:|---:|---:|---:|
| serde-canada | +0.40% | -0.94% | -0.85% | -0.94% | 54/80 |
| sonic-canada | +0.07% | -1.34% | -1.35% | -1.32% | 58/80 |
| integer | +1.13% | -3.53% | -3.68% | -3.45% | 75/80 |
| fixed | -3.57% | -4.50% | -4.52% | -4.50% | 74/80 |
| exponent | +0.52% | +1.10% | +1.13% | +1.10% | 22/80 |
| long | +0.51% | +0.57% | +0.43% | +0.57% | 36/80 |
| width-1 | -3.92% | -7.71% | -7.39% | -7.81% | 77/80 |
| width-2 | -3.57% | -5.75% | -5.63% | -5.88% | 73/80 |
| width-3 | -3.57% | -5.37% | -5.24% | -5.39% | 71/80 |
| width-4 | -3.57% | -5.96% | -7.47% | -5.03% | 73/80 |
| width-5 | -3.57% | -5.29% | -5.71% | -4.60% | 72/80 |
| width-6 | -3.57% | -5.52% | -5.59% | -5.36% | 72/80 |
| width-7 | -3.57% | -5.11% | -5.09% | -5.32% | 69/80 |
| width-8 | -3.57% | -4.93% | -5.46% | -4.51% | 70/80 |
| width-9 | -3.57% | -4.32% | -4.09% | -4.66% | 68/80 |
| width-10 | +0.48% | +1.12% | +1.14% | +0.35% | 34/80 |
| width-11 | +0.48% | +0.21% | -1.04% | +1.06% | 37/80 |
| width-12 | +0.48% | +0.10% | +0.16% | -0.25% | 39/80 |
| width-13 | +0.48% | +1.07% | +1.34% | +0.58% | 31/80 |
| width-14 | +0.48% | +1.42% | +2.07% | +1.07% | 30/80 |
| width-15 | +0.48% | -0.18% | -0.20% | +0.53% | 41/80 |
| width-16 | +0.48% | +1.23% | +1.17% | +1.69% | 29/80 |
| width-17 | +0.46% | -2.01% | -1.15% | -2.35% | 55/80 |
| mixed | -1.17% | -4.21% | -4.14% | -4.50% | 64/80 |
| mixed-all | -1.58% | -6.29% | -6.11% | -6.62% | 65/80 |
| midpoint-far | +0.47% | -2.27% | -2.27% | -2.26% | 47/80 |
| midpoint-near | +0.44% | -2.40% | -2.67% | -2.00% | 61/80 |
| midpoint-grouped | +0.45% | -1.33% | -1.52% | -0.53% | 50/80 |
| midpoint-alternating | +0.45% | -1.78% | -1.88% | -1.57% | 54/80 |
| midpoint-shuffled | +0.45% | -2.52% | -2.79% | -2.37% | 63/80 |

With the deferred check, the improvement was consistent at widths 1–9. Exponents and several
longer widths cost more cycles. In the separate 40-pair
[trailing-zero controls](WIDTHS.md), shuffling one- and two-place
spellings saved 16.44% of cycles, compared with 6.30% when grouped
and 5.80% when alternating. This result depends on input order.

The `latezero-previous` runs compared this experiment directly to `shift8` in
40 pairs. The six-place control won 26/40 pairs. Canada cycle changes
were −3.99% and −4.21%, while integer and long controls cost 0.98%
and 1.14% more. The two comparisons use different samples, so the
changes need to be measured separately.

## Seven readers

Each engine ran in each of seven positions with 30 iterations per
position. Entries divide the engine's median user cycles by Rason
Direct's median on CPUs 12 / 13. The [polygon task](POLYGON.md)
requires a typed coordinate result. All measured outputs agreed bit
for bit. The separate negative zero probe returned positive zero
for sonic-rs. The other six preserved the sign.

### Canada with the shipped reader

| Input | Index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.86× / 2.71× | 3.70× / 3.48× | 2.33× / 2.19× | 2.48× / 2.29× | 2.46× / 2.30× | 13.34× / 12.76× |
| sonic-canada | 2.44× / 2.58× | 2.50× / 2.53× | 1.95× / 2.04× | 2.20× / 2.26× | 2.19× / 2.22× | 12.19× / 12.71× |

The serde_json ratios span 2.50× to 3.70× across the two inputs and
two CPUs. These are ratios of cycle counts for the same typed task.

### Canada with the deferred zero check

| Input | Index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.50× / 2.64× | 3.74× / 3.38× | 1.90× / 1.77× | 2.52× / 1.90× | 2.43× / 2.37× | 11.18× / 10.40× |
| sonic-canada | 2.61× / 2.13× | 1.96× / 1.88× | 1.81× / 1.86× | 2.12× / 2.14× | 2.03× / 1.72× | 9.27× / 11.41× |

This experimental archive also covers 24 generated compact controls. The Canada
ratios for serde_json range from 1.88× to 3.74×. This comparison
does not establish a tenfold throughput gain or a general advantage
on arbitrary JSON documents.

## Elapsed time

The only complete guarded timing suite for the deferred check was
`midpoints`. Median paired throughput relative to `halfup` was 0.95×
for far, 0.97× for near, grouped and alternating, and 1.00× for
shuffled. Each result pools 16 pairs across CPUs 24 and 25. The near
case won only 2/16 pairs despite the lower cycle count.

The tails, floats and peer suites could not finish within the load
and time limits. Partial runs on serde-canada repeatedly indicated
lower throughput for `latezero`
on CPUs 20, 21, 26 and 27. We treated this as a reason for caution and
excluded incomplete runs from the archived ratios. No throughput gain
is established for the shipped reader. Rerun on an idle machine before
drawing any conclusions about elapsed time.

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
  git worktree add --detach "../division-$1" "$2"
  (cd "../division-$1" && ./build.sh build //bench:rason_bench)
  cp "../division-$1/bazel-bin/bench/rason_bench" "build/$1"
}

save_reader shift8 905bdb3
save_reader halfup 5b32367
save_reader headroom 8fb4784
save_reader doubles 0cbb953
save_reader latezero a0b81cc
save_reader joinlast 901ffaf
save_reader scalefirst 282b007
save_reader onetest 5b37f8f
cmp build/doubles bazel-bin/bench/rason_bench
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
compare_readers prior tails shift8 halfup 10 80 20 tails
compare_readers prior compact shift8 halfup 10 100 22 compact
for tag in headroom doubles latezero joinlast scalefirst onetest; do
  compare_readers "$tag" tails halfup "$tag" 6 60 6 tails
  compare_readers "$tag" widths halfup "$tag" 6 100 8 widths
  compare_readers "$tag" compact halfup "$tag" 6 100 10 compact
  compare_readers "$tag" midpoints halfup "$tag" 10 50 18 midpoints
done
compare_readers doubles tails shift8 doubles 20 80 20 previous
compare_readers latezero tails shift8 latezero 20 80 20 previous
compare_readers latezero compact halfup latezero 20 100 22 sweep
compare_readers latezero widths halfup latezero 20 100 28 distribution
compare_readers doubles tails halfup doubles 20 80 2 repeat
compare_readers latezero tails halfup latezero 20 80 2 repeat
compare_readers doubles midpoints halfup doubles 20 80 4 repeatmid
compare_readers latezero midpoints halfup latezero 20 80 4 repeatmid
seeds=(1337 65537)
compare_readers doubles tails halfup doubles 20 80 14 confirm
compare_readers latezero tails halfup latezero 20 80 14 confirm
compare_readers doubles midpoints halfup doubles 20 80 16 confirmmid
compare_readers latezero midpoints halfup latezero 20 80 16 confirmmid
# Use the selected Rason executable for both Direct and Index.
cmp build/doubles bazel-bin/bench/rason_bench
# Share identical peer binaries between the two Rason checkouts.
mkdir -p ../division-latezero/build
for peer in peers simdjson-bench go-bench; do
  ln -s "$PWD/build/$peer" "../division-latezero/build/$peer"
done
for seed in 42 8259; do
  cpu=12
  if [ "$seed" = 8259 ]; then cpu=13; fi
  python3 bench/counters.py --rotate --iterations 30 --cpu "$cpu" --seed "$seed" >"build/doubles-canada-$seed.csv"
  (cd ../division-latezero && python3 bench/counters.py --rotate --iterations 30 --cpu "$cpu" --seed "$seed") >"build/latezero-canada-$seed.csv"
  (cd ../division-latezero && python3 bench/counters.py --rotate --compact --iterations 30 --cpu "$cpu" --seed "$seed") >"build/latezero-compactpeers-$seed.csv"
done
```

### Timing commands

```bash
time_reader() {
  local tag=$1 suite=$2 cpu=$3 label=${4:-$1}
  for seed in 42 8259; do
    opts=()
    if [ "$seed" = 8259 ]; then opts=(--reverse); cpu=$((cpu+1)); fi
    python3 bench/scans.py "--$suite" --before build/halfup --candidate "build/$tag" \
      --cpu "$cpu" --seed "$seed" --ms 30 --cycles 4 --max-busy 16 --busy-timeout 180 \
      "${opts[@]}" --out "build/$label-$suite-$seed.json"
  done
}
time_reader latezero midpoints 24
time_reader latezero floats 26
time_reader latezero floats 20 second
time_reader doubles floats 14
```

## Audit the saved results

The archive contains 82 CSV files with 33,184 observations. Rebuild
the fixtures, verify reference output hashes, check the binary hashes
within each run and validate the order of every comparison.

```bash
set -e
results=bench/results
for file in "$results"/{prior,headroom,doubles,latezero,joinlast,scalefirst,onetest}-*.csv; do
  stem=${file%.csv}
  seed=${stem##*-}
  stem=${stem%-*}
  suite=${stem##*-}
  case "${stem##*/}" in
    prior-*) args=("--$suite" --pairs 10) ;;
    *-midpoints) args=(--midpoints --pairs 10) ;;
    *-repeat|*-confirm|*-previous) args=(--tails --pairs 20) ;;
    *-repeatmid|*-confirmmid) args=(--midpoints --pairs 20) ;;
    *-sweep) args=(--compact --pairs 20) ;;
    *-distribution) args=(--widths --pairs 20) ;;
    *-canada) args=(--rotate) ;;
    *-compactpeers) args=(--compact --rotate) ;;
    *) args=("--$suite" --pairs 6) ;;
  esac
  python3 bench/counters.py "${args[@]}" --seed "$seed" --audit "$file"
done
python3 bench/report.py "$results"/latezero-midpoints-*.json
```

Use `--pool SEED CSV` once per archive in a comparison. Each archive
must pass the same checks as `--audit`. The tool rejects duplicate seeds
and differences in binaries, iterations or fixture names. The CPU can
vary. Every run starts in the same order and contains an even number
of pairs, so both orders retain equal weight.

```bash
set -e
pool() {
  local base="bench/results/$1"
  local sources=(--pool 42 "$base-42.csv" --pool 8259 "$base-8259.csv")
  if [ -n "${4:-}" ]; then
    sources+=(--pool 1337 "bench/results/$4-1337.csv" --pool 65537 "bench/results/$4-65537.csv")
  fi
  python3 bench/counters.py "--$2" --pairs "$3" "${sources[@]}"
}
pool prior-tails tails 10
pool doubles-repeat tails 20 doubles-confirm
pool latezero-repeat tails 20 latezero-confirm
pool doubles-repeatmid midpoints 20 doubles-confirmmid
pool latezero-repeatmid midpoints 20 latezero-confirmmid
pool doubles-previous tails 20
pool latezero-previous tails 20
pool latezero-sweep compact 20
pool latezero-distribution widths 20
```
