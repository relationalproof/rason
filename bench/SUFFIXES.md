# Reading long fractional parts

How far does the advantage of a typed reader extend when the input
contains many more digits than a binary64 can retain? We measured
[direct polygon decoding](POLYGON.md) in Rason `cd05cee` and five other
libraries. Every driver consumes the complete document and returns one
contiguous array of doubles. Indexed is the second Rason path.

On the **two upstream Canada files**, serde_json used **2.51–3.47×**
as many CPU cycles as Rason Direct. On **generated decimals with 2,048
fractional places**, it used **19.61–21.71×** as many. These are ratios
of median hardware counts.

Each round compares drivers in the same rotation. At 256 places,
serde_json used at least ten times the cycles of Direct in 8 of 14 rounds.
At 512, 1,024 and 2,048 places it did so in all 42 rounds, compared
with zero of 28 rounds on Canada. At 2,048 places each of the five
external libraries crossed that threshold in all 14 rounds.
These long numbers exercise a specialized conversion path. The
experiment says little about DOM construction, writing or typical JSON
payloads.

**Timing limit.** Both Canada runs finished. The separate timed
sweep of generated decimals stopped at 256 places after the host
exceeded the load guard for 300 seconds. We excluded the incomplete
run. The 10× comparisons above describe user-space CPU cycles only.

## Elapsed time on Canada

The [forward run](results/cap-polygon-42.json) on CPU 8 and the
[reverse run](results/cap-polygon-8259.json) on CPU 10 each rotated
all seven drivers twice. Values are median input MB/s over 14 rounds.
Timed drivers warmed up before a target of 30 ms per sample. The host
load guard retried 45 and 24 samples respectively.

| File | Seed | Direct | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 42 | 2,563.2 | 911.9 | 669.7 | 1,762.6 | 1,068.7 | 986.7 | 193.7 |
| serde-canada | 8259 | 2,520.2 | 923.3 | 659.4 | 1,713.3 | 1,044.7 | 995.8 | 192.7 |
| sonic-canada | 42 | 2,243.3 | 885.3 | 864.2 | 1,707.3 | 984.8 | 976.6 | 189.8 |
| sonic-canada | 8259 | 2,252.4 | 907.0 | 877.0 | 1,746.5 | 1,031.1 | 1,013.4 | 186.6 |

Direct had 2.57–3.83× the median throughput of serde_json, 1.29–1.47×
that of simdjson, 2.18–2.41× that of sonic-rs, 2.22–2.60× that of
simd-json and 11.82–13.23× that of Go. It won 55 of 56 paired rounds
against simdjson and 56 of 56 against every other driver. No individual
pair reached 10× against serde_json. Against Go, 54 pairs did.

## CPU work across libraries

The table divides the median user-space cycles of each column by the
median for Direct on the same document and CPU. A value of 2× means
that the column used twice as many cycles. Cells show **A / B**,
with identical rounded values printed once. A ran on logical CPU 13
with seed 42, B on CPU 12 with seed 8259. Canada uses the same files
in both runs. Each driver appeared once in each of seven positions.
The [Canada A](results/cap-polygon-42.csv), [Canada B](results/cap-polygon-8259.csv),
[generated A](results/cap-peers-42.csv) and [generated B](results/cap-peers-8259.csv)
archives include the raw counts.

