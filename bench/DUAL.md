# Joint lookahead for two binary64 values

The [previous visitor](PAIRS.md) reads one checked `[f64; 2]` per
position. The new [ring visitor](src/polygon.rt) uses the optional
[`Input::f64_pair`](../API.md#read-a-pair-of-binary64-values) method.
The ordinary array reader remains available for all element types.

The shared mask reduced median user-mode CPU cycles on the two Canada
files by 8.13% and 8.65%. **Elapsed throughput was roughly flat on
Canada.** The clearest timing gain came on generated integer pairs.
Both exponents and long decimals cost extra.

## Elapsed time against the previous reader

The [load guard](load_guard.py) requires at most 16 busy CPUs and at
least 75% child CPU share. Its first attempt on the selected build
timed out. The retry completed with both starting orders. Each contributed
eight pairs. A further run at seed 1337 contributed 16. The run at seed
65537 timed out under load and contributed no samples. These are
medians of individual paired throughput ratios over all completed runs.

| Input | Median | Faster | Min–max |
|---|---:|---:|---:|
| serde-canada | 1.00× | 14/32 | 0.60–1.30× |
| sonic-canada | 1.02× | 19/32 | 0.62–1.37× |
| integer | 1.08× | 32/32 | 1.00–1.24× |
| six fractional digits | 1.05× | 30/32 | 0.75–1.42× |
| exponent | 0.98× | 11/32 | 0.70–1.31× |
| long | 0.98× | 5/32 | 0.66–1.17× |

The guard cannot eliminate contention or control frequency. CPU 22
reported a 0.76× ratio of median throughputs for sonic-canada while
CPU 23 reported 1.01×. Both are included. The counter runs below
used separate invocations without this load guard. Their cycle
changes cannot be translated directly into MB/s.

## What the SIMD window checks

After an opening bracket, the [fixed-point reader](../src/number/fixed.rt)
looks at 64 bytes when they are available. A signed byte comparison
marks everything outside the ASCII interval from minus to nine. Clearing
the lowest set bit gives a second trailing-zero count for the next mark.
Both counts are hints. Bounds checks reject missing, empty and oversized
spans before indexing. The marked bytes must be a comma and a closing
bracket.

The interval deliberately admits punctuation such as slash. Each of the
two proposed spans must also pass the checked decimal reader and end at
the exact proposed position. The component contract establishes JSON
number validity for that whole span. Both values must convert before the
cursor advances or the callback is marked complete. Anything else falls
back to the array reader at the original position, including short input,
nested arrays, exponents, whitespace and invalid syntax.

## Why look for both boundaries first

The first build (`dual64`) searched separately for comma and closing
bracket. The next (`dualstop`) checked the first number's boundary
before conversion. In both builds, an unsupported second token could
trigger a second read of the first one. The shared mask (`marks64`)
detects the common fallback cases before either conversion.

The new `--pairforms` suite holds all 8,192 output components fixed.
Replacing an eight-place decimal with an integer followed by `e-6`
also preserves byte count. Two extra trailing zeros on the decimal
make the token lengths equal. The space and long variants add a single
space or 32 fractional zeros to one side of every position. An integer
rounding oracle and the benchmark reference check every output bit.
The suite works with `scans.py`, `counters.py` and `peers.py`.

Median change in retired instructions against the generic pair reader
over 12 pairs per row, six each at seeds 42 and 8259. A positive number
means extra work. These are exploratory runs.

| Input | dual64 | dualstop | marks64 |
|---|---:|---:|---:|
| Exponent first | +27.51% | +5.27% | +6.58% |
| Exponent second | +41.98% | +42.38% | +6.85% |
| Space first | +14.95% | +11.22% | +11.22% |
| Space second | +47.52% | +46.72% | +11.75% |
| Long first | +2.99% | +3.52% | +5.63% |
| Long second | +63.95% | +64.48% | +6.87% |
| Both fixed | −11.71% | −12.55% | −10.59% |
| Both exponent | +18.00% | +3.45% | +4.31% |
| Random mix | +22.89% | +11.86% | +3.72% |

## Confirmation against the generic reader

Each comparison used 12 pairs of processes on each of four CPUs, with
60 iterations per invocation and alternating order. Rows report the
median of 48 individual changes in Linux user-mode counters. The two
order columns split the cycle comparison into 24 pairs each.

| Input | Instructions | Cycles | Generic first | marks64 first | Fewer cycles |
|---|---:|---:|---:|---:|---:|
| serde-canada | −7.35% | −8.13% | −8.11% | −8.28% | 46/48 |
| sonic-canada | −7.64% | −8.65% | −7.76% | −9.17% | 47/48 |
| integer | −12.92% | −10.01% | −8.47% | −10.45% | 44/48 |
| six fractional digits | −10.61% | −6.01% | −6.01% | −6.07% | 45/48 |
| exponent | +4.32% | +3.45% | +2.87% | +3.99% | 8/48 |
| long | +4.14% | +2.92% | +2.44% | +3.40% | 10/48 |

The `--floats` decimal controls decode to the same values. The long
control appends 32 zeros to each six-place decimal. The exponent and
long inputs pay for the speculative check before taking the ordinary
path. For workloads dominated by those forms or by whitespace inside
pairs, prefer `input.read::<[f64; 2]>()`.

## Packed division experiment

In `lanes64` both short coefficients are converted with a packed
two-lane division if each satisfies the scalar exact-operand limit.
Integer-only pairs can skip division. The experiment includes an
[AnTT proof of lane order](https://github.com/relationalproof/rason/blob/ae097777174cba508e7ec3782b10198a6f5c0ced/proofs/Fixed.antt)
and the benchmark binary contains `vdivpd`. The two-lane operation
only applies to a subset of the numbers in the input. Collecting
both coefficients before rounding changes the surrounding code too.

Direct comparison against `marks64` used four seed and CPU
combinations with 12 pairs each. The last column counts wins by
`lanes64`. We kept independent scalar conversions in the final build.

| Input | Instructions | Cycles | Fewer cycles |
|---|---:|---:|---:|
| serde-canada | +10.95% | +1.80% | 13/48 |
| sonic-canada | +10.79% | +3.69% | 8/48 |
| integer | +8.63% | +16.35% | 1/48 |
| six fractional digits | +2.39% | +5.55% | 8/48 |
| exponent | −0.33% | +1.13% | 13/48 |
| long | −0.37% | +0.75% | 18/48 |

## Seven readers on Canada

Each driver extracts 111,126 binary64 values in order from the entire
document. Both files encode the same geometry. See the [task and
implementation differences](POLYGON.md#what-each-driver-does). Each
reader occupied each order position once per file and CPU, with 30
iterations per invocation. Each cell divides a reader's median cycles
by Rason Direct's median on the same input and CPU. Columns show
[CPU 12](results/marks64-canada-42.csv) / [CPU 13](results/marks64-canada-8259.csv).

| Input | Rason Index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 3.29× / 2.86× | 4.68× / 4.32× | 2.98× / 2.66× | 3.33× / 2.66× | 3.12× / 2.58× | 15.20× / 13.99× |
| sonic-canada | 2.99× / 2.92× | 3.24× / 3.00× | 2.32× / 2.30× | 2.68× / 2.54× | 2.82× / 2.67× | 12.80× / 12.41× |


### Elapsed throughput

The [completed timing run on CPU 8](results/marks64-polygon-42.json)
rotated each of the seven drivers through every position three times
per input. The reverse-order run on CPU 9 timed out under load. Its
partial results are excluded. Cells give decimal input MB/s based on
median time per document. With one run, these rates are exploratory.
The separate negative-zero probe returned positive zero for sonic-rs.
The measured outputs agreed bit for bit.

| Input | Direct | Index | serde_json | Go | simdjson | sonic-rs | simd-json |
|---|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 2766.6 | 885.8 | 526.8 | 205.8 | 1688.8 | 987.2 | 965.5 |
| sonic-canada | 2643.9 | 888.9 | 863.7 | 207.4 | 1706.1 | 1002.4 | 971.3 |

Within the same file and CPU, Rason Direct delivered 3.06–5.25× the
throughput of serde_json, 1.55–1.64× that of simdjson, 2.64–2.80×
that of sonic-rs, 2.72–2.87× that of simd-json and 12.75–13.44× that of
Go. The measurements cover typed polygon extraction. They give no
evidence of a tenfold advantage over serde_json.

## Reproduce

Use the [build prerequisites](PEERS.md#reproduce) and a fresh checkout
at the report revision. The test host used a Ryzen AI MAX+ 395 with
Rattle `3237c1496`, proof checking, O3 and whole-program optimization.
Adjust CPU IDs to available cores. The examples run sequentially.
Some measurements overlapped other suites and builds on the shared host.

```bash
set -e
bench/build-peers.sh
./build.sh build //bench:rason_bench
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers

save_reader() {
  local tree="../dual-$1"
  git worktree add --detach "$tree" "$2"
  (cd "$tree" && ./build.sh build //bench:rason_bench)
  cp "$tree/bazel-bin/bench/rason_bench" "build/$1"
}
save_reader read2 ea90f17
save_reader dual64 13f9dc3
save_reader dualstop 4d26b10
save_reader marks64 181d864
save_reader lanes64 ae09777
cmp build/marks64 bazel-bin/bench/rason_bench

compare_readers() {
  local tag=$1 baseline=$2 suite=$3 label=$4 count=$5 cpu=$6 seed
  shift 6
  for seed in "$@"; do
    python3 bench/counters.py "--$suite" --before "build/$baseline" --candidate "build/$tag" \
      --iterations 60 --pairs "$count" --cpu "$cpu" --seed "$seed" >"build/$tag-$label-$seed.csv"
    cpu=$((cpu+1))
  done
}
for tag in dual64 dualstop marks64 lanes64; do
  compare_readers "$tag" read2 floats floats 6 6 42 8259
  compare_readers "$tag" read2 pairforms pairforms 6 8 42 8259
done
for tag in marks64 lanes64; do
  compare_readers "$tag" read2 floats repeat 12 2 42 8259
  compare_readers "$tag" read2 floats held 12 14 1337 65537
done
compare_readers lanes64 marks64 floats paired 12 18 42 8259
compare_readers lanes64 marks64 floats extra 12 20 1337 65537
cpu=12
for seed in 42 8259; do
  python3 bench/counters.py --rotate --iterations 30 --cpu "$cpu" --seed "$seed" \
    >"build/marks64-canada-$seed.csv"
  cpu=13
done
```

### Guarded timing runs

```bash
set -e
time_reader() {
  local label=$1 tag=$2 cpu=$3 ms=$4 cycles=$5 timeout=$6 seed
  shift 6
  local opts=()
  for seed in "$@"; do
    python3 bench/scans.py --floats --before build/read2 --candidate "build/$tag" \
      --ms "$ms" --cycles "$cycles" --cpu "$cpu" --seed "$seed" "${opts[@]}" \
      --max-busy 16 --busy-timeout "$timeout" --out "build/$label-floats-$seed.json"
    cpu=$((cpu+1))
    opts=(--reverse)
  done
}
time_reader marks64 marks64 22 30 4 180 42 8259
time_reader lanes64 lanes64 24 30 4 180 42 8259
time_reader held64 marks64 12 45 8 90 1337 65537
cpu=8
opts=()
for seed in 42 8259; do
  python3 bench/peers.py --polygon --cpu "$cpu" --seed "$seed" --ms 40 --cycles 3 \
    --max-busy 16 --busy-timeout 120 "${opts[@]}" --out "build/marks64-polygon-$seed.json"
  cpu=9
  opts=(--reverse)
done
```

### Check the archive

Reconstruct the seeded inputs and check 3,364 observations in 30 counter
archives plus six timing reports. Change `r` to `build` to audit
local reruns.

```bash
set -e
r=bench/results
for tag in dual64 dualstop marks64 lanes64; do
  for suite in floats pairforms; do
    python3 bench/counters.py "--$suite" --pairs 6 \
      --pool 42 "$r/$tag-$suite-42.csv" --pool 8259 "$r/$tag-$suite-8259.csv"
  done
done
pool_floats() {
  python3 bench/counters.py --floats --pairs 12 \
    --pool 42 "$r/$1-$2-42.csv" --pool 8259 "$r/$1-$2-8259.csv" \
    --pool 1337 "$r/$1-$3-1337.csv" --pool 65537 "$r/$1-$3-65537.csv"
}
pool_floats marks64 repeat held
pool_floats lanes64 repeat held
pool_floats lanes64 paired extra
for seed in 42 8259; do
  python3 bench/counters.py --rotate --seed "$seed" --audit "$r/marks64-canada-$seed.csv"
done
python3 bench/report.py "$r"/{marks64,held64}-floats-*.json
python3 bench/report.py "$r"/lanes64-floats-*.json
python3 bench/report.py --throughput "$r"/marks64-polygon-*.json
```
