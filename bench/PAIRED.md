# Compact decimals in Direct polygon decoding

Each [Canada document](POLYGON.md) has 111,126 coordinates. Of these,
111,080 have a decimal point. The whole part has two digits in 95,139
of those numbers and three in the other 15,941. The most frequent
split in the serde_json file is two whole digits and 15 fractional
digits (86,597 occurrences). In the sonic-rs file it is two and 14
(74,970 occurrences).

We compared six revisions of the [fixed-point reader](../src/number/fixed.rt)
against `7f5f6d6` from the [previous study](WINDOWS.md). Each run
decodes the complete document into a flat vector of binary64
coordinates. This measures typed decoding, including allocation and
JSON structure. It does not measure DOM construction or serialization.

**Result.** We kept the fifth version (`single`). On the two real
documents it executed **11.4–11.8% fewer instructions**. In the longer
confirmation runs it used **1.3–3.2% fewer CPU cycles**, winning 63 of
80 pairs. The shared host was too busy for guarded elapsed-time
measurements. These results support a reduction in CPU work on this
workload. They do not establish a throughput ratio.

## Which changes helped?

The first version validated two consecutive groups before advancing.
It saved instructions on Canada, but penalized short fractions. The
second tried parsing two or three digits before the integer
loop. Its length test split the eight-place fixture by sign and
whole part length. That fixture cost 44–46% more cycles. Sharing the first
integer steps removed most of that loss, but converting a lone digit
with a variable-width vector reduction was still expensive.

| [Raw data](results/) prefix | Commit | Change from the preceding variant |
|---|---|---|
| paired | `055d810` | Validate 9–16 fractional digits as two groups after the integer loop |
| heads | `fdde646` | Try a separate short whole part before that loop |
| unroll | `cffed72` | Share the first three whole digits and handle 1–16 places after the loop |
| point | `54cc2b0` | Dispatch at the point before the loop for 2–16 places |
| single | `8b912e9` | Pass constant widths at 1 and 9 places and check the final digit at 17 |
| last | `60f4ccd` | Append one scalar digit after zero, one or two full groups |

Each column here compares one version with `7f5f6d6`. The table
shows the percentage change in median user-space CPU cycles for
seed 42 / seed 8259. Negative numbers favor the candidate. Each
seed has six alternating pairs with 60 measured iterations per
process. The short fixed input has six decimal places. The long
input appends 32 zeros. Both have the same numeric values as the
exponent control.

| Input | paired | heads | unroll | point | single | last |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | -15.0% / -1.1% | -11.7% / -4.8% | -0.7% / -7.0% | +1.0% / -5.6% | -2.6% / -1.0% | -0.8% / -1.7% |
| sonic-canada | -1.2% / +0.2% | -2.0% / -2.2% | -1.0% / +4.3% | -5.0% / -10.3% | -2.8% / -3.0% | -1.8% / -2.1% |
| integer | +4.9% / +0.7% | +29.8% / +16.9% | -2.3% / +0.2% | -0.7% / -1.4% | +0.1% / +1.9% | +3.2% / +2.6% |
| fixed | +2.7% / +6.5% | +18.1% / +6.9% | +0.1% / +3.6% | -6.7% / -3.9% | -8.8% / -5.6% | +2.8% / +0.6% |
| exponent | -9.1% / +6.6% | +6.0% / +5.4% | +3.9% / +1.1% | +6.7% / +10.0% | +0.3% / -1.9% | +2.9% / +3.0% |
| long | -3.5% / -8.1% | -14.1% / -9.3% | -3.9% / -3.1% | +4.3% / -12.5% | -2.2% / -2.5% | +1.9% / -0.3% |
| width-1 | +8.3% / +29.9% | +6.3% / -1.8% | +26.1% / +24.3% | +13.5% / +18.0% | +6.6% / +8.1% | +4.7% / +0.8% |
| width-8 | +11.3% / +7.0% | +44.1% / +45.8% | -1.8% / +0.7% | -6.0% / +0.1% | +0.1% / -6.1% | -1.1% / -3.4% |
| width-9 | +1.5% / +23.5% | +13.8% / +0.3% | +18.7% / +16.6% | +16.1% / +13.0% | +13.2% / +10.4% | +3.8% / +5.8% |
| width-14 | -10.3% / -15.2% | -8.8% / -1.4% | -0.9% / -0.1% | +3.0% / +2.5% | +1.0% / -3.9% | -0.8% / -2.5% |
| width-15 | -1.6% / -2.0% | -10.4% / +5.5% | +1.0% / +0.8% | -2.2% / -4.6% | -5.9% / -2.6% | +1.2% / -0.0% |
| width-17 | +23.3% / +12.1% | +22.9% / +33.2% | +15.2% / +11.0% | +12.5% / +17.2% | -1.1% / -2.9% | -2.5% / +1.5% |
| mixed | -3.5% / +0.8% | +9.6% / +2.8% | +2.0% / +0.8% | -2.3% / -4.3% | +0.4% / +0.9% | +1.8% / +2.5% |
| mixed-all | +3.5% / +0.8% | +12.6% / +8.9% | +1.8% / +0.4% | -3.7% / -5.7% | -6.4% / -3.3% | +1.8% / -2.2% |

