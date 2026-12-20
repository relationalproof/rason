# Testing fractional width with one comparison

The direct reader now checks whether the fractional part fits in
1–17 places with one unsigned comparison. On the six-place control,
median paired throughput rose **4%** against the [division reader](DIVISION.md)
and **3%** against the [earlier reader](REDUCTION.md) from before the
midpoint changes. The comparison against the earlier reader used 16
timing pairs and a separate 80 counter pairs. Integer controls still
cost more cycles than that earlier reader.

All results cover a [typed polygon task](POLYGON.md) on a shared
Ryzen AI MAX+ 395. The reader validates JSON and fills a flat vector of
binary64 coordinates. A separate reference checks every output bit
before timing. These numbers do not predict performance on arbitrary
documents, DOM construction or writing.

## Range proof

With a full lookahead the compact path can see a decimal point at
offset `p` after an optional minus and at most three whole digits.
The offset is therefore at most four. Let `h` be the boundary hint.
The fractional digits start at `p + 1`, so the first eligible boundary
is `p + 2` and the last is `p + 18`. The [implementation](../src/number/fixed.rt)
tests `h.wrapping_sub(p + 2) <= 16`. If the hint is too early,
the subtraction wraps to a value at least `2^64 - 6`, outside the
accepted range.

Rattle checks equivalence to both original inequalities for every
machine-sized hint under the point bound. The caller proves that
bound. Tests exercise all offsets 0–4 with hints 0–32 and
`usize::MAX`. Digit validation, the coefficient and the
[single-round division proof](../proofs/Fixed.antt) are unchanged.

## Which change helped

Each row gives median paired throughput relative to `9cacba2`
(`doubles`) from the six-input screen. Each cell combines eight
alternating rounds on each of two CPUs. Larger ratios favor the
candidate. The counter screens separately cover 75 fixtures per seed.

| Candidate | Change | serde-canada | sonic-canada | Fixed | Integer | Exponent | Long |
|---|---|---:|---:|---:|---:|---:|---:|
| windows8 | Exact eight-lane table slices | 0.97× | 1.00× | 0.99× | 0.98× | 0.93× | 0.99× |
| span17 | Exact slices plus one range check | 0.99× | 0.99× | 1.04× | 1.03× | 0.98× | 1.01× |
| range17 | One range check alone | 1.02× | 1.03× | 1.03× | 1.00× | 1.01× | 1.01× |
| reuse17 | Exact slices and reuse the width minus one | 0.94× | 0.92× | 1.04× | 1.01× | 0.99× | 1.00× |

The original executable checked both SIMD slice lengths at runtime.
A proof of the eight-lane bounds allowed an experimental unchecked
load (`31892ab`). Safe slices with explicit endpoints (`64b3a43`)
produced a byte-identical executable. Those changes reduced instructions
but gave inconsistent timing. The two combined variants did well on
fixed decimals and lost ground on Canada. We kept only the range test.
The same benchmark binary was produced before and after adding tests.

## Guarded timings

The screen used seeds 42 and 8259, eight rounds per CPU with a target
of 30 ms. The follow-up used seeds 1337 and 65537, sixteen rounds per
CPU at 45 ms. Both runs reversed the initial order on the second CPU.
Canada inputs stay identical across seeds. Only the generated controls
vary. Pooled medians give one vote to each pair, so the longer follow-up
supplies 32 of 48 pairs. The last column compares directly with
`shift8` (`905bdb3`) in a separate run.

| Input | Screen | Follow-up | Pooled | Wins | vs shift8 | Wins |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 1.02× | 1.05× | 1.04× | 37/48 | 1.05× | 16/16 |
| sonic-canada | 1.03× | 1.03× | 1.03× | 38/48 | 1.05× | 16/16 |
| integer | 1.00× | 1.00× | 1.00× | 20/48 | 0.99× | 6/16 |
| fixed | 1.03× | 1.04× | 1.04× | 46/48 | 1.03× | 16/16 |
| exponent | 1.01× | 1.01× | 1.01× | 31/48 | 1.00× | 9/16 |
| long | 1.01× | 1.01× | 1.01× | 38/48 | 1.03× | 12/16 |

