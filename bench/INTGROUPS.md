# Short integers in typed polygon decoding

The [nine-place reader](NINE.md) improved one fractional
width but lost 34 of 40 pairs on an integer control. We repeated
that comparison against `81bca27` before changing the reader. The
integer input used 9.8% and 9.4% more cycles and lost all 12 pairs.
The instruction counts were effectively unchanged.

**The two-group reader reduced user-space cycles by 26.8% and
27.0% on that control, winning 40 of 40 pairs against `c48657a`.**
On the nine large-integer documents it won 358 of 360 pairs.
There is a cost on fractional inputs. The two Canada documents
took 4.2–5.3% more cycles in the confirmation runs. The short
fractional widths showed little consistent change.

## What the inputs measure

Each driver reads a JSON document and extracts the first polygon
into one vector of binary64 coordinates. This measures typed
decoding, including the array traversal and allocation. Integer
tokens in these documents are still decoded to doubles. No result
here measures decoding into an integer type, constructing a DOM or
writing JSON.

The original integer control samples from −90,000,000 through
89,999,999, so most components have eight digits. The new
[`--compact` suite](scans.py) separates width, order and decimal
point position. Each seed generates 24 documents.

* Fourteen inputs keep 1 through 14 leading digits of the same
  8,192 signed magnitudes. None has a leading zero.
* Two inputs take the first 512 values at every width, once grouped
  by width and once shuffled. Both contain the same 7,168 numbers.
* Eight inputs move the point through a nine-digit coefficient,
  keeping the sign, digits, order and document size fixed.

The [integer oracle](check_floats.py) checked the bits of all
389,120 components across both seeds against the Python reference
and seven readers. The [native test](../src/number/fixed.rt) varies
the sign and digit position through 19 digits, comparing the
coefficient, scale and consumed bytes with and without a full
lookahead.

## The algorithm and its limits

The [reader](../src/number/fixed.rt) already checks up to three
initial digits when a 32-byte lookahead is available and the first
digit is nonzero. When those digits reach the known end, the reader
now returns immediately. Otherwise it can combine a full group of
eight digits and a final group of one to eight digits. If a group
contains a point or another non-digit, its reduction fails without
advancing the cursor. The scalar path resumes at the start of that
group. A twentieth digit still uses checked arithmetic.