| File or decimal places | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.57× / 2.69× | 3.19× / 3.47× | 2.40× / 2.61× | 2.09× / 2.16× | 2.12× / 2.27× | 11.44× / 11.22× |
| sonic-canada | 2.56× / 2.42× | 2.51× / 2.52× | 2.29× / 2.22× | 2.20× / 2.12× | 2.05× / 2.27× | 11.51× / 11.83× |
| 20 | 1.66× / 1.61× | 3.72× / 3.78× | 3.64× / 3.59× | 2.43× / 2.44× | 2.84× / 2.85× | 7.91× / 8.06× |
| 30 | 1.48× / 1.60× | 3.75× / 4.12× | 3.36× / 4.31× | 2.49× / 2.57× | 2.94× / 3.14× | 8.46× / 9.00× |
| 50 | 1.80× / 1.84× | 4.50× / 4.89× | 4.85× / 5.67× | 3.32× / 3.25× | 3.24× / 3.88× | 12.35× / 12.36× |
| 51 | 1.73× / 1.80× | 4.34× / 4.81× | 5.47× / 5.50× | 3.20× / 3.22× | 3.79× / 3.72× | 10.98× / 12.39× |
| 52 | 1.86× / 1.80× | 4.93× / 4.85× | 5.12× / 5.63× | 3.14× / 3.23× | 3.49× / 3.77× | 12.92× / 12.33× |
| 60 | 1.77× / 1.89× | 4.49× / 5.17× | 4.81× / 6.29× | 3.42× / 3.56× | 3.11× / 4.26× | 10.97× / 13.56× |
| 61 | 1.80× / 1.93× | 5.79× / 5.17× | 6.82× / 6.26× | 4.28× / 3.55× | 4.61× / 4.20× | 16.68× / 13.56× |
| 62 | 1.92× / 1.90× | 4.34× / 5.20× | 6.30× | 3.54× / 3.58× | 3.56× / 4.15× | 11.57× / 13.61× |
| 63 | 1.84× / 1.94× | 4.94× / 5.32× | 6.76× / 6.45× | 3.87× / 3.60× | 4.37× / 4.34× | 13.93× / 14.06× |
| 82 | 2.10× / 2.14× | 5.81× / 6.07× | 7.77× / 8.00× | 4.40× / 4.28× | 4.81× / 4.87× | 16.00× / 16.75× |
| 83 | 2.07× / 2.04× | 5.73× / 5.72× | 7.58× / 7.65× | 4.21× / 4.09× | 4.60× / 4.68× | 16.03× / 16.17× |
| 84 | 2.06× / 2.08× | 5.81× / 5.75× | 7.74× / 7.37× | 4.27× / 4.20× | 4.73× / 4.66× | 16.24× / 15.01× |
| 128 | 2.43× / 2.14× | 7.06× / 7.25× | 10.30× / 9.26× | 5.52× / 5.04× | 5.87× / 5.36× | 21.04× / 18.06× |
| 256 | 3.23× / 3.15× | 9.72× / 10.64× | 15.67× / 15.94× | 8.56× / 9.26× | 8.55× / 8.88× | 30.89× / 32.44× |
| 512 | 4.48× / 4.55× | 14.19× / 14.48× | 25.07× / 24.40× | 12.00× / 12.66× | 12.34× / 11.81× | 44.19× / 43.74× |
| 1024 | 5.52× / 5.51× | 17.87× / 17.25× | 32.79× / 30.45× | 13.81× / 14.60× | 15.76× / 14.91× | 58.27× / 54.55× |
| 2048 | 6.84× / 6.37× | 21.71× / 19.61× | 41.03× / 36.38× | 14.45× / 13.81× | 18.86× / 16.81× | 72.03× / 63.76× |

<details>
<summary>Retired instructions per driver divided by Direct</summary>