The separate 25-input sweep gave 1.03–1.05× at widths 1–9 and
1.00–1.03× at widths 10–17. Mixed widths measured 1.01× and 1.03×.
The near-midpoint control measured 1.02× with 10/16 wins. A busy
machine can distort these small differences. The follow-up's individual
serde-canada ratios ranged from 0.56× to 1.36×. The guard rejects
samples when more than 16 CPUs are busy on average or the driver gets
less than 75% of the elapsed time on CPU. It cannot remove all noise.

## CPU counters

The baseline check (`recheck`) found 1.57% more cycles on six-place
numbers for `doubles` than for `shift8`, with 9/32 wins and 1.00×
median throughput in the separate timing run. We compared `range17`
directly with both executables. Below are median within-pair changes
over 80 pairs per comparison. Negative values favor the new reader.
Order is balanced, with 40 pairs in each direction. Counter runs did
not use the elapsed-time load guard.

| Input | Instructions vs doubles | Cycles vs doubles | Wins | Instructions vs shift8 | Cycles vs shift8 | Wins |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | -2.40% | -1.86% | 47/80 | -3.35% | -1.64% | 51/80 |
| sonic-canada | -2.42% | +1.82% | 35/80 | -3.54% | -3.92% | 53/80 |
| integer | +0.00% | +1.59% | 24/80 | +0.57% | +3.72% | 30/80 |
| fixed | -2.57% | -2.62% | 55/80 | -4.55% | -1.19% | 47/80 |
| exponent | -0.00% | -2.32% | 56/80 | -0.00% | -0.72% | 43/80 |
| long | -0.00% | -3.14% | 47/80 | -1.22% | -1.73% | 46/80 |

The sonic-canada cycle count increased against `doubles` while
throughput improved. Against `shift8` the integer input lost in both
metrics. The six-place control improved in both, although the cycle
comparison against `shift8` won only 47/80 pairs.

## Seven readers on Canada

