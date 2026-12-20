# One validation mask for two decimal groups

On the [typed polygon benchmark](POLYGON.md), a single SIMD digit check
increased median throughput **1.02% on serde-canada and 1.08% on
sonic-canada** against the [joint lookahead reader](DUAL.md) at
`d5245b6`. Integer and long decimal controls lost about 1%. These two
Canada files are spellings of the same geometry. The numbers cover
validated extraction of a flat binary64 vector, with every output bit
checked against a reference. DOM parsing and writing are outside this test.

## What shipped

The [compact reader](../src/number/fixed.rt) retains two independent
eight-byte weighted sums. For 10 through 16 fractional digits, or the
first 16 of 17, the caller already guarantees 16 readable bytes. In one
16-byte vector, subtract ASCII zero with wrapping arithmetic. A result
above nine marks an invalid lane. Counting low zero bits in the mask
checks the entire requested prefix with one comparison. A zero mask
gives 64, which accepts every supported width. Lookahead after the
fraction may contain arbitrary bytes.

The [AnTT proof](../proofs/Tail.antt) maps each bit back to the
corresponding input byte. The trailing-zero contract establishes that
every active bit is clear. Completeness of each group then supplies both
validation premises for the existing coefficient and parser-state proof.
The two group masks are used only by the proof in this caller.

Native tests enumerate all 65,536 patterns of invalid bytes at seven
widths, checking acceptance against a scalar scan and the value, scale
and cursor on success. Separate tests vary each byte through all 256
values. The stress suite also compares 86,016 width-suite components per
seed across all seven readers and the timing reference.

## Confirmation against the previous reader

The selected binary (`check16`, `fb39e45`) was byte-identical after the
proof comments and import cleanup at `2177527`. Timing uses medians of
within-pair ratios, with positive changes indicating higher throughput.
The first two seeds contributed 16 pairs. Two more contributed 32.
Counter changes are medians from a **separate** set of 48 pairs, with
negative changes indicating less work.

| Input | Throughput | Faster | Faster on extra seeds | Instructions | User cycles |
|---|---:|---:|---:|---:|---:|
| serde-canada | +1.02% | 42/48 | 27/32 | −4.70% | −2.37% |
| sonic-canada | +1.08% | 35/48 | 22/32 | −4.42% | −2.48% |
| integer | −0.78% | 8/48 | 7/32 | +0.35% | +1.87% |
| six fractional places | −0.28% | 20/48 | 14/32 | −0.94% | +0.61% |
| exponent | −0.45% | 15/48 | 14/32 | 0.00% | −0.15% |
| long | −0.98% | 5/48 | 5/32 | 0.00% | +1.31% |

This is a small workload-specific gain on a shared Ryzen AI MAX+ 395.
Individual Canada timing ratios ranged from 0.95× to 1.40× and 0.63× to
1.08× respectively. The load guard allows up to 16 busy CPUs and requires
75% child CPU share. It cannot eliminate contention. Some measurements
overlapped other suites or builds. CPU counters ran without a load guard.

## How the candidates compared

Each cell lists serde-canada then sonic-canada. The screen used 12
counter pairs per input. The timing column uses 16 separate pairs where
measured. Every candidate also ran the [21 width cases](WIDTHS.md).

| Archive prefix | Revision | Change | Instructions | Cycles | Throughput |
|---|---|---|---:|---:|---:|
| pack16 | a4157d8 | Packed multiplication for long fractions | −9.63 / −8.86% | +5.91 / +0.76% | −7.95 / −6.45% |
| packall | 9fdbf2c | Same for all compact widths | −5.35 / −5.51% | +3.38 / +3.60% | — |
| packorder | 053747e | Precomputed alignment shuffle | −4.79 / −4.95% | +5.47 / +1.89% | — |
| fuse16 | ab5233e | Share the 16- and 17-place prefix | +1.89 / +1.62% | +2.91 / +1.22% | −1.21 / −0.85% |
| split16 | b8f71f2 | Scale the whole part independently | −0.27 / −0.20% | −0.06 / −0.72% | +0.41 / −1.33% |
| join16 | fdf3483 | Independent scale and first-set lookup | −3.02 / −2.74% | −4.84 / −0.23% | +1.38 / +0.77% |
| count16 | 18a10a5 | Independent scale and low zero count | −4.12 / −3.75% | +0.20 / −0.15% | +0.08 / +0.01% |
| check16 | fb39e45 | Original scale and low zero count | −4.70 / −4.42% | −1.12 / −0.96% | +1.01 / +1.08% |
| first16 | ed774c9 | Original scale and first-set lookup | −3.57 / −3.24% | −1.78 / −1.43% | +1.73 / +1.49% |
| bias16 | e6c0faf | Signed bias and low zero count | −4.70 / −4.42% | −1.16 / −1.24% | +1.13 / +0.80% |
| lead16 | 3ac1d04 | Signed bias and first-set lookup | −3.57 / −3.24% | −0.16 / −2.41% | +1.77 / +1.57% |