## Confirmation on both Canada documents

We repeated the six controls using 20 pairs per seed and 80
iterations per process on different logical CPUs. Each row
reports the percentage change in medians, followed by the number
of pairs with fewer cycles across both seeds.

### `single`

| Input | Instructions | Cycles | Fewer cycles |
|---|---:|---:|---:|
| serde-canada | -11.8% / -11.8% | -1.8% / -1.3% | 30/40 |
| sonic-canada | -11.4% / -11.4% | -3.2% / -1.9% | 33/40 |
| integer | +3.6% / +3.6% | -0.3% / +0.6% | 18/40 |
| fixed | -5.9% / -5.9% | -5.0% / -4.9% | 38/40 |
| exponent | +0.5% / +0.5% | -1.0% / +0.0% | 23/40 |
| long | +0.8% / +0.8% | -3.5% / -3.7% | 36/40 |

### `last`

| Input | Instructions | Cycles | Fewer cycles |
|---|---:|---:|---:|
| serde-canada | -10.6% / -10.6% | -2.6% / -2.3% | 30/40 |
| sonic-canada | -10.3% / -10.3% | -2.6% / -1.9% | 33/40 |
| integer | +3.6% / +3.6% | +4.7% / +3.5% | 5/40 |
| fixed | -4.9% / -4.9% | -2.6% / -1.5% | 29/40 |
| exponent | +0.5% / +0.5% | +2.3% / +2.3% | 5/40 |
| long | +0.8% / +0.8% | -0.7% / -1.2% | 18/40 |

To check for an order effect, the next table reports the median of
individual cycle changes within pairs for the final reader, split by
which executable ran first. Counts in parentheses give the pairs
with fewer cycles. Each column pools the two CPUs.

| Input | Baseline first | Candidate first |
|---|---:|---:|
| serde-canada | -1.8% (16/20) | -1.5% (14/20) |
| sonic-canada | -1.9% (16/20) | -3.8% (17/20) |
| integer | +0.7% (8/20) | +0.1% (10/20) |
| fixed | -5.1% (20/20) | -4.2% (18/20) |
| exponent | -0.2% (11/20) | -1.1% (12/20) |
| long | -3.0% (17/20) | -4.2% (19/20) |

## Direct comparison of the two finalists

The two confirmation runs happened at different times. To isolate
the effect of the scalar final digit, we also ran `last` directly
against `single` in six alternating pairs per seed on two other
logical CPUs. The [duel files](results/) use `before` for `single`
and `rason` for `last`. Here negative changes favor `last`.

The Canada results split by CPU. The scalar finish won all 12
pairs at nine places but lost all 12 on integers. It won only
12 of 84 pairs at widths 2–8. With equal weight for each width
from 1 to 17, the geometric mean of the per-width median cycle
ratios was 1.0154 and 1.0150. We retained `single` for its broader
gains and documented its higher cost at widths 1 and 9.