These are input MB/s on CPU 8 / CPU 9. Each driver ran three times
in each of seven order positions on each CPU. The second run reversed
the initial order. MB/s uses each driver's median time per document.
See the [tasks and their differences](POLYGON.md#what-each-driver-does).
The separate negative-zero probe gave positive zero for sonic-rs.
All seven drivers agreed on the measured polygons.

| Input | Direct | Index | serde_json | Go | simdjson | sonic-rs | simd-json |
|---|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 2905.6 / 2939.2 | 961.0 / 959.5 | 669.2 / 669.8 | 235.3 / 237.0 | 1757.4 / 1794.8 | 1080.7 / 1101.1 | 1033.9 / 1033.7 |
| sonic-canada | 2459.4 / 2477.9 | 908.1 / 910.1 | 860.9 / 867.3 | 210.4 / 215.1 | 1728.8 / 1756.0 | 1006.5 / 1028.1 | 1000.5 / 999.0 |

Dividing Direct's throughput by each peer's throughput on the same
CPU and file gives 2.86–4.39× against serde_json, 1.41–1.65× against
simdjson, 2.41–2.69× against sonic-rs, 2.46–2.84× against simd-json
and 11.52–12.40× against Go. These results do not support a general
tenfold speedup over serde_json.

## Reproduce

Use the [peer build prerequisites](PEERS.md#reproduce) and a fresh
checkout. We used Rattle `3237c1496`, normal proof checking, O3 and
whole-program optimization. The scripts use Bash and this checkout's
benchmark harness. Change CPU numbers to suit your host. The examples
run sequentially. Some original trials overlapped other suites and
builds on this machine.

```bash
set -e
bench/build-peers.sh
./build.sh build //bench:rason_bench
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers

save_reader() {
  git worktree add --detach "../fraction-$1" "$2"
  (cd "../fraction-$1" && ./build.sh build //bench:rason_bench)
  cp "../fraction-$1/bazel-bin/bench/rason_bench" "build/$1"
}
save_reader shift8 905bdb3
save_reader doubles 9cacba2
save_reader windows8 64b3a43
save_reader span17 304e217
save_reader range17 5dfe151
save_reader reuse17 40dc16e
cmp build/range17 bazel-bin/bench/rason_bench
```

### Timings

```bash
set -e
# Label, baseline, candidate, suite, first CPU, sample ms, cycles, seeds
time_pair() {
  local cpu=$5 opts=() seed
  for seed in "$8" "$9"; do
    python3 bench/scans.py "--$4" --before "build/$2" --candidate "build/$3" \
      --cpu "$cpu" --seed "$seed" --ms "$6" --cycles "$7" --max-busy 16 \
      --busy-timeout 180 "${opts[@]}" --out "build/$1-$4-$seed.json"
    cpu=$((cpu+1))
    opts=(--reverse)
  done
}
time_pair recheck shift8 doubles floats 26 30 4 42 8259
for tag in windows8 span17 range17; do
  time_pair "$tag" doubles "$tag" floats 26 30 4 42 8259
done
time_pair reuse17 doubles reuse17 floats 28 30 4 42 8259
time_pair range17 doubles range17 tails 22 30 4 42 8259
time_pair span17 doubles span17 tails 24 30 4 42 8259
time_pair past17 shift8 range17 floats 30 30 4 42 8259
time_pair fresh17 doubles range17 floats 12 45 8 1337 65537
time_pair range17 doubles range17 midpoints 24 30 4 42 8259
cpu=8
opts=()
for seed in 42 8259; do
  python3 bench/peers.py --polygon --cpu "$cpu" --seed "$seed" --ms 40 \
    --cycles 3 --max-busy 16 --busy-timeout 180 "${opts[@]}" \
    --out "build/range17-polygon-$seed.json"
  cpu=9
  opts=(--reverse)
done
```

### Counters

```bash
set -e
# Label, suite, baseline, candidate, pairs, iterations, first CPU, suffix
compare() {
  local cpu=$7 seed
  for seed in "${seeds[@]}"; do
    python3 bench/counters.py "--$2" --before "build/$3" --candidate "build/$4" \
      --pairs "$5" --iterations "$6" --cpu "$cpu" --seed "$seed" >"build/$1-$8-$seed.csv"
    cpu=$((cpu+1))
  done
}
seeds=(42 8259)
compare recheck floats shift8 doubles 16 80 20 floats
for tag in windows8 span17 range17 reuse17; do
  compare "$tag" tails doubles "$tag" 8 60 6 tails
  compare "$tag" widths doubles "$tag" 8 100 8 widths
  compare "$tag" compact doubles "$tag" 8 100 10 compact
  compare "$tag" midpoints doubles "$tag" 8 60 18 midpoints
done
for tag in span17 range17; do
  seeds=(42 8259)
  compare "$tag" floats doubles "$tag" 20 80 2 repeat
  compare "$tag" floats shift8 "$tag" 20 80 20 previous
  seeds=(1337 65537)
  compare "$tag" floats doubles "$tag" 20 80 14 held
  compare "$tag" floats shift8 "$tag" 20 80 16 prior
done
cpu=12
for seed in 42 8259; do
  python3 bench/counters.py --rotate --iterations 30 --cpu "$cpu" --seed "$seed" \
    >"build/range17-canada-$seed.csv"
  cpu=13
done
```

## Audit the archive

Rebuild and verify inputs, reference outputs and comparison order for
52 counter files (14,020 observations) and check 22 timing reports.
The last commands reproduce the pooled medians and Canada throughput.

```bash
set -e
r=bench/results
for file in "$r"/{recheck-floats,windows8-*,span17-*,range17-*,reuse17-*}-*.csv; do
  stem=${file%.csv}
  seed=${stem##*-}
  stem=${stem%-*}
  suite=${stem##*-}
  case "$suite" in
    floats) args=(--floats --pairs 16) ;;
    repeat|previous|held|prior) args=(--floats --pairs 20) ;;
    canada) args=(--rotate) ;;
    *) args=("--$suite" --pairs 8) ;;
  esac
  python3 bench/counters.py "${args[@]}" --seed "$seed" --audit "$file"
done
for tag in recheck windows8 span17 range17 reuse17 past17 fresh17; do
  python3 bench/report.py "$r/$tag"-floats-*.json
done
for tag in span17 range17; do
  python3 bench/report.py "$r/$tag"-tails-*.json
  for first in repeat previous; do
    second=held
    if [ "$first" = previous ]; then second=prior; fi
    python3 bench/counters.py --floats --pairs 20 \
      --pool 42 "$r/$tag-$first-42.csv" --pool 8259 "$r/$tag-$first-8259.csv" \
      --pool 1337 "$r/$tag-$second-1337.csv" --pool 65537 "$r/$tag-$second-65537.csv"
  done
done
python3 bench/report.py "$r"/range17-midpoints-*.json
python3 bench/report.py "$r"/{range17,fresh17}-floats-*.json
python3 bench/report.py --throughput "$r"/range17-polygon-*.json
```