The [SIMD proof](../proofs/Tail.antt) reuses a result about a
successful fractional reduction. The same bytes keep the integer
state and leave the fractional count at zero. The new coefficient
is `prefix × 10^width + digits`. A prefix below `10^3` stays below
`10^11` after eight digits and below `10^19` after eight more.
The [transition proof](../proofs/Lib.antt) connects that prefix to
the fractional path. The [proof boundary](../CONFORMANCE.md#proof-boundary)
still applies to the final binary64 value. A second [native test](../src/typed_tests.rt)
substitutes every byte in every suffix lane of signed and unsigned
11- and 19-digit inputs. It checks acceptance and exact output bits
against the short-slice path in 12,288 cases.

| [Raw data](results/) prefix | Revision | Change |
|---|---|---|
| revisit | `c48657a` | Repeat the previous comparison against `81bca27` |
| inttail | `934d5c5` | Finish up to eight remaining integer digits in one group |
| intblocks | `d3781b9` | Allow a full group before the final one |
| intpoint | `9ca9073` | Also locate a point inside the last group before reducing it |
| intcall | `2b989a3` | Keep the two-group algorithm but force the reduction into a separate function |

## Initial comparisons

The following cycle changes compare each candidate with `c48657a`.
Every cell lists seed 42 then 8259. We alternated the execution order
for six pairs per seed. Negative percentages mean fewer cycles. The
two-group version helped at widths 12 through 19. Searching for the
point before reducing the last group slowed four-digit integers
and most decimals with four or more digits before the point.

| Input | inttail | intblocks | intpoint | intcall |
|---|---:|---:|---:|---:|
| serde-canada | +3.7% / +2.5% | +7.2% / +4.0% | +5.4% / -0.9% | -2.8% / +1.0% |
| sonic-canada | +3.6% / +3.8% | +5.9% / +3.9% | +3.6% / +4.8% | -0.2% / -0.6% |
| integer | -25.2% / -31.9% | -25.6% / -28.0% | -18.7% / -20.3% | -17.7% / -17.8% |
| width-3 | +0.6% / -0.1% | +0.1% / -2.4% | -0.5% / -1.2% | +2.4% / -1.2% |
| width-9 | +1.9% / +1.1% | +3.9% / +8.7% | +3.9% / +11.4% | -3.3% / -0.7% |
| mixed-all | -8.1% / +3.5% | +4.8% / +6.4% | +7.4% / +2.7% | +2.2% / +2.9% |
| int-4 | -6.2% / -2.6% | -0.2% / -0.1% | +7.6% / +14.2% | +8.2% / +13.8% |
| int-8 | -27.6% / -24.0% | -25.5% / -24.2% | -21.1% / -14.2% | -14.3% / -14.4% |
| int-14 | -8.7% / -9.0% | -31.8% / -32.1% | -38.1% / -44.5% | -7.9% / -11.7% |
| int-grouped | -20.3% / -20.8% | -25.9% / -25.0% | -22.4% / -19.2% | -15.2% / -15.3% |
| int-shuffled | -25.9% / -20.3% | -24.4% / -31.1% | -20.3% / -14.8% | -12.6% / -13.4% |
| point-4 | +6.8% / +8.5% | +7.7% / +12.5% | +67.7% / +20.3% | +20.6% / +19.0% |
| point-6 | +4.8% / +3.8% | +6.0% / +7.1% | +17.7% / +14.7% | +18.4% / +14.6% |
| point-8 | +2.2% / +2.5% | +6.6% / +8.9% | +0.3% / -0.9% | +13.3% / +17.5% |

The out-of-line variant came closer to the baseline on Canada.
It gave up much of the integer gain, particularly near `2^53`
(6.4–6.5% fewer cycles against the baseline), and made points after
four to eight digits more expensive. We kept the inlined
`intblocks` version for its gains across integer widths and orderings.
Applications dominated by long fractions should check the full
comparison below.

## Two-group confirmation

The following tables show changes in median user-space instructions
and cycles against `c48657a`. Each run alternated the order for
20 pairs. Wins count pairs in which the candidate used fewer cycles.
The first number in each cell is for seed 42, the second for 8259.
Perf counted the process including startup and warmup. Host load
varied. Some suites ran concurrently. The timing guard requires at
most 16 busy CPUs across the host and at least 75% child CPU time
during each invocation. Both `intblocks` and `intpoint` timed out
after 120 seconds waiting for acceptable load on seed 42. We have
no guarded throughput measurement for this study.

### Generated short numbers

The [first](results/intblocks-sweep-42.csv) and
[second](results/intblocks-sweep-8259.csv) runs used CPUs 4 and 5.
The shuffled integers used fewer cycles in 39 pairs. Four digits
was the weakest integer case. At that width the SIMD path executes
more instructions to process a single remaining digit.

| Input | Instructions | Cycles | Cycle wins |
|---|---:|---:|---:|
| int-1 | -12.4% / -12.4% | -21.1% / -21.1% | 39/40 |
| int-2 | -11.3% / -11.3% | -19.3% / -17.2% | 33/40 |
| int-3 | -11.3% / -11.3% | -16.6% / -18.1% | 37/40 |
| int-4 | +16.8% / +16.8% | -0.8% / -3.7% | 24/40 |
| int-5 | +8.6% / +8.6% | -6.0% / -7.2% | 37/40 |
| int-6 | +1.4% / +1.4% | -11.9% / -14.7% | 39/40 |
| int-7 | -4.9% / -4.9% | -17.9% / -18.0% | 39/40 |
| int-8 | -10.5% / -10.5% | -21.6% / -23.2% | 40/40 |
| int-9 | -15.4% / -15.4% | -27.0% / -26.8% | 40/40 |
| int-10 | -19.8% / -19.8% | -29.6% / -30.7% | 40/40 |
| int-11 | -23.8% / -23.8% | -34.1% / -33.7% | 40/40 |
| int-12 | -14.8% / -14.8% | -25.9% / -25.6% | 40/40 |
| int-13 | -18.6% / -18.6% | -29.0% / -28.5% | 40/40 |
| int-14 | -22.2% / -22.2% | -33.1% / -31.0% | 40/40 |
| int-grouped | -11.4% / -11.4% | -25.2% / -23.4% | 38/40 |
| int-shuffled | -11.4% / -11.4% | -28.8% / -26.1% | 39/40 |
| point-1 | -2.5% / -2.5% | +3.5% / +2.9% | 6/40 |
| point-2 | -2.3% / -2.3% | +1.7% / +1.1% | 12/40 |
| point-3 | -2.3% / -2.3% | -0.1% / +1.5% | 20/40 |
| point-4 | +15.9% / +15.9% | +7.8% / +12.1% | 11/40 |
| point-5 | +15.1% / +15.1% | +8.6% / +4.2% | 7/40 |
| point-6 | +14.4% / +14.4% | +7.9% / +7.0% | 2/40 |
| point-7 | +13.7% / +13.7% | +11.5% / +4.5% | 6/40 |
| point-8 | +11.8% / +11.8% | +8.5% / +7.5% | 8/40 |

### Large integers

See the [magnitude ranges](INTEGERS.md#revision-comparison).
This sweep used CPUs 14 and 15. The near-53 case straddles the
largest consecutive exactly representable integer in binary64.

| Input | Instructions | Cycles | Cycle wins |
|---|---:|---:|---:|
| digits-15 | -25.4% / -25.4% | -34.4% / -35.3% | 40/40 |
| exact-16 | -28.3% / -28.3% | -36.5% / -37.0% | 39/40 |
| large-16 | -26.7% / -26.7% | -27.5% / -29.1% | 40/40 |
| digits-17 | -29.3% / -29.3% | -29.1% / -31.4% | 39/40 |
| digits-18 | -31.7% / -31.7% | -34.1% / -34.5% | 40/40 |
| signed-19 | -34.0% / -34.0% | -35.1% / -35.5% | 40/40 |
| unsigned-19 | -34.0% / -34.0% | -35.2% / -36.7% | 40/40 |
| digits-20 | -15.4% / -15.4% | -23.0% / -22.5% | 40/40 |
| near-53 | -27.5% / -27.5% | -23.5% / -25.2% | 40/40 |

### Canada and the fractional sweep

The [first](results/intblocks-repeat-42.csv) and
[second](results/intblocks-repeat-8259.csv) runs used CPUs 2 and 3.
On the integer control, branch count dropped 30.1% and branch
misses dropped 94.5% in both runs. Median per-pair cycle changes
were −27.3% when the baseline ran first and −26.7% when the
candidate ran first. Both Canada documents cost more cycles
in each order despite slightly lower instruction counts.

| Input | Instructions | Cycles | Cycle wins |
|---|---:|---:|---:|
| serde-canada | -1.1% / -1.1% | +4.2% / +5.3% | 8/40 |
| sonic-canada | -1.2% / -1.2% | +4.8% / +4.5% | 3/40 |
| integer | -9.8% / -9.8% | -26.8% / -27.0% | 40/40 |
| fixed | -2.3% / -2.3% | +0.9% / -1.0% | 13/40 |
| exponent | +0.4% / +0.4% | +3.0% / +1.9% | 7/40 |
| long | +0.6% / +0.6% | -2.9% / -4.7% | 35/40 |
| width-1 | -0.3% / -0.3% | +0.3% / +0.8% | 21/40 |
| width-2 | -2.3% / -2.3% | -0.5% / +1.0% | 16/40 |
| width-3 | -2.3% / -2.3% | +0.4% / -0.8% | 22/40 |
| width-4 | -2.3% / -2.3% | -0.3% / -0.3% | 20/40 |
| width-5 | -2.3% / -2.3% | -1.1% / -0.3% | 20/40 |
| width-6 | -2.3% / -2.3% | +0.9% / +2.7% | 20/40 |
| width-7 | -2.3% / -2.3% | -1.4% / +1.9% | 19/40 |
| width-8 | -2.3% / -2.3% | +0.5% / +2.1% | 16/40 |
| width-9 | +0.3% / +0.3% | +3.8% / +3.9% | 9/40 |
| width-10 | -1.1% / -1.1% | +6.1% / +4.1% | 5/40 |
| width-11 | -1.1% / -1.1% | +3.2% / +4.6% | 10/40 |
| width-12 | -1.1% / -1.1% | +5.3% / +5.3% | 5/40 |
| width-13 | -1.1% / -1.1% | +5.8% / +5.8% | 7/40 |
| width-14 | -1.1% / -1.1% | +5.4% / +4.6% | 8/40 |
| width-15 | -1.1% / -1.1% | +3.8% / +7.0% | 8/40 |
| width-16 | -1.1% / -1.1% | +3.8% / +2.7% | 9/40 |
| width-17 | +0.6% / +0.6% | +5.7% / +5.5% | 6/40 |
| mixed | -1.0% / -1.0% | +3.9% / +5.2% | 10/40 |
| mixed-all | -1.3% / -1.3% | +2.8% / +6.1% | 12/40 |

A separate [direct comparison](results/intblocks-previous-42.csv)
against `81bca27`, before the [nine-place change](NINE.md), used
six pairs per seed. The integer control used 19.5% and 20.2%
fewer cycles. The nine-place case used 16.2% and 15.9% fewer.
Both won all 12 pairs. Canada still regressed in that comparison.
See the [second seed](results/intblocks-previous-8259.csv).

## Seven-reader comparison for intblocks

These ratios divide median cycles for each reader by median cycles
for Rason Direct. Higher numbers favor Direct. Each driver ran in
every position once for each input and seed. CPUs 12 and 13 used
30 iterations per invocation. See the [driver descriptions](POLYGON.md#what-each-driver-does)
and the raw rotations for [Canada](results/intblocks-canada-42.csv)
and [generated inputs](results/intblocks-compactpeers-42.csv).
The two Canada files encode the same geometry. The cycle ratios
against serde_json range from 2.26× to 3.21× on them, well below
10×.

| Input | Rason Index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.38× / 2.38× | 3.21× / 3.20× | 1.95× / 1.98× | 2.07× / 2.09× | 2.10× / 2.10× | 11.89× / 11.95× |
| sonic-canada | 2.22× / 2.24× | 2.26× / 2.34× | 1.84× / 1.83× | 1.97× / 1.99× | 1.90× / 1.92× | 10.92× / 11.01× |
| int-1 | 3.85× / 3.89× | 2.70× / 2.75× | 2.37× / 2.28× | 2.54× / 2.52× | 2.67× / 2.70× | 14.02× / 14.13× |
| int-2 | 3.93× / 3.68× | 2.80× / 2.54× | 2.38× / 2.16× | 2.75× / 2.61× | 2.68× / 2.64× | 14.54× / 13.47× |
| int-3 | 3.95× / 4.00× | 2.80× / 2.86× | 2.55× / 2.56× | 2.80× / 2.83× | 2.69× / 2.78× | 14.76× / 15.20× |
| int-4 | 3.33× / 3.26× | 2.09× / 2.10× | 1.98× / 1.99× | 2.16× / 2.14× | 2.07× / 2.09× | 11.07× / 11.39× |
| int-5 | 3.54× / 3.30× | 2.26× / 2.20× | 2.12× / 1.97× | 2.24× / 2.20× | 2.29× / 2.15× | 12.01× / 11.31× |
| int-6 | 3.37× / 3.37× | 2.25× / 2.25× | 2.01× / 2.15× | 2.28× / 2.19× | 2.17× / 2.22× | 11.00× / 11.65× |
| int-7 | 3.31× / 3.45× | 2.34× / 2.39× | 2.41× / 2.43× | 2.39× / 2.32× | 2.35× / 2.33× | 12.49× / 12.26× |
| int-8 | 4.23× / 3.58× | 2.98× / 2.42× | 2.71× / 2.46× | 2.59× / 2.12× | 2.91× / 2.39× | 15.37× / 12.64× |
| int-9 | 3.73× / 3.65× | 2.60× / 2.44× | 2.69× / 2.54× | 2.33× / 2.20× | 2.34× / 2.48× | 13.66× / 12.94× |
| int-10 | 3.89× / 3.67× | 3.01× / 2.55× | 3.13× / 2.10× | 2.49× / 1.90× | 2.66× / 2.53× | 15.34× / 10.77× |
| int-11 | 3.54× / 3.64× | 2.47× / 2.72× | 2.77× / 2.76× | 2.20× / 2.10× | 2.53× / 2.60× | 11.60× / 12.76× |
| int-12 | 3.16× / 3.19× | 2.18× / 2.36× | 2.40× / 2.24× | 2.08× / 2.03× | 2.32× / 2.22× | 12.12× / 10.94× |
| int-13 | 3.37× / 3.29× | 2.48× / 2.42× | 2.69× / 2.66× | 2.12× / 2.04× | 2.37× / 2.29× | 12.55× / 12.41× |
| int-14 | 3.31× / 3.43× | 2.43× / 2.53× | 2.61× / 2.78× | 2.03× / 2.18× | 2.37× / 2.39× | 12.63× / 13.14× |
| int-grouped | 3.39× / 3.36× | 2.40× / 2.47× | 2.37× / 2.47× | 2.18× / 2.21× | 2.21× / 2.26× | 13.09× / 12.50× |
| int-shuffled | 3.75× / 3.56× | 2.55× / 2.60× | 2.33× / 2.31× | 2.64× / 2.52× | 2.68× / 2.55× | 13.26× / 13.00× |
| point-1 | 3.17× / 3.16× | 2.76× / 2.71× | 2.31× / 2.32× | 2.47× / 2.50× | 2.50× / 2.46× | 12.86× / 12.83× |
| point-2 | 3.16× / 3.13× | 2.65× / 2.64× | 2.42× / 2.34× | 2.41× / 2.40× | 2.35× / 2.35× | 12.28× / 12.28× |
| point-3 | 3.17× / 3.11× | 2.60× / 2.66× | 2.29× / 2.30× | 2.37× / 2.37× | 2.35× / 2.32× | 12.28× / 12.25× |
| point-4 | 2.74× / 2.60× | 2.10× / 2.00× | 1.87× / 1.83× | 1.89× / 1.80× | 1.87× / 1.78× | 9.73× / 9.57× |
| point-5 | 2.55× / 2.46× | 1.98× / 1.93× | 1.68× / 1.71× | 1.73× / 1.72× | 1.72× / 1.68× | 9.29× / 9.19× |
| point-6 | 2.45× / 2.33× | 1.89× / 1.84× | 1.87× / 1.74× | 1.64× / 1.66× | 1.66× / 1.61× | 9.23× / 8.66× |
| point-7 | 2.37× / 2.34× | 1.82× / 1.81× | 1.76× / 1.71× | 1.64× / 1.61× | 1.57× / 1.57× | 8.57× / 7.73× |
| point-8 | 2.53× / 2.50× | 1.95× / 1.92× | 1.83× / 1.84× | 1.71× / 1.65× | 1.74× / 1.71× | 9.38× / 9.14× |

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
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers

save_reader() {
  git worktree add --detach "../compact-$1" "$2"
  (cd "../compact-$1" && ./build.sh build //bench:rason_bench)
  cp "../compact-$1/bazel-bin/bench/rason_bench" "build/$1"
}
save_reader base 81bca27
save_reader flat9 c48657a
save_reader inttail 934d5c5
save_reader intblocks d3781b9
save_reader intpoint 9ca9073
save_reader intcall 2b989a3

# File prefix, suite, baseline, candidate, pairs, iterations, first CPU, file suffix
compare_readers() {
  for seed in 42 8259; do
    cpu=$7
    if [ "$seed" = 8259 ]; then cpu=$((cpu + 1)); fi
    python3 bench/counters.py "--$2" --before "build/$3" --candidate "build/$4" \
      --pairs "$5" --iterations "$6" --cpu "$cpu" --seed "$seed" >"build/$1-$8-$seed.csv"
  done
}
compare_readers revisit tails base flat9 6 60 6 tails
compare_readers revisit compact base flat9 6 100 8 compact
for tag in inttail intblocks intpoint intcall; do
  compare_readers "$tag" tails flat9 "$tag" 6 60 6 tails
  compare_readers "$tag" compact flat9 "$tag" 6 100 8 compact
done
for tag in intblocks intpoint intcall; do
  compare_readers "$tag" integers flat9 "$tag" 6 100 10 integers
done
compare_readers intblocks tails base intblocks 6 60 10 previous
compare_readers intblocks tails flat9 intblocks 20 80 2 repeat
compare_readers intblocks compact flat9 intblocks 20 100 4 sweep
compare_readers intblocks integers flat9 intblocks 20 100 14 large

# Use the selected Rason executable for both Direct and Index.
cmp build/intblocks bazel-bin/bench/rason_bench
for seed in 42 8259; do
  cpu=12
  if [ "$seed" = 8259 ]; then cpu=13; fi
  python3 bench/counters.py --rotate --iterations 30 --cpu "$cpu" --seed "$seed" >"build/intblocks-canada-$seed.csv"
  python3 bench/counters.py --rotate --compact --iterations 30 --cpu "$cpu" --seed "$seed" >"build/intblocks-compactpeers-$seed.csv"
done
```

Use available logical CPUs on your machine. The original runs used
concurrent seeds, with some suites overlapping on separate CPUs.
The commands above run sequentially. We selected the saved
`intblocks` executable for peer rotations during a rebuild and
checked its identity against the final build. To try elapsed timing
with the same guard, run the following for each of `intblocks` and
`intpoint`.

```bash
tag=intblocks
python3 bench/scans.py --compact --before build/flat9 --candidate "build/$tag" \
  --cpu 10 --seed 42 --ms 30 --cycles 4 --max-busy 16 --busy-timeout 120 --out "build/$tag-compact-42.json"
python3 bench/scans.py --compact --before build/flat9 --candidate "build/$tag" \
  --cpu 11 --seed 8259 --reverse --ms 30 --cycles 4 --max-busy 16 --busy-timeout 120 --out "build/$tag-compact-8259.json"
```

### Audit the 38 counter files

The commands below check 14,316 rows. They regenerate input and output digests,
check binary identities within each run, and verify row order and
completeness. They require the corpus but no performance counters.

```bash
set -e
for file in bench/results/{revisit,inttail,intblocks,intpoint,intcall}-*.csv; do
  stem=${file%.csv}
  seed=${stem##*-}
  stem=${stem%-*}
  suite=${stem##*-}
  case "$suite" in
    previous) args=(--tails --pairs 6) ;;
    repeat) args=(--tails --pairs 20) ;;
    sweep) args=(--compact --pairs 20) ;;
    large) args=(--integers --pairs 20) ;;
    canada) args=(--rotate) ;;
    compactpeers) args=(--compact --rotate) ;;
    *) args=("--$suite" --pairs 6) ;;
  esac
  python3 bench/counters.py "${args[@]}" --seed "$seed" --audit "$file"
done
```