| Input | Instructions | Cycles | Fewer cycles |
|---|---:|---:|---:|
| serde-canada | +1.3% / +1.3% | +2.7% / -2.5% | 4/12 |
| sonic-canada | +1.3% / +1.3% | -1.1% / +0.4% | 7/12 |
| integer | +0.0% / +0.0% | +2.7% / +4.8% | 0/12 |
| fixed | +1.0% / +1.0% | +7.7% / -0.6% | 3/12 |
| exponent | +0.0% / +0.0% | +0.9% / +3.3% | 2/12 |
| long | +0.0% / +0.0% | +1.7% / +2.0% | 2/12 |
| width-1 | -9.8% / -9.8% | -0.1% / -4.3% | 9/12 |
| width-8 | +1.0% / +1.0% | +4.0% / +5.9% | 1/12 |
| width-9 | -6.8% / -6.8% | -4.0% / -7.2% | 12/12 |
| width-14 | +1.3% / +1.3% | +0.3% / +3.2% | 5/12 |
| width-15 | +1.3% / +1.3% | +2.5% / +2.0% | 5/12 |
| width-17 | +0.4% / +0.4% | +4.0% / +2.8% | 3/12 |
| mixed | -0.1% / -0.0% | +3.2% / +4.4% | 2/12 |
| mixed-all | +0.1% / +0.1% | +0.2% / -1.5% | 7/12 |

## Fractional widths and longer inputs

Each width fixture contains 16,384 components. Whole parts range
from −90 to 90. The signs, digits and positions stay fixed as the
number of fractional digits changes. The mixed fixture chooses
from 7, 8, 9, 12, 15, 16 and 17 places. Mixed-all samples every
width from 1 to 17. These results are for the final reader.

| Input | Instructions | Cycles | Fewer cycles |
|---|---:|---:|---:|
| width-1 | +10.8% / +10.8% | +6.6% / +8.1% | 0/12 |
| width-2 | -5.9% / -5.9% | -3.3% / -6.1% | 10/12 |
| width-3 | -5.9% / -5.9% | -6.4% / -2.3% | 9/12 |
| width-4 | -5.9% / -5.9% | -5.0% / -3.8% | 10/12 |
| width-5 | -5.9% / -5.9% | -6.9% / -3.7% | 12/12 |
| width-6 | -5.9% / -5.9% | -4.3% / -6.8% | 10/12 |
| width-7 | -5.9% / -5.9% | -5.2% / -6.2% | 12/12 |
| width-8 | -5.9% / -5.9% | +0.1% / -6.1% | 10/12 |
| width-9 | +3.3% / +3.3% | +13.2% / +10.4% | 0/12 |
| width-10 | -11.3% / -11.3% | -4.2% / -1.2% | 8/12 |
| width-11 | -11.3% / -11.3% | -0.4% / +1.7% | 6/12 |
| width-12 | -11.3% / -11.3% | -2.8% / -1.6% | 9/12 |
| width-13 | -11.3% / -11.3% | -2.8% / -4.4% | 10/12 |
| width-14 | -11.3% / -11.3% | +1.0% / -3.9% | 8/12 |
| width-15 | -11.3% / -11.3% | -5.9% / -2.6% | 10/12 |
| width-16 | -11.3% / -11.3% | -1.4% / -5.1% | 8/12 |
| width-17 | -15.5% / -15.5% | -1.1% / -2.9% | 8/12 |
| mixed | -8.9% / -8.9% | +0.4% / +0.9% | 7/12 |
| mixed-all | -7.9% / -8.0% | -6.4% / -3.3% | 10/12 |

The [scale fixtures](SCALE.md) vary the position of the point
in a longer coefficient. Each document has 8,192 components.
Here are the short whole parts, mixed positions and selected
controls from the previous study. The CSV files include every split.