| File or decimal places | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.26× | 2.58× | 1.68× | 1.91× | 1.60× | 9.01× |
| sonic-canada | 2.13× | 2.07× | 1.53× | 1.82× | 1.45× | 8.86× / 8.85× |
| 20 | 1.55× | 3.24× / 3.26× | 2.96× / 2.97× | 1.94× / 1.91× | 2.62× / 2.63× | 6.18× / 6.20× |
| 30 | 1.58× | 3.81× / 3.83× | 3.75× / 3.77× | 2.20× / 2.17× | 3.02× / 3.03× | 7.20× / 7.22× |
| 50 | 1.85× | 4.52× / 4.55× | 4.95× / 4.98× | 2.84× / 2.79× | 3.59× / 3.60× | 9.48× / 9.52× |
| 51 | 1.83× | 4.47× / 4.49× | 4.96× / 4.99× | 2.82× / 2.77× | 3.56× / 3.57× | 9.40× / 9.42× |
| 52 | 1.83× / 1.84× | 4.50× / 4.53× | 4.87× / 4.90× | 2.86× / 2.81× | 3.61× / 3.62× | 9.48× / 9.52× |
| 60 | 1.93× / 1.94× | 4.79× / 4.82× | 5.35× / 5.37× | 3.12× / 3.06× | 3.85× / 3.87× | 10.30× / 10.34× |
| 61 | 1.94× / 1.95× | 4.82× / 4.85× | 5.45× / 5.48× | 3.15× / 3.10× | 3.90× / 3.92× | 10.39× / 10.43× |
| 62 | 1.96× / 1.97× | 4.86× / 4.89× | 5.57× / 5.60× | 3.19× / 3.13× | 3.95× / 3.96× | 10.51× / 10.56× |
| 63 | 1.97× / 1.98× | 4.89× / 4.92× | 5.68× / 5.71× | 3.23× / 3.17× | 3.99× / 4.01× | 10.66× / 10.70× |
| 82 | 2.22× / 2.23× | 5.58× / 5.60× | 6.76× / 6.78× | 3.83× / 3.75× | 4.47× / 4.48× | 12.66× / 12.69× |
| 83 | 2.20× / 2.21× | 5.52× / 5.54× | 6.76× / 6.78× | 3.80× / 3.72× | 4.45× | 12.54× / 12.57× |
| 84 | 2.21× | 5.55× / 5.57× | 6.67× / 6.69× | 3.83× / 3.75× | 4.49× / 4.50× | 12.66× / 12.69× |
| 128 | 2.71× | 6.96× / 6.98× | 9.05× / 9.07× | 5.13× / 4.98× | 5.57× | 16.73× / 16.77× |
| 256 | 3.97× | 10.43× / 10.50× | 15.07× / 15.10× | 8.29× / 8.36× | 8.44× / 8.47× | 26.96× / 27.03× |
| 512 | 6.01× / 5.96× | 16.26× / 16.29× | 24.84× / 24.66× | 13.00× / 13.72× | 13.12× / 13.06× | 43.52× / 43.25× |
| 1024 | 8.57× / 8.29× | 23.29× / 22.94× | 37.18× / 35.98× | 17.56× / 18.96× | 19.04× / 18.45× | 64.51× / 62.42× |
| 2048 | 11.52× / 10.97× | 30.76× / 29.56× | 51.14× / 48.82× | 21.12× / 21.26× | 25.56× / 24.60× | 87.74× / 84.00× |

</details>

The two Canada files have 111,126 components each. The
[generator](scans.py) alternates `0.` and `-0.` followed by random
digits. It extends the same prefixes between widths and reduces the
component count to keep the input bounded. The count is the smaller of
8,192 and twice the integer part of 262,144 divided by the width.
At 2,048 places each document has only 256 components. This changes
how often the readers allocate, convert a number or check a delimiter
per input byte. Compare libraries **within a row**.