The [packed experiment](https://github.com/relationalproof/rason/blob/a4157d89270361b6a1d73567809ae3f68296dcaf/src/number/packed.rt) right-aligned
digits, multiplied adjacent lanes by 2,561 and then 6,553,601, and
extracted the high halves of truncated products. This creates a chain
of dependent operations. It cut instruction count most but lost all
16 timing pairs on each Canada file.

The first-set lookup in `first16` improved shuffled 16/17-place
throughput by 27% and lost 11% on shuffled 1/2-place input. All 16
pairs in each case agreed on direction. The latter input never uses
the new group check. Code layout and branch prediction can affect
other paths, so these changes cannot be assigned to the mask alone.
`lead16` also raised cycles on shuffled 1/2-place input by 13.35%.
`bias16` lost 16.80% throughput on long decimals. We selected
`check16` for the smaller regressions across these controls.

## Seven readers on the same bytes

Each run rotated all seven paths three times, giving 21 measurements per
reader per document. Values are decimal input MB/s from median time per
document. The second run reversed the starting order. See the
[task definition and allocation rules](POLYGON.md) and
[upstream fixtures](PEERS.md). All timed results matched bit for bit.
A separate negative-zero probe returned positive zero with sonic-rs.

| Input | CPU | Rason Direct | Rason Index | serde_json | Go | simdjson | sonic-rs | simd-json |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 8 | 3235.5 | 977.4 | 700.5 | 239.8 | 1818.5 | 1119.9 | 1060.8 |
| serde-canada | 9 | 3243.0 | 974.9 | 703.9 | 241.0 | 1821.0 | 1122.1 | 1056.1 |
| sonic-canada | 8 | 2830.0 | 937.8 | 922.2 | 230.5 | 1808.1 | 1060.1 | 1052.7 |
| sonic-canada | 9 | 2838.6 | 936.4 | 922.1 | 231.3 | 1811.7 | 1069.3 | 1048.2 |

Within each file and CPU, Direct delivered 3.07–4.62× the throughput of
serde_json, 1.57–1.78× simdjson, 2.65–2.89× sonic-rs, 2.69–3.07×
simd-json and 12.27–13.49× Go. These measurements do not support a
10× claim against serde_json.

## Reproduce

Follow the [peer prerequisites](PEERS.md#reproduce). This run used
Rattle `3237c1496` with proofs, O3 and whole-program optimization. Use
a fresh checkout at this report revision. Adjust CPU IDs as needed.
The following Bash commands rerun the selected reader. To replay
another screen, build that revision from the table with `save_reader`
and substitute its archive prefix for `check16` in the paired commands.

```bash
set -e
bench/build-peers.sh
./build.sh build //bench:rason_bench
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers
save_reader() {
  local tree="../packed-$1"
  git worktree add --detach "$tree" "$2"
  (cd "$tree" && ./build.sh build //bench:rason_bench)
  cp "$tree/bazel-bin/bench/rason_bench" "build/$1"
}
save_reader marks64 d5245b6
cp bazel-bin/bench/rason_bench build/check16

counter_pair() {
  local tag=$1 suite=$2 label=$3 cpu=$4 pairs=$5 seed
  shift 5
  for seed in "$@"; do
    python3 bench/counters.py "--$suite" --before build/marks64 --candidate "build/$tag" \
      --iterations 60 --pairs "$pairs" --cpu "$cpu" --seed "$seed" >"build/$tag-$label-$seed.csv"
    cpu=$((cpu+1))
  done
}
counter_pair check16 floats floats 6 6 42 8259
counter_pair check16 widths widths 8 6 42 8259
counter_pair check16 floats repeat 2 12 42 8259
counter_pair check16 floats held 14 12 1337 65537

time_pair() {
  local tag=$1 suite=$2 cpu=$3 ms=$4 cycles=$5 timeout=$6 seed
  local opts=()
  shift 6
  for seed in "$@"; do
    python3 bench/scans.py "--$suite" --before build/marks64 --candidate "build/$tag" \
      --cpu "$cpu" --seed "$seed" --ms "$ms" --cycles "$cycles" "${opts[@]}" \
      --max-busy 16 --busy-timeout "$timeout" --out "build/$tag-$suite-$seed.json"
    cpu=$((cpu+1))
    opts=(--reverse)
  done
}
time_pair check16 floats 22 30 4 180 42 8259
time_pair check16 widths 24 30 4 180 42 8259
time_pair check16 floats 12 45 8 90 1337 65537

cpu=8
opts=()
for seed in 42 8259; do
  python3 bench/counters.py --rotate --seed "$seed" --cpu "$((cpu+4))" --iterations 30 \
    >"build/check16-canada-$seed.csv"
  python3 bench/peers.py --polygon --cpu "$cpu" --seed "$seed" --ms 40 --cycles 3 \
    --max-busy 16 --busy-timeout 120 "${opts[@]}" --out "build/check16-polygon-$seed.json"
  cpu=9
  opts=(--reverse)
done
```

## Audit the archive

Check 7,900 counter observations in 50 CSV files and 26 timing reports.
The standard timing summary rounds ratios to two decimals. For the
percentage changes above, take the median of the unrounded ratios
returned by `comparison` in [report.py](report.py), subtract one and
multiply by 100.

```bash
set -e
r=bench/results
for tag in pack16 packall packorder fuse16 split16 join16 count16 check16 first16 bias16 lead16; do
  for suite in floats widths; do
    python3 bench/counters.py "--$suite" --pairs 6 \
      --pool 42 "$r/$tag-$suite-42.csv" --pool 8259 "$r/$tag-$suite-8259.csv"
    if [[ -f "$r/$tag-$suite-42.json" ]]; then
      python3 bench/report.py "$r/$tag-$suite-42.json" "$r/$tag-$suite-8259.json"
    fi
  done
done
python3 bench/counters.py --floats --pairs 12 \
  --pool 42 "$r/check16-repeat-42.csv" --pool 8259 "$r/check16-repeat-8259.csv" \
  --pool 1337 "$r/check16-held-1337.csv" --pool 65537 "$r/check16-held-65537.csv"
for seed in 42 8259; do
  python3 bench/counters.py --rotate --seed "$seed" --audit "$r/check16-canada-$seed.csv"
done
python3 bench/report.py "$r"/check16-floats-*.json
python3 bench/report.py --throughput "$r"/check16-polygon-*.json
```