| Input | Instructions | Cycles | Fewer cycles |
|---|---:|---:|---:|
| whole-1 | +9.7% / +9.7% | +9.4% / +3.2% | 0/12 |
| whole-2 | -15.5% / -15.5% | -5.3% / +0.3% | 9/12 |
| whole-3 | -14.9% / -14.9% | -3.5% / -5.7% | 11/12 |
| whole-4 | +3.4% / +3.4% | +0.1% / +3.2% | 5/12 |
| whole-8 | +3.4% / +3.4% | -2.1% / +3.0% | 3/12 |
| whole-10 | +3.5% / +3.5% | -0.1% / +2.0% | 4/12 |
| whole-18 | +3.0% / +3.0% | -5.2% / -7.0% | 10/12 |
| whole-mixed | +1.7% / +1.6% | +2.5% / +1.6% | 5/12 |
| digits20-11-alternating | +0.8% / +0.9% | -1.2% / -6.9% | 10/12 |
| digits20-18-alternating | +1.0% / +1.0% | -5.8% / -3.4% | 11/12 |
| digits20-mixed-positive | +0.8% / +0.8% | -5.1% / -3.9% | 10/12 |
| digits20-mixed-negative | +0.8% / +0.8% | +6.0% / +0.5% | 6/12 |
| digits20-mixed-alternating | +0.8% / +0.8% | +4.0% / -2.1% | 7/12 |

**Remaining regressions.** Compared with `7f5f6d6`, `single` used
6.6–8.1% more cycles at one decimal place and 10.4–13.2% more
at nine places. It lost every pair on those inputs and on the
19-digit coefficient split after its first digit. Results on mixed
widths depend on the distribution. Sampling all widths saved
3.3–6.4% of cycles. The smaller set of seven widths cost 0.4–0.9%
more. The 19-digit mixed split also cost 1.6–2.5% more.

## Seven readers on identical input

Each entry divides the named reader's median CPU cycles by
Direct's median on the same document. All seven readers rotated
through every position once per seed, with 20 iterations per
process. Each had to match the expected binary64 output. These
ratios reflect the full drivers and include earlier optimizations.

### `single` on Canada

| Input | Rason index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.69× / 2.56× | 3.25× / 3.17× | 2.41× / 2.37× | 2.14× / 2.10× | 2.17× / 2.12× | 12.19× / 11.75× |
| sonic-canada | 2.62× / 2.50× | 2.46× / 2.38× | 2.30× / 2.19× | 2.14× / 2.06× | 2.07× / 2.01× | 11.89× / 11.31× |

### `last` on Canada

| Input | Rason index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.48× / 2.43× | 3.29× / 3.26× | 2.44× / 2.38× | 2.16× / 2.13× | 2.20× / 2.13× | 12.23× / 12.10× |
| sonic-canada | 2.29× / 2.29× | 2.33× / 2.32× | 2.15× / 2.15× | 2.02× / 2.00× | 1.96× / 1.94× | 11.42× / 11.33× |

For the retained reader, the serde_json driver used 2.38–3.25×
as many cycles and the Go driver used 11.31–12.19× as many.
The fastest non-Rason driver depended on the file. On serde-canada
it was sonic-rs, and on sonic-canada it was simd-json. This
comparison cannot support a claim of 10× over serde_json.

## Implementation and checks

The [number reader](../src/number/fixed.rt) checks the sign and
first digit as before. With a full 32-byte lookahead and a nonzero
first digit, it reads up to two more integer digits without overflow
checks. If it sees a point, there is enough space to load both
eight-byte blocks. Only active lanes may contribute. An invalid
digit defers to the general number reader. Exponents also take the
general path.