serde_json 1.0.157 uses `float_roundtrip`. simdjson 5.2.0 uses On-Demand
with padded input and a reusable parser. simd-json 0.19.0 restores the
mutable input on every iteration. Go 1.27.3 flattens nested slices.
sonic-rs 0.5.12 returned positive zero on the separate negative-zero
probe. All seven matched the reference byte for byte on the documents
in these tables. See the [driver descriptions](POLYGON.md#what-each-driver-does).

## What changed

The [fixed-point reader](../src/number/fixed.rt) previously required
a boundary in its first 64 bytes to use the extended path. It checked
discarded digits one at a time. The new reader retains up to 19
coefficient digits. If the 32-byte lookahead fills, the shared number
scanner checks successive SIMD windows for the first non-digit.
The scalar loop handles the final partial window.

If a suffix of length `k` follows coefficient `a`, the exact unsigned
coefficient lies in `[a × 10^k, (a + 1) × 10^k)` with `k` more fractional
places. The reader only discards digits when the endpoint conversions
agree bit for bit. It defers uncertain rounding and exponents to the
general reader. The [proof](../proofs/FractionRun.antt) covers the
digit run and interval. The [conformance notes](../CONFORMANCE.md)
describe the limits of the proof and the independent rounding tests.

The [first implementation](results/suffix-suffixes-42.csv) at `b2ef882`
ran the same scanner even when a delimiter was already visible. At
20 places this increased instructions by 10.9% in both runs and
cycles by 11.2% and [12.3%](results/suffix-suffixes-8259.csv).
The final version passes only the slice up to a known boundary.
This cut the instruction penalty at 20 places to 3.3%. The
[precision sweep A](results/cap-precision-42.csv) and
[sweep B](results/cap-precision-8259.csv) still show 3.1–4.1% more
instructions at 20, 24 and 28 places for all three sign layouts.

## Changes from the previous reader

The table compares `cd05cee` with `8c6ad1e`. Negative values mean
less CPU work. Four pairs alternate which revision runs first on
each CPU. The last column counts pairs where Direct used fewer cycles.
The [short controls A](results/cap-tails-42.csv) and
[short controls B](results/cap-tails-8259.csv) include all widths
1–17. Selected controls appear here alongside every width from the
[dense sweep A](results/cap-suffixes-42.csv) and
[dense sweep B](results/cap-suffixes-8259.csv).

| Input or decimal places | Instructions A | Instructions B | Cycles A | Cycles B | Fewer cycles |
|---|---:|---:|---:|---:|---:|
| serde-canada | −1.1% | −1.1% | −1.5% | −6.7% | 7/8 |
| sonic-canada | −1.2% | −1.2% | +0.9% | +6.4% | 3/8 |
| integer | <0.1% | <0.1% | −3.0% | −0.7% | 5/8 |
| fixed | −1.4% | −1.4% | −3.4% | −6.4% | 7/8 |
| exponent | −0.2% | −0.2% | −4.2% | +5.4% | 3/8 |
| long | −15.2% | −15.2% | −10.4% | −5.3% | 7/8 |
| width-1 | −1.4% | −1.4% | −4.4% | −13.7% | 6/8 |
| width-6 | −1.4% | −1.4% | −1.7% | +10.8% | 5/8 |
| width-17 | −0.7% | −0.7% | −4.1% | −11.9% | 7/8 |
| mixed | −1.1% | −1.1% | −2.6% | +5.9% | 4/8 |
| mixed-all | −1.2% | −1.2% | −7.4% | −4.6% | 8/8 |
| 20 | +3.3% | +3.3% | −1.8% | +1.6% | 3/8 |
| 30 | −7.2% | −7.2% | −4.1% | −1.6% | 7/8 |
| 50 | −23.0% | −23.1% | −18.0% | −18.0% | 8/8 |
| 51 | −22.4% | −22.5% | −18.9% | −18.6% | 8/8 |
| 52 | −22.1% | −22.2% | −17.5% | −15.9% | 8/8 |
| 60 | −27.0% | −27.1% | −21.3% | −20.7% | 8/8 |
| 61 | −38.2% | −38.4% | −36.3% | −36.8% | 8/8 |
| 62 | −46.2% | −46.4% | −46.5% | −46.6% | 8/8 |
| 63 | −46.6% | −46.8% | −47.0% | −47.9% | 8/8 |
| 82 | −52.9% | −53.1% | −52.0% | −52.1% | 8/8 |
| 83 | −52.5% | −52.7% | −52.2% | −56.4% | 8/8 |
| 84 | −52.6% | −52.7% | −51.9% | −53.7% | 8/8 |
| 128 | −61.7% | −61.8% | −59.5% | −60.6% | 8/8 |
| 256 | −74.3% | −74.4% | −70.5% | −66.8% | 8/8 |
| 512 | −83.3% | −83.2% | −80.5% | −79.3% | 8/8 |
| 1024 | −88.4% | −88.0% | −85.9% | −85.0% | 8/8 |
| 2048 | −91.5% | −91.1% | −88.5% | −88.4% | 8/8 |

The new reader used fewer cycles in all 120 pairs spanning 50 to
2,048 places. At 20 places the changes were small and went in
opposite directions. Both Canada files took about 1% fewer
instructions. Serde Canada used fewer cycles in seven of eight
pairs, while sonic-rs Canada used more in five of eight. These data
do not establish a consistent improvement on Canada.

## Reproduce

The host was a shared Ryzen AI MAX+ 395 running Linux 7.2.15-1-omarchy
with Rattle `3237c1496` and rustc 1.99.1. Linux perf counts user-space
events for the whole process, including setup, warmup and 20 repeated
decodes per driver or 60 for revision comparisons. Cycles vary with
contention, frequency and scheduling. The different iteration counts
also change the share of setup costs. Keep the two experiments separate.

Follow the [polygon setup](POLYGON.md#reproduce) and choose CPUs
available on the machine. The two sets of archives use `suffix` for
the initial scanner and `cap` for the final one. The latter includes
the additional tests for exact midpoints at 2,048 places.

```sh
set -e
git worktree add --detach ../rason-before 8c6ad1e
git worktree add --detach ../rason-first b2ef882
git worktree add --detach ../rason-final cd05cee
(cd ../rason-before && ./build.sh build //bench:rason_bench)
for stage in suffix cap; do
  path=../rason-first
  if [ "$stage" = cap ]; then path=../rason-final; fi
  (
    cd "$path"
    bench/build-peers.sh
    ./test.sh
    python3 -m unittest discover -s bench
    python3 bench/check_floats.py --stress --peers
    previous=../rason-before/bazel-bin/bench/rason_bench
    for seed in 42 8259; do
      cpu=13
      if [ "$seed" = 8259 ]; then cpu=12; fi
      set -- --cpu "$cpu" --seed "$seed"
      python3 bench/counters.py --suffixes --rotate --iterations 20 "$@" >"build/$stage-peers-$seed.csv"
      python3 bench/counters.py --rotate --iterations 20 "$@" >"build/$stage-polygon-$seed.csv"
      for suite in suffixes tails precision; do
        python3 bench/counters.py "--$suite" --pairs 4 --before "$previous" --iterations 60 "$@" >"build/$stage-$suite-$seed.csv"
      done
    done
  )
done
```

To collect wall-clock samples on a quiet machine, run the following
in the final checkout. The load guard retries samples above 16 active
CPUs or below 75% child CPU share. A timeout aborts the run.

```sh
set -e
for seed in 42 8259; do
  cpu=8
  if [ "$seed" = 8259 ]; then cpu=10; fi
  set -- --cpu "$cpu" --seed "$seed" --ms 30 --max-busy 16 --busy-timeout 300
  if [ "$seed" = 8259 ]; then set -- "$@" --reverse; fi
  python3 bench/peers.py --polygon --cycles 2 "$@" --out "build/cap-polygon-$seed.json"
  python3 bench/peers.py --suffixes --cycles 2 "$@" --out "build/cap-peers-$seed.json"
  python3 bench/scans.py --suffixes --before ../rason-before/bazel-bin/bench/rason_bench --cycles 4 "$@" --out "build/cap-suffixes-$seed.json"
done
```

Audit all published measurements from the repository root. The audit
regenerates inputs and reference outputs and checks hashes, driver
order and completeness without running the benchmark binaries.
The last two columns of each rotation report reproduce the ratios
of median instructions and cycles relative to Direct.

```sh
set -e
dir=bench/results
for stage in suffix cap; do
  for seed in 42 8259; do
    python3 bench/counters.py --suffixes --rotate --seed "$seed" --audit "$dir/$stage-peers-$seed.csv"
    python3 bench/counters.py --rotate --seed "$seed" --audit "$dir/$stage-polygon-$seed.csv"
    for suite in suffixes tails precision; do
      python3 bench/counters.py "--$suite" --pairs 4 --seed "$seed" --audit "$dir/$stage-$suite-$seed.csv"
    done
  done
done
python3 bench/report.py --throughput "$dir"/cap-polygon-*.json
for driver in indexed serde simdjson sonic simd go; do
  python3 bench/report.py --reference "$driver" "$dir"/cap-polygon-*.json
done
```
