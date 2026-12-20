# Reading two-element arrays in the polygon benchmark

Reading a complete `[f64; 2]` for each position increased median paired
throughput **8% on each Canada file** against the [previous reader](RANGE.md).
The long-decimal control lost 1%. Both Canada files encode the same
geometry. These results apply to typed extraction of a known schema.

## What changed

The [ring visitor](src/polygon.rt) previously sent every number to
a vector and compared the length before and after a position. Now it
reads a [pair](../API.md#read-and-write-a-pair) and then pushes both
coordinates. This removes the inner loop. Each child still has to
complete its own decode. The two scalar conversions run in source order
and use the existing decimal code and its proofs. The pair implementation
has regression tests but no new proof of end-to-end correctness.

The first version cost **26% more instructions** on serde-canada.
Changing the copy operation or inlining only the numeric reader left
an expensive call per position. Inlining through the ring visitor and
the generic `Input::read` wrapper let the normal public API match the
instruction count of calling `Decode::decode` directly.

Here are median paired changes in user-mode instructions and cycles
against `range17` on serde-canada. Each exploratory comparison used
20 pairs across seeds 42 and 8259. CPU load varied during this search.
The two earliest guarded timing attempts timed out under load and
contribute no elapsed-time samples.

| Build | Revision | Experiment | Instructions | Cycles |
|---|---|---|---:|---:|
| unroll2 | 32d5b7d | Read two values, extend the vector | +26.02% | +17.79% |
| inline2 | 51b080b | Consume whitespace once and inline f64 decoding | +25.30% | +16.69% |
| copies2 | 36d7fe5 | Copy both elements together | +25.06% | +18.78% |
| push2 | 19a379c | Two explicit pushes | +26.53% | +19.49% |
| fused2 | aa2a419 | Inline pair and scalar decoding | +25.06% | +16.57% |
| direct2 | 54201b0 | Inline ring visitor and call Decode directly | −5.41% | −13.54% |
| loop2 | 070814e | Share one child read in a loop | +0.74% | +15.34% |
| read2 | 5bf9f20 | Inline the public read wrapper | −5.41% | −7.94% |

## Confirming the change

The first two timing runs contributed eight pairs each, the two fresh
seeds another 16 each. The table pools individual same-round throughput
ratios. Separate counter runs used 20 pairs per seed with alternating
order. They ran without the elapsed-time load guard.

| Input | Median throughput ratio | Faster | Instructions | Cycles | Fewer cycles |
|---|---:|---:|---:|---:|---:|
| serde-canada | 1.08× | 42/48 | −5.41% | −6.50% | 60/80 |
| sonic-canada | 1.08× | 43/48 | −5.40% | −6.16% | 58/80 |
| integer | 1.07× | 41/48 | −5.94% | −7.24% | 70/80 |
| six fractional digits | 1.05× | 42/48 | −5.30% | −5.40% | 61/80 |
| exponent | 1.01× | 27/48 | −0.34% | −1.14% | 46/80 |
| long | 0.99× | 12/48 | −1.53% | +1.05% | 31/80 |

Individual serde-canada ratios ranged from 0.81× to 1.96× on the shared
host. The four run medians were 1.08×, 1.08×, 1.07× and 1.10×.
The [width sweep](WIDTHS.md) included a larger gain on shuffled
16- and 17-place fractions (1.21×, 15/16). The mixed and mixed-all
controls reached 1.12× and 1.09× respectively, each winning 16/16.

To isolate the application change, `control2` (205ca73) builds the old
visitor against the new library. It tied the original build at 1.00×
on each Canada input and six-place fractions. Against that control
the new visitor (`matched2`) reached 1.08×, 1.07× and 1.07× respectively,
winning 16/16 on each input. The long control reached 1.01× in this
comparison. Upgrading the library alone gave no measurable Canada gain.

## Seven readers on the same documents

Each iteration extracts 111,126 binary64 values into a flat vector from
the full input. See [driver details](POLYGON.md#what-each-driver-does)
for allocation, copying and validation differences. Rason now uses the
pair reader described above. Each driver ran three times in every order
position on each file and CPU. Columns give decimal input MB/s using
median time per document for [CPU 8](results/read2-polygon-42.json)
and [CPU 9](results/read2-polygon-8259.json), respectively.

| Input | Direct | Index | serde_json | Go | simdjson | sonic-rs | simd-json |
|---|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 3169.0 / 3216.4 | 969.4 / 973.4 | 689.6 / 696.7 | 236.7 / 239.5 | 1606.7 / 1619.9 | 1109.7 / 1114.1 | 1049.0 / 1055.2 |
| sonic-canada | 2681.4 / 2732.2 | 905.1 / 908.7 | 889.7 / 892.7 | 216.0 / 216.8 | 1507.0 / 1506.0 | 1012.7 / 1022.5 | 986.7 / 998.3 |

Same-file, same-CPU throughput ratios were 3.01–4.62× against serde_json,
1.78–1.99× against simdjson, 2.65–2.89× against sonic-rs, 2.72–3.05×
against simd-json and 12.41–13.43× against Go. The tenfold target against
serde_json remains open. All seven readers agreed on these inputs and
20 generated polygons. The separate negative-zero probe returned positive
zero for sonic-rs.

## Reproduce

Use a fresh checkout at this report's revision and the [peer build
prerequisites](PEERS.md#reproduce). The shared host used a Ryzen AI MAX+
395 and Rattle `3237c1496` with proof checking, O3 and whole-program
optimization. The final benchmark at be75042 matched the read2 binary
byte for byte. Adjust CPU IDs for your system. These Bash examples run
sequentially. Some original trials overlapped other suites and builds.

```bash
set -e
bench/build-peers.sh
./build.sh build //bench:rason_bench
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers

save_reader() {
  git worktree add --detach "../pair-$1" "$2"
  (cd "../pair-$1" && ./build.sh build //bench:rason_bench)
  cp "../pair-$1/bazel-bin/bench/rason_bench" "build/$1"
}
save_reader range17 6859b7e
save_reader control2 205ca73
save_reader unroll2 32d5b7d
save_reader inline2 51b080b
save_reader copies2 36d7fe5
save_reader push2 19a379c
save_reader fused2 aa2a419
save_reader direct2 54201b0
save_reader loop2 070814e
save_reader read2 5bf9f20
cmp build/read2 bazel-bin/bench/rason_bench
```

### Elapsed time

The [guard](load_guard.py) retries samples above 16 busy CPUs or below
75% child CPU share, with a timeout of 180 seconds. Each timing cycle
rotates all readers through all order positions.

```bash
set -e
guard=(--max-busy 16 --busy-timeout 180)
time_readers() {
  local label=$1 suite=$2 before=$3 candidate=$4 cpu=$5 ms=$6 cycles=$7
  shift 7
  local opts=() seed
  for seed in "$@"; do
    python3 bench/scans.py "--$suite" --before "build/$before" --candidate "build/$candidate" \
      --cpu "$cpu" --seed "$seed" --ms "$ms" --cycles "$cycles" "${guard[@]}" "${opts[@]}" \
      --out "build/$label-$suite-$seed.json"
    opts=(--reverse)
    cpu=$((cpu+1))
  done
}
for tag in direct2 read2; do
  time_readers "$tag" floats range17 "$tag" 22 30 4 42 8259
  time_readers "$tag" widths range17 "$tag" 20 30 4 42 8259
  time_readers "$tag" tails range17 "$tag" 24 30 4 42 8259
  time_readers "$tag" midpoints range17 "$tag" 26 30 4 42 8259
done
time_readers fused2 floats range17 fused2 28 30 4 42 8259
time_readers control2 floats range17 control2 28 30 4 42 8259
time_readers matched2 floats control2 read2 30 30 4 42 8259
time_readers repeat2 floats range17 direct2 12 45 8 1337 65537
time_readers held2 floats range17 read2 12 45 8 1337 65537
cpu=8
opts=()
for seed in 42 8259; do
  python3 bench/peers.py --polygon --cpu "$cpu" --seed "$seed" --ms 40 --cycles 3 \
    "${guard[@]}" "${opts[@]}" --out "build/read2-polygon-$seed.json"
  cpu=9
  opts=(--reverse)
done
```

### Hardware counters

```bash
set -e
count_readers() {
  local tag=$1 suite=$2 label=$3 cpu=$4 pairs=$5 iterations=$6 seed
  shift 6
  for seed in "$@"; do
    python3 bench/counters.py "--$suite" --before build/range17 --candidate "build/$tag" \
      --cpu "$cpu" --seed "$seed" --pairs "$pairs" --iterations "$iterations" \
      >"build/$tag-$label-$seed.csv"
    cpu=$((cpu+1))
  done
}
for tag in unroll2 inline2 copies2 push2 fused2 direct2 loop2 read2; do
  case "$tag" in
    unroll2|inline2|copies2|push2) cpu=6 ;;
    *) cpu=14 ;;
  esac
  count_readers "$tag" floats floats "$cpu" 10 80 42 8259
  count_readers "$tag" widths widths "$((cpu+2))" 8 80 42 8259
  count_readers "$tag" midpoints midpoints "$((cpu+4))" 8 60 42 8259
done
count_readers read2 floats repeat 2 20 80 42 8259
count_readers read2 floats held 14 20 80 1337 65537
cpu=12
for seed in 42 8259; do
  python3 bench/counters.py --rotate --iterations 30 --cpu "$cpu" --seed "$seed" \
    >"build/read2-canada-$seed.csv"
  cpu=13
done
```

## Audit the archive

Check 54 CSV files with 9,732 counter observations and summarize 28
timing reports. Change `r` to `build` to check a local rerun.

```bash
set -e
r=bench/results
for file in "$r"/{unroll2,inline2,copies2,push2,fused2,direct2,loop2,read2}-*.csv; do
  stem=${file%.csv}
  seed=${stem##*-}
  stem=${stem%-*}
  suite=${stem##*-}
  case "$suite" in
    floats) args=(--floats --pairs 10) ;;
    repeat|held) args=(--floats --pairs 20) ;;
    canada) args=(--rotate) ;;
    *) args=("--$suite" --pairs 8) ;;
  esac
  python3 bench/counters.py "${args[@]}" --seed "$seed" --audit "$file"
done
for tag in fused2 direct2 read2 control2 matched2 repeat2 held2; do
  python3 bench/report.py "$r/$tag"-floats-*.json
done
for tag in direct2 read2; do
  for suite in tails midpoints widths; do
    python3 bench/report.py "$r/$tag-$suite"-*.json
  done
done
python3 bench/counters.py --floats --pairs 20 \
  --pool 42 "$r/read2-repeat-42.csv" --pool 8259 "$r/read2-repeat-8259.csv" \
  --pool 1337 "$r/read2-held-1337.csv" --pool 65537 "$r/read2-held-65537.csv"
python3 bench/report.py "$r"/{read2,held2}-floats-*.json
python3 bench/report.py --throughput "$r"/read2-polygon-*.json
```