One group suffices through eight places. The [composition proof](../proofs/Tail.antt)
covers two groups through 16 places. Three whole digits plus 16 fractional
digits always fit in `u64`. At widths 1 and 9 the
retained reader passes a constant width to the inlined reduction.
At 17 it consumes two full groups and checks the coefficient is
below `10^18` before appending a scalar digit.
The [proof boundary](../CONFORMANCE.md#proof-boundary) still excludes
end-to-end binary64 equivalence.

The [native tests](../src/number/fixed.rt) substitute all 256 byte
values at 17 positions across 17 widths and five whole parts
(369,920 cases). They check the coefficient, scale and cursor on
valid input, including substitutions outside the active digits.
Malformed input must defer or stop before the offending byte.
The 20-digit case tested here defers. The [public decoder tests](../src/typed_tests.rt)
vary padding across the 32-byte threshold, check signed zero and
binary64 bits, and distinguish valid exponents from invalid suffixes.

The [integer oracle](check_floats.py) checks both Rason readers on
every whole part from 0 through 999 at each width from 1 through
17 with fractional digits of all zeros, threes or nines. Both signs
give 102,000 components. The [test for the generator](test_polygon.py)
checks every spelling and expected bit pattern independently. The
seven-reader stress run also checks 606,208 components in the scale
suite, 147,456 in the integer suite and 201,224 in the suffix suite.

## How to reproduce

The shared Linux machine used a Ryzen AI MAX+ 395 and Rattle
`3237c1496`. See the [driver notes](POLYGON.md#what-each-driver-does)
and [build instructions](POLYGON.md#reproduce). The peer versions
were serde_json 1.0.157 with `float_roundtrip`, simdjson 5.2.0
On-Demand, sonic-rs 0.5.12, simd-json 0.19.0 and Go 1.27.3.

Linux perf counts user-space instructions, branches, branch misses
and CPU cycles including startup and one warmup. Within a fixture,
runs alternate which revision goes first. We ran the two seeds
concurrently on different logical CPUs. The CPU IDs below match
the measurements. The commands run sequentially for convenience.
The real inputs are the same across seeds. Generated inputs vary.

Build the reader at each commit from the table and set `tag` to
its prefix. Keep the baseline executable in a separate worktree.

```bash
set -e
git worktree add --detach ../rason-before 7f5f6d6
(cd ../rason-before && ./build.sh build //bench:rason_bench)
base=../rason-before/bazel-bin/bench/rason_bench
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers
tag=single
for seed in 42 8259; do
  count=13 control=8 peer=11
  if [ "$seed" = 8259 ]; then count=12 control=9 peer=10; fi
  python3 bench/counters.py --tails --before "$base" --pairs 6 --iterations 60 --cpu "$count" --seed "$seed" >"build/$tag-tails-$seed.csv"
  if [ "$tag" = single ] || [ "$tag" = last ]; then
    python3 bench/counters.py --scale --before "$base" --pairs 6 --iterations 60 --cpu "$count" --seed "$seed" >"build/$tag-scale-$seed.csv"
    python3 bench/counters.py --floats --before "$base" --pairs 20 --iterations 80 --cpu "$control" --seed "$seed" >"build/$tag-controls-$seed.csv"
    python3 bench/counters.py --rotate --iterations 20 --cpu "$peer" --seed "$seed" >"build/$tag-canada-$seed.csv"
  fi
done
```

For the direct comparison, build `8b912e9` in another worktree and
set `single` to its benchmark executable. Run the following on
`60f4ccd`, with the executable from `single` as the baseline.

```bash
python3 bench/counters.py --tails --before "$single" --pairs 6 --iterations 60 --cpu 6 --seed 42 >build/duel-tails-42.csv
python3 bench/counters.py --tails --before "$single" --pairs 6 --iterations 60 --cpu 7 --seed 8259 >build/duel-tails-8259.csv
```

With the [corpus](POLYGON.md#reproduce) available locally,
audit the order, run counts, identities and expected output of every
archived comparison without rebuilding the drivers.

```bash
set -e
for seed in 42 8259; do
  for tag in paired heads unroll point single last duel; do
    python3 bench/counters.py --tails --seed "$seed" --pairs 6 --audit "bench/results/$tag-tails-$seed.csv"
  done
  for tag in single last; do
    python3 bench/counters.py --scale --seed "$seed" --pairs 6 --audit "bench/results/$tag-scale-$seed.csv"
    python3 bench/counters.py --floats --seed "$seed" --pairs 20 --audit "bench/results/$tag-controls-$seed.csv"
    python3 bench/counters.py --rotate --seed "$seed" --audit "bench/results/$tag-canada-$seed.csv"
  done
done
```

### Clock measurements

Both guarded timing attempts, on `single` and `last`, timed out
after 120 seconds on the first seed. No elapsed-time results were retained. The host
was shared, and the confirmation, rotation and width runs overlapped
on distinct logical CPUs. The guard can be retried on an idle host.

```bash
python3 bench/scans.py --floats --before "$base" --cycles 4 --ms 30 --cpu 3 --seed 42 --max-busy 16 --busy-timeout 120 --out build/timing-42.json
python3 bench/scans.py --floats --before "$base" --cycles 4 --ms 30 --cpu 5 --seed 8259 --reverse --max-busy 16 --busy-timeout 120 --out build/timing-8259.json
```
