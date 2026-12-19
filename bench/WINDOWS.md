# Reading long decimals with fewer multiplications

The [previous reader](WHOLE.md) handled a point after 19 digits
efficiently, but the adjacent split at 18 digits cost 2.4–8.5% more
cycles than its predecessor. Its long decimal control also lost all
12 comparisons. This study starts at that reader (`9dbeb8d`) and
measures [Direct polygon decoding](POLYGON.md). Each driver parses
a whole JSON document and collects coordinates into a vector of
binary64 values.

**Final result.** Compared with `9dbeb8d`, the new reader used
**32.4–34.8% fewer CPU cycles** for 18 integer digits followed by
two fractional digits, and **5.1–11.7% fewer** for 20 digits at
random splits. Neither Canada file showed a consistent improvement.
The [guarded timers](#correctness-and-reproduction) timed out on
a busy machine. All measurements below are hardware counts.

## Two changes to number conversion

**Integer digits.** For extended decimals the [reader](../src/number/fixed.rt)
validates a nonzero head before using up to two eight-digit SIMD groups.
The [group proof](../proofs/Eight.antt) establishes the coefficient
and number grammar state after each complete group. If the next
group contains a point or another non-digit, the scalar reader
resumes at the first byte of that group. The parser still checks
overflow near the unsigned limit. A leading zero never enters this
path.

**Discarded fractional digits.** If a retained coefficient is
`a`, the full coefficient lies in `[a, a + 1)` at
that decimal scale. With at most four normalization shifts this
interval is at most 16 units wide. The old reader converted both
endpoints independently and accepted a result when their bits agreed.

The new reader can usually certify the entire interval with one
reciprocal multiplication. Let `h` be the high word of the product
at the lower endpoint. Truncating the reciprocal and taking the high
word costs less than two units. The scaled value lies strictly
between `h` and `h + 18`. At a spacing of 1,024 or 2,048, only
the next 17 integers could be interior midpoints. A midpoint
at either endpoint of the open interval is harmless. If the test
cannot decide, the original endpoint check remains available,
followed by the general decimal reader. All suffix digits must still
be validated, and exponents use the general reader.

The [arithmetic proofs](../proofs/Fixed.antt) check the reciprocal
bounds and both rounding windows. Computing the upper bound in
natural numbers allows it to cross the 64-bit boundary. As in
[earlier work](../CONFORMANCE.md#proof-boundary), final bit assembly,
sign application and end-to-end equivalence rely on tests.

## Isolating the changes

All five binaries were measured directly against the same baseline.
Each table entry gives the percentage change in median user-space CPU
cycles for seed 42 / seed 8259. Negative numbers favor the new reader.
These hardware counters measure CPU work. They do not establish
throughput on a shared host.

| Files in [results](results/) | Code | Change from preceding version |
|---|---|---|
| `groups-*` | `61e78d7` | Try up to two SIMD groups after the first integer digit on long inputs |
| `interval-*` | `f39bed8` | Certify a suffix with one product where possible |
| `second-*` | `b853fa4` | Consume the second digit before trying groups and specialize the ordinary rounding test |
| `outline-*` | `d70be5c` | Move the SIMD group helper out of line |
| `split-*` | `167fe1e` | Keep the compact reader scalar and use inline groups only for extended decimals |

The `whole-N` inputs contain 19 significant digits with the point
after N digits. The `digits20-N` inputs contain 20 significant digits.
Mixed positions are uniform and keep the same coefficients. Each
scale document has 8,192 components. The long control appends 32
zeros to numbers with six fractional places.

| Input | Groups | Interval | Second | Outline | Split |
|---|---:|---:|---:|---:|---:|
| whole-2 | +0.9% / +4.8% | +11.9% / +10.2% | -1.1% / -0.1% | -3.4% / -3.1% | -1.4% / +3.3% |
| whole-3 | +9.9% / +4.2% | +15.8% / +11.3% | +12.1% / +11.8% | +21.4% / +20.0% | -0.5% / +1.9% |
| whole-8 | +3.9% / +4.9% | +7.6% / +8.8% | +8.4% / +7.6% | +12.5% / +14.1% | +5.7% / -0.9% |
| whole-10 | -20.4% / -21.7% | -11.1% / -15.3% | -13.3% / -11.6% | -8.1% / -4.8% | +3.1% / +4.6% |
| whole-18 | -33.1% / -35.6% | -26.4% / -29.9% | -31.1% / -32.9% | -23.9% / -21.0% | -1.4% / -1.8% |
| whole-mixed | +2.8% / -8.3% | +3.4% / +4.3% | +6.5% / +1.7% | +13.7% / +15.0% | +1.8% / +6.1% |
| digits20-11-alternating | -14.3% / -14.9% | -24.0% / -23.7% | -26.0% / -26.6% | -16.1% / -17.1% | -21.6% / -23.9% |
| digits20-18-alternating | -25.7% / -27.3% | -32.4% / -32.4% | -34.1% / -35.0% | -25.3% / -25.1% | -33.8% / -34.8% |
| digits20-mixed-alternating | -1.2% / -3.3% | -8.2% / -12.3% | -12.4% / -11.4% | -2.3% / -2.4% | -5.1% / -5.7% |
| serde-canada | 0.0% / -1.1% | +8.9% / +7.9% | +2.5% / +2.9% | +2.3% / -0.4% | +0.5% / -0.4% |
| sonic-canada | +2.4% / -1.7% | +8.9% / +9.3% | +4.7% / +3.0% | +1.7% / +5.0% | +4.6% / +7.0% |
| integer | +0.5% / -6.0% | -3.7% / -2.8% | +9.4% / +10.2% | +10.1% / +8.8% | -2.0% / +0.9% |
| fixed | -4.0% / -3.7% | +6.4% / +5.9% | +1.6% / +1.1% | -1.2% / +1.5% | -15.7% / +0.8% |
| long | +1.2% / +2.3% | -6.0% / -4.6% | -11.5% / -16.0% | -7.4% / -6.7% | -13.4% / -6.8% |

The first version saved work on long integers, but an unsuccessful
group check cost time when the point came early. The next version
improved extended decimals and made both Canada files slower in all
24 pairs. Separating the ordinary rounding test and consuming the
second digit helped, yet short integer controls still cost 9–10%
more cycles. Moving the group helper out of line made the mixed
19-digit input 13.7–15.0% more expensive.

We kept `167fe1e`. The caller now makes the choice between a compact
and an extended number before entering the inlined digit reader.
Only the extended path tries SIMD groups for the integer part. This
forgoes the earlier improvement for long integer tokens, which
also use the compact reader. The integer and 19-digit decimal
controls have unchanged instruction counts to the displayed
precision. Their cycle counts vary in both directions. On the
mixed 19-digit input the final version used 1.8% and 6.1% more
cycles and won just 2 of 12 pairs.

## Final reader versus 9dbeb8d

The following results show changes in the two medians and count
pairs where the new reader used fewer cycles. The 18+2 split
saved **32.4–34.8% of cycles** and **35.4% of instructions**.
The 11+9 split saved 21.5–23.9% of cycles. Together these two
splits won all 72 pairs. With random point positions, 20-digit
decimals saved 5.1–11.7% of cycles and won 32 of 36 pairs.

| Input | Instructions | Cycles | Fewer cycles |
|---|---:|---:|---:|
| whole-mixed | 0.0% / 0.0% | +1.8% / +6.1% | 2/12 |
| digits20-1-positive | -7.7% / -7.6% | -8.1% / -4.3% | 11/12 |
| digits20-1-negative | -7.7% / -7.6% | -7.8% / -3.1% | 9/12 |
| digits20-1-alternating | -7.7% / -7.6% | -11.9% / +0.5% | 8/12 |
| digits20-4-positive | -3.6% / -3.7% | -2.3% / -3.9% | 11/12 |
| digits20-4-negative | -3.6% / -3.7% | -3.3% / -3.3% | 10/12 |
| digits20-4-alternating | -3.6% / -3.7% | -3.5% / -3.0% | 11/12 |
| digits20-11-positive | -19.3% / -19.4% | -23.3% / -23.4% | 12/12 |
| digits20-11-negative | -19.3% / -19.4% | -23.4% / -21.5% | 12/12 |
| digits20-11-alternating | -19.3% / -19.4% | -21.6% / -23.9% | 12/12 |
| digits20-18-positive | -35.4% / -35.4% | -34.4% / -34.6% | 12/12 |
| digits20-18-negative | -35.4% / -35.4% | -32.4% / -33.1% | 12/12 |
| digits20-18-alternating | -35.4% / -35.4% | -33.8% / -34.8% | 12/12 |
| digits20-19-positive | +0.4% / +0.4% | -1.5% / -0.7% | 8/12 |
| digits20-19-negative | +0.4% / +0.4% | -0.5% / +2.4% | 6/12 |
| digits20-19-alternating | +0.4% / +0.4% | +1.3% / -1.5% | 6/12 |
| digits20-mixed-positive | -13.9% / -14.0% | -11.7% / -9.6% | 12/12 |
| digits20-mixed-negative | -13.9% / -14.0% | -6.3% / -8.0% | 10/12 |
| digits20-mixed-alternating | -13.9% / -14.0% | -5.1% / -5.7% | 10/12 |
| dense-20 | -7.2% / -7.2% | -6.8% / -3.9% | 11/12 |
| dense-51 | -6.7% / -6.8% | -6.4% / -8.5% | 12/12 |
| dense-128 | -6.5% / -6.5% | -5.4% / -5.9% | 12/12 |
| dense-512 | -5.3% / -5.1% | -10.7% / -7.0% | 12/12 |
| dense-2048 | -2.9% / -2.3% | -5.5% / -9.4% | 11/12 |
| signed-19 | 0.0% / 0.0% | +0.8% / +0.3% | 5/12 |
| unsigned-19 | 0.0% / 0.0% | 0.0% / -2.4% | 9/12 |
| digits-20 | 0.0% / 0.0% | -1.3% / +1.7% | 5/12 |

The full [dense suffix sweep](scans.py) covers 17 fractional widths
from 20 through 2,048. The new reader won 196 of 204 pairs, with
a cycle reduction of 3.6–10.7% across all 34 medians. The 19+1
split still uses the [whole-part rule](WHOLE.md) and showed no
consistent change.

### Rechecking the controls

The first six pairs per seed showed a 4.6–7.0% cost on the
sonic-rs Canada file. We repeated the entire control suite
with 20 pairs per seed on two other logical CPUs and increased
the iterations from 60 to 80. Both series are included below.

| Input | Instructions | Cycles | Fewer cycles |
|---|---:|---:|---:|
| serde-canada | 0.0% / 0.0% | +0.5% / -0.4% | 6/12 |
| sonic-canada | 0.0% / 0.0% | +4.6% / +7.0% | 4/12 |
| integer | 0.0% / 0.0% | -2.0% / +0.9% | 7/12 |
| fixed | 0.0% / 0.0% | -15.7% / +0.8% | 7/12 |
| exponent | 0.0% / 0.0% | +4.2% / -0.7% | 4/12 |
| long | -4.2% / -4.2% | -13.4% / -6.8% | 10/12 |
| repeat · serde-canada | 0.0% / 0.0% | +0.9% / -0.2% | 19/40 |
| repeat · sonic-canada | 0.0% / 0.0% | 0.0% / -2.1% | 20/40 |
| repeat · integer | 0.0% / 0.0% | -0.1% / -5.3% | 14/40 |
| repeat · fixed | 0.0% / 0.0% | -0.1% / -0.6% | 19/40 |
| repeat · exponent | 0.0% / 0.0% | -1.2% / +1.0% | 25/40 |
| repeat · long | -4.2% / -4.2% | -4.3% / -2.6% | 30/40 |

In the longer runs, the Canada medians ranged from a 2.1% decrease
to a 0.9% increase. Neither file won more than half of its 40 pairs.
The long control still saved 2.6–4.3% of cycles and won 30 of 40.
Its instruction count fell 4.2% but branch misses rose 10–12%.
Comparing the two benchmark executables with `objdump` showed the
same sequence of 2,984 instruction mnemonics in the polygon driver's
Direct `from_slice` specialization. The extended helper is a separate
function. The control data give no reason to claim a general
speedup for shorter decimals.

## Seven readers

Each entry gives the named reader's median user-space CPU cycles
divided by Direct's at `167fe1e`, for seed 42 / seed 8259. Each of
seven drivers starts once in each position. Indexed is Rason's other
reader. Both Canada documents contain 111,126 coordinates with the
same geometry and different decimal spellings. The generated inputs
exercise the same typed extraction task. These ratios do not apply
to DOM construction, writing JSON or general-purpose parsing.

| Input | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.69× / 2.61× | 3.32× / 3.09× | 2.49× / 2.37× | 2.19× / 2.11× | 2.23× / 2.11× | 12.39× / 11.81× |
| sonic-canada | 2.46× / 2.44× | 2.35× / 2.28× | 2.22× / 2.18× | 2.04× / 2.01× | 1.98× / 1.93× | 11.55× / 11.42× |
| whole-mixed | 1.92× / 1.85× | 2.42× / 2.46× | 2.11× / 1.98× | 3.63× / 3.61× | 2.30× / 2.33× | 8.64× / 8.52× |
| digits20-11-alternating | 1.89× / 1.95× | 4.29× / 4.29× | 4.78× / 4.68× | 3.84× / 3.87× | 3.05× / 2.77× | 9.28× / 7.88× |
| digits20-18-positive | 2.07× / 2.05× | 4.77× / 4.84× | 5.67× / 5.67× | 2.06× / 1.72× | 3.45× / 3.26× | 10.75× / 9.85× |
| digits20-18-negative | 2.02× / 2.04× | 4.82× / 4.75× | 5.68× / 5.22× | 2.03× / 1.93× | 3.59× / 3.48× | 7.79× / 7.42× |
| digits20-18-alternating | 1.72× / 2.05× | 4.33× / 4.81× | 5.16× / 5.53× | 2.02× / 2.03× | 3.40× / 3.67× | 10.23× / 10.78× |
| digits20-mixed-alternating | 1.62× / 1.66× | 3.20× / 3.40× | 3.58× / 3.57× | 3.03× / 2.95× | 2.62× / 2.55× | 7.36× / 7.43× |
| digits20-19-positive | 2.71× / 3.46× | 5.80× / 7.70× | 6.28× / 9.03× | 2.19× / 2.91× | 4.47× / 5.53× | 13.93× / 16.15× |
| digits20-19-negative | 2.82× / 2.66× | 5.73× / 5.93× | 7.76× / 7.20× | 2.18× / 2.19× | 4.68× / 4.52× | 13.55× / 13.06× |
| digits20-19-alternating | 2.76× / 2.93× | 5.80× / 6.27× | 6.28× / 6.81× | 2.19× / 2.24× | 4.30× / 4.83× | 12.72× / 14.26× |

Across both Canada files, serde_json used 2.28–3.32× Direct's
cycles, simdjson 2.18–2.49× and sonic-rs 2.01–2.19×. These
cross-library differences predate the optimization. The comparison
with `9dbeb8d` isolates how much the new code changed Direct.

## Correctness and reproduction

The [native tests](../src/number/fixed.rt) vary every byte at every
lane of both integer groups under both signs (8,192 cases). They
also check all 6,144 combinations of rounding window, spacing and
residue. The [integer oracle](check_floats.py) adds 1,848 signed
examples across normalization boundaries at powers of two from
`2^59` through `2^63`, with one or 33 trailing zeros or nines.
The stress run checks 606,208 components in the scale suite,
147,456 in the integer suite and 201,224 in the dense suffix suite
across all seven readers, plus 177,060 sticky cases on both Rason
paths.

We also tested two deliberate faults locally. Raising the shift
limit from four to five failed the normalization proof. Rejecting
only the next 16 interior positions instead of 17 failed the
wide-window proof. Restoring both guards passed the check.

The shared Linux host used a Ryzen AI MAX+ 395 and Rattle
`3237c1496`. Peer versions were serde_json 1.0.157 with
`float_roundtrip`, simdjson 5.2.0 On-Demand, sonic-rs 0.5.12,
simd-json 0.19.0 and Go 1.27.3. See [setup](POLYGON.md#reproduce)
and [driver details](POLYGON.md#what-each-driver-does).
`perf` counted user-space events, including startup and one warmup.
Each pair alternated execution order. We ran the two seeds
concurrently on different logical CPUs, except for the sequential
20-pair control runs. Other work on the host can
affect cycle counts. Interpret small changes with care.

Build the baseline once and use the matching revision from the
table for each candidate. Set `tag` to its filename prefix. The
following commands use the final reader by default and run the
two seeds sequentially for convenience. Adjust CPU IDs as needed.

```bash
set -e
git worktree add --detach ../rason-before 9dbeb8d
(cd ../rason-before && ./build.sh build //bench:rason_bench)
base=../rason-before/bazel-bin/bench/rason_bench
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers
tag=split
for seed in 42 8259; do
  count=13 peer=11
  if [ "$seed" = 8259 ]; then count=12 peer=10; fi
  case "$tag" in
    groups) suites="floats scale integers" ;;
    interval) suites="floats scale suffixes" ;;
    *) suites="floats scale integers suffixes" ;;
  esac
  for suite in $suites; do
    python3 bench/counters.py "--$suite" --before "$base" --pairs 6 --iterations 60 --cpu "$count" --seed "$seed" >"build/$tag-$suite-$seed.csv"
  done
  if [ "$tag" = split ]; then
    control=8
    if [ "$seed" = 8259 ]; then control=9; fi
    python3 bench/counters.py --floats --before "$base" --pairs 20 --iterations 80 --cpu "$control" --seed "$seed" >"build/split-controls-$seed.csv"
    python3 bench/counters.py --rotate --iterations 20 --cpu "$peer" --seed "$seed" >"build/$tag-canada-$seed.csv"
    python3 bench/counters.py --scale --rotate --iterations 20 --cpu "$peer" --seed "$seed" >"build/$tag-peers-$seed.csv"
  fi
done
```

The guarded timers on `b853fa4` and `167fe1e` both timed out after
120 seconds on the first seed. No partial timings were retained. To repeat on a quiet
host, run the following for both seeds, using CPU 5 and `--reverse`
on the second run.

```bash
python3 bench/scans.py --floats --before "$base" --cycles 4 --ms 30 --cpu 3 --seed 42 --max-busy 16 --busy-timeout 120 --out build/timing-42.json
```

### Audit archived results

Fetch the common corpus, then run these checks from the checkout
containing this report. The audit verifies order, counts, hashes and
expected coordinate output without requiring benchmark binaries.

```bash
set -e
dir=bench/results
for seed in 42 8259; do
  for tag in groups interval second outline split; do
    case "$tag" in
      groups) suites="floats scale integers" ;;
      interval) suites="floats scale suffixes" ;;
      *) suites="floats scale integers suffixes" ;;
    esac
    for suite in $suites; do
      python3 bench/counters.py "--$suite" --pairs 6 --seed "$seed" --audit "$dir/$tag-$suite-$seed.csv"
    done
  done
  python3 bench/counters.py --floats --pairs 20 --seed "$seed" --audit "$dir/split-controls-$seed.csv"
  python3 bench/counters.py --rotate --seed "$seed" --audit "$dir/split-canada-$seed.csv"
  python3 bench/counters.py --scale --rotate --seed "$seed" --audit "$dir/split-peers-$seed.csv"
done
```
