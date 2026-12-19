# When the point follows 19 digits

The [follow-up study](WINDOWS.md) revisits the cost of the adjacent
18+2 split and the long decimal control measured here.

Direct used to fall back to the general decimal parser for
`1000000000000000064.1`. The [previous reader](SCALE.md) retained
19 digits and a point. That left no room for the first fractional
digit. This is the split where sonic-rs previously used fewer cycles.

On generated coordinates with 19 integer digits and one fractional
digit, the [final version](#final-reader-against-the-original-baseline)
saved **72.3–74.1% of CPU cycles** versus the previous reader. On
the two real Canada files the difference stayed within 0.4%. The
[elapsed times](#throughput-against-the-previous-reader) below cover
the first implementation. We measured the final change separately.

| Reader | Revision | Data files in [results](results/) |
|---|---|---|
| Previous | `f8877a6` | Baseline for `whole-*` and `final-*` |
| First | `b5713d4` | `whole-*` and baseline for `cut-sticky-*` |
| Final | `2561612` | `final-*`, `cut-sticky-*`, `cut-peers-*` and `cut-canada-*` |

## What changes the rounded value?

At the start of this range, adjacent binary64 numbers are 128 apart.
The integer `1000000000000000064` is exactly halfway between two of
them. With `.0` the lower neighbor wins by ties-to-even. With `.1`,
or even a single 1 after 2,047 zeros, the upper neighbor wins.
Rounding the integer and then adding a small fraction loses that
distinction.

At `b5713d4` the [reader](https://github.com/relationalproof/rason/blob/b5713d4/src/number/fixed.rt) reduces the integer
part as three digits followed by two eight-digit SIMD groups. It
requires at least one digit after the point, finds the end of the
fraction, and defers exponents. For a nonzero fraction it uses the
odd integer between the same two consecutive even integers. All
rounding midpoints in this range are even. The reader can therefore
reuse integer rounding, including its carry into the next binade.
The sign is applied at the end. This specialization runs only when
at least 32 input bytes are available for lookahead.

The [proofs](../CONFORMANCE.md#proof-boundary) cover the integer
coefficient, digit validation, the zero test, comparisons with
rounding boundaries and the integer significand. The final bits
are checked by tests. There is no end-to-end binary64 equivalence
proof.

## Throughput against the previous reader

We decoded complete [polygon documents](POLYGON.md) into a contiguous
vector of binary64 coordinates. Each entry below gives the ratio of
median throughput at `b5713d4` to that at `f8877a6`, for seeds 42
and 8259 in that order. Wins count paired batches over both seeds.
Each generated scale document contains 8,192 components. The mixed
rows move the point uniformly among 19 positions and keep the same
20-digit coefficients. The fixtures are synthetic.

| Split or control | Direct / previous | Wins |
|---|---:|---:|
| digits20-18-positive | 1.01× / 0.97× | 4/16 |
| digits20-18-negative | 0.98× / 0.98× | 4/16 |
| digits20-18-alternating | 0.98× / 0.98× | 4/16 |
| digits20-19-positive | 3.53× / 3.37× | 16/16 |
| digits20-19-negative | 3.38× / 3.32× | 16/16 |
| digits20-19-alternating | 3.43× / 2.27× | 16/16 |
| digits20-mixed-positive | 1.05× / 1.05× | 15/16 |
| digits20-mixed-negative | 1.06× / 1.02× | 13/16 |
| digits20-mixed-alternating | 1.12× / 1.23× | 16/16 |
| serde-canada | 1.18× / 1.00× | 12/16 |
| sonic-canada | 1.01× / 0.99× | 7/16 |
| integer | 0.79× / 0.99× | 8/16 |
| fixed | 1.06× / 1.02× | 9/16 |
| exponent | 1.00× / 0.95× | 6/16 |
| long | 0.97× / 0.71× | 3/16 |

The specialized split won **48 of 48** timing pairs, the mixed
splits 44 of 48. Across the six specialized cases, instructions fell
71.7–71.9% and cycles fell 67.7–80.4%, with fewer cycles in all 36
pairs. Branch misses rose from roughly 0.02–0.03 to 0.11 per
component. These are separate hardware counter runs.

There is a cost on the neighboring 18-digit split. The long decimal
control also lost 13 of 16 timing pairs. Its instruction count rose
3.0% and cycles rose 2.0% and 4.3%. Wall times varied more than
instruction counts on this shared host. Neither Canada input shows
a repeatable gain. These results do not establish a speedup for DOM
parsing, arbitrary JSON or writing.

## Seven readers

Each cell gives Direct throughput divided by the named driver's
throughput. Higher is better for Direct. Indexed is Rason's other
reader. This is one [complete timing run](results/whole-peers-42.json)
at `b5713d4`, seed 42, CPU 3. It took 68 load retries. The second
run hit the 180-second load timeout. A separate seven-reader Canada
run timed out after 120 seconds. Neither incomplete run contributes
any data here. Canada comparisons above are between Rason revisions.

| Input | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| whole-mixed | 2.57× | 3.14× | 1.02× | 4.68× | 2.60× | 9.66× |
| digits20-19-positive | 2.69× | 6.34× | 5.61× | 2.01× | 4.50× | 11.36× |
| digits20-19-negative | 3.64× | 6.64× | 6.05× | 2.08× | 4.56× | 12.13× |
| digits20-19-alternating | 2.94× | 6.81× | 6.00× | 2.18× | 4.86× | 12.54× |
| digits20-mixed-positive | 1.66× | 3.69× | 2.67× | 3.30× | 2.47× | 7.15× |
| digits20-mixed-negative | 1.69× | 3.79× | 2.72× | 3.29× | 2.50× | 6.83× |
| digits20-mixed-alternating | 1.67× | 3.67× | 2.62× | 3.27× | 2.48× | 6.96× |

On the 19+1 split, Direct beat sonic-rs in all 42 paired batches
across the three sign orders. This single run does not establish a
general advantage of 10× over serde_json.

In the independent hardware counter runs, each cell below is the
other driver's median user-space cycles divided by Direct's. These
ratios measure CPU work and **do not measure elapsed time**.

| Input | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| whole-mixed | 2.38× / 2.14× | 2.92× / 2.90× | 1.97× / 1.91× | 4.30× / 4.37× | 2.46× / 2.39× | 8.48× / 8.33× |
| digits20-mixed-positive | 1.65× / 1.61× | 3.57× / 3.57× | 3.17× / 3.34× | 3.24× / 3.22× | 2.42× / 2.48× | 6.57× / 6.57× |
| digits20-mixed-negative | 1.60× / 1.58× | 3.58× / 3.55× | 3.28× / 3.20× | 3.15× / 3.09× | 2.44× / 2.41× | 6.29× / 6.37× |
| digits20-mixed-alternating | 1.61× / 1.22× | 3.55× / 2.45× | 3.19× / 2.82× | 3.15× / 2.51× | 2.40× / 2.47× | 6.47× / 4.44× |
| digits20-19-positive | 2.74× / 3.05× | 6.37× / 8.45× | 7.14× / 10.32× | 2.37× / 2.09× | 4.42× / 6.25× | 11.47× / 19.43× |
| digits20-19-negative | 2.61× / 4.02× | 6.46× / 8.02× | 7.16× / 10.19× | 2.07× / 3.23× | 4.38× / 4.53× | 10.37× / 10.48× |
| digits20-19-alternating | 2.76× / 2.75× | 6.62× / 6.49× | 6.84× / 6.94× | 2.09× / 2.16× | 4.56× / 4.53× | 11.39× / 11.25× |

## Avoiding the second scan

There are only five binary64 spacings for 19-digit integer parts,
from 128 to 2,048. All their midpoints are multiples of 64. For
any other whole part, adding less than one cannot reach or leave a
midpoint. At `2561612`, a low-six-bit test skips the second scan in
this case. **Every fractional digit is still validated.** Otherwise
we add one to the integer only if the fraction contains a nonzero
digit. The proof checks strict order and equality against *every*
multiple of 64. A long all-zero tail after an actual midpoint still
needs the second scan.

The [sticky fixtures](scans.py) hold signs and integer parts constant
within each triplet. The fractional digits are all zero, start with
a single 1, or end with a single 1. Each width starts with two
midpoint parities, an unsigned midpoint and the largest 19-digit
integer. Both Rason readers and the timing reference matched the
integer oracle on all 177,060 components. The separate bit tests
include 1,170 signed midpoint neighbors through 2,048 places and
47,616 signed cases covering all integer remainders for both parities.

Table entries are the percentage change in median CPU cycles for
seed 42 / seed 8259. Negative values favor the newer revision. Each
column is a separate experiment against the indicated baseline.

| Nonzero position and width | First / previous | Final / first | Final / previous |
|---|---:|---:|---:|
| zero-2 | -74.6% / -74.1% | -8.1% / -11.0% | -73.1% / -72.5% |
| early-2 | -72.1% / -69.3% | -5.2% / -2.1% | -72.9% / -72.1% |
| late-2 | -68.9% / -70.8% | -7.5% / -3.0% | -73.3% / -72.6% |
| zero-12 | -67.9% / -63.3% | -17.7% / -21.7% | -68.1% / -68.0% |
| early-12 | -67.8% / -64.6% | +5.1% / +1.6% | -68.9% / -68.3% |
| late-12 | -61.1% / -46.6% | -16.1% / -17.9% | -68.9% / -69.0% |
| zero-33 | -66.3% / -58.4% | -27.8% / -28.2% | -71.2% / -70.9% |
| early-33 | -71.6% / -69.4% | -1.0% / +1.3% | -71.2% / -71.3% |
| late-33 | -58.2% / -63.1% | -27.2% / -27.5% | -70.4% / -71.0% |
| zero-65 | -53.5% / -54.3% | -43.1% / -41.1% | -74.1% / -71.9% |
| early-65 | -74.6% / -67.0% | -1.4% / +2.9% | -74.0% / -73.1% |
| late-65 | -55.3% / -58.7% | -41.5% / -41.4% | -73.6% / -74.2% |
| zero-256 | -39.6% / -47.4% | -66.0% / -65.5% | -81.0% / -80.4% |
| early-256 | -82.2% / -82.6% | +7.6% / -0.5% | -82.0% / -80.9% |
| late-256 | -44.4% / -43.3% | -67.1% / -66.3% | -81.1% / -80.9% |
| zero-2048 | -34.6% / -28.5% | -82.3% / -81.2% | -88.3% / -86.0% |
| early-2048 | -89.5% / -90.2% | +1.7% / +2.6% | -89.2% / -88.9% |
| late-2048 | -34.9% / -31.4% | -83.3% / -80.8% | -87.2% / -87.9% |

Moving the 1 to the last of 2,048 places exposed the cost of the
second scan. The low-bit test reduced cycles by **80.8–83.3%**
on that input relative to the first version. When the first digit
was already nonzero the earlier code could immediately stop, and
the test cost 1.7–2.6% more cycles at that width.

## Final reader against the original baseline

These are user-space counters for `2561612` against `f8877a6`.
The host was busy during this second series. Treat modest differences
in cycles with care. We did not transfer the first version's wall
times to this binary.

| Input | Instructions | Cycles | Pairs with fewer cycles |
|---|---:|---:|---:|
| digits20-18-positive | +2.1% / +2.1% | +3.5% / +5.0% | 1/12 |
| digits20-18-negative | +2.1% / +2.1% | +8.5% / +3.5% | 0/12 |
| digits20-18-alternating | +2.1% / +2.1% | +2.4% / +2.8% | 1/12 |
| digits20-19-positive | -72.7% / -72.6% | -73.6% / -74.1% | 12/12 |
| digits20-19-negative | -72.8% / -72.8% | -73.8% / -72.8% | 12/12 |
| digits20-19-alternating | -72.7% / -72.7% | -72.7% / -72.3% | 12/12 |
| digits20-mixed-positive | -5.7% / -5.8% | -6.3% / -6.6% | 11/12 |
| digits20-mixed-negative | -5.8% / -5.8% | -5.1% / -6.3% | 12/12 |
| digits20-mixed-alternating | -5.7% / -5.8% | -5.8% / -1.9% | 10/12 |
| serde-canada | +0.0% / +0.0% | +0.2% / +0.3% | 5/12 |
| sonic-canada | +0.0% / +0.0% | -0.4% / +0.3% | 6/12 |
| integer | +0.0% / +0.0% | -0.1% / -0.3% | 6/12 |
| fixed | +0.0% / +0.0% | +2.6% / +1.9% | 2/12 |
| exponent | +0.0% / +0.0% | -2.9% / -2.2% | 12/12 |
| long | +3.0% / +3.0% | +3.6% / +8.1% | 0/12 |

The 19+1 split used **72.3–74.1% fewer cycles** in the six comparisons.
The mixed inputs saved 1.9–6.6%. The adjacent 18+2 split retired 2.1%
more instructions and lost 34 of 36 pairs. The long control (six
fractional places followed by 32 zeros) retired 3.0% more instructions
and lost all 12 pairs. The two Canada controls changed by at most 0.4%
in either direction. Optimizing the dispatch for numbers that never
enter the new path remains useful.

### Final cross-library counters

Each entry is the named reader’s median CPU cycles divided by
Direct’s at `2561612`, for seeds 42 and 8259. The two
Canada files encode the same 111,126 components with different
decimal spellings. Each run rotates seven readers once through all
seven starting positions. The generated rows use the same two seeds
as the first version.

| Input | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.57× / 2.58× | 3.17× / 3.19× | 2.37× / 2.36× | 2.07× / 2.11× | 2.14× / 2.16× | 11.86× / 11.90× |
| sonic-canada | 2.42× / 2.46× | 2.28× / 2.27× | 2.13× / 2.20× | 2.00× / 2.04× | 1.92× / 1.94× | 11.24× / 11.49× |
| whole-mixed | 1.97× / 1.87× | 2.49× / 2.47× | 2.14× / 2.00× | 3.74× / 3.73× | 2.30× / 2.28× | 8.65× / 8.34× |
| digits20-mixed-positive | 1.54× / 1.55× | 3.11× / 3.09× | 3.32× / 3.50× | 2.75× / 2.84× | 2.43× / 2.45× | 6.89× / 6.87× |
| digits20-mixed-negative | 1.54× / 1.56× | 3.15× / 3.12× | 3.37× / 3.41× | 2.78× / 2.77× | 2.46× / 2.39× | 6.84× / 6.69× |
| digits20-mixed-alternating | 1.54× / 1.58× | 3.13× / 3.24× | 3.35× / 3.39× | 2.77× / 2.80× | 2.37× / 2.44× | 6.81× / 7.04× |
| digits20-19-positive | 2.54× / 2.58× | 5.63× / 5.81× | 6.89× / 7.08× | 2.19× / 2.22× | 4.33× / 4.31× | 12.48× / 13.05× |
| digits20-19-negative | 2.69× / 2.63× | 5.97× / 5.75× | 7.45× / 7.21× | 2.16× / 2.16× | 4.38× / 4.32× | 12.54× / 12.29× |
| digits20-19-alternating | 2.72× / 2.66× | 6.11× / 6.05× | 7.23× / 6.96× | 2.26× / 2.25× | 4.45× / 4.38× | 13.12× / 12.80× |

Across the two Canada files, serde_json used 2.27–3.19× the CPU
cycles of Direct. For the alternating 19+1 split it used 6.05–6.11×.
These results do not demonstrate a general tenfold improvement.
The Canada runs also show why the comparison matters. Direct used
fewer cycles than the other drivers, yet the new path made little
difference to Direct on these files.

## Reproduction and audit

The shared Linux host used a Ryzen AI MAX+ 395 and Rattle
`3237c1496`. See [driver details](POLYGON.md#what-each-driver-does)
and [setup](POLYGON.md#reproduce). The peer builds used serde_json
1.0.157 with `float_roundtrip`, sonic-rs 0.5.12, simd-json 0.19.0,
simdjson 5.2.0 On-Demand and Go 1.27.3. On a separate negative-zero
probe sonic-rs returned positive zero. All seven readers agreed
bit-for-bit with the integer oracle on the 606,208 components
of the two scale sweeps, including 49,152 on the 19+1 split.

The [raw data](results/) include binary hashes. The second series
ran both seeds concurrently on distinct CPUs. The loop below runs
them sequentially for convenience. Run from the checkout
containing this report, with the pinned corpus and toolchains in place.
Use the scripts from the same checkout as the reader under test.
Supply available logical CPUs if these IDs differ.

```bash
set -e
for rev in f8877a6 b5713d4; do
  git worktree add --detach "../rason-$rev" "$rev"
  (cd "../rason-$rev" && ./build.sh build //bench:rason_bench)
done
base=../rason-f8877a6/bazel-bin/bench/rason_bench
wide=../rason-b5713d4/bazel-bin/bench/rason_bench
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers
```

To reproduce measurements with the intermediate binary, use the peer
build and benchmark scripts in a worktree at `526489e` (includes the
`--sticky` fixtures and the reader from `b5713d4`). Run
`bench/build-peers.sh` there. Run the following block once per checkout. Set `base` and
`wide` as above.

```bash
set -e
for seed in 42 8259; do
  count=13 peer=11 timer=3
  order=()
  if [ "$seed" = 8259 ]; then
    count=12 peer=10 timer=5
    order=(--reverse)
  fi
  pairs() {
    local tag=$1 before=$2 suite
    shift 2
    for suite in "$@"; do
      python3 bench/counters.py "--$suite" --before "$before" --pairs 6 --iterations 60 --cpu "$count" --seed "$seed" >"build/$tag-$suite-$seed.csv"
    done
  }
  if [ "$(git rev-parse HEAD)" = "$(git rev-parse 526489e)" ]; then
    pairs whole "$base" scale tails integers sticky
    python3 bench/counters.py --scale --rotate --iterations 20 --cpu "$peer" --seed "$seed" >"build/whole-peers-$seed.csv"
    opts=(--cpu "$timer" --seed "$seed" --ms 30 --max-busy 16 --busy-timeout 180 "${order[@]}")
    for suite in scale floats; do
      python3 bench/scans.py "--$suite" --before "$base" --cycles 4 "${opts[@]}" --out "build/whole-$suite-$seed.json"
    done
    python3 bench/peers.py --scale --cycles 2 "${opts[@]}" --out "build/whole-peers-$seed.json"
  else
    pairs cut "$wide" sticky
    pairs final "$base" sticky scale floats
    python3 bench/counters.py --rotate --iterations 20 --cpu "$peer" --seed "$seed" >"build/cut-canada-$seed.csv"
    python3 bench/counters.py --scale --rotate --iterations 20 --cpu "$peer" --seed "$seed" >"build/cut-peers-$seed.csv"
  fi
done
```

Each timed batch targets 30 ms. At most 16 logical CPUs can be
busy on average, and the child must get at least 75% CPU share.
The guard retries based only on host counters. CPU frequency,
contention and other work can still affect results. The two-reader
timings use eight batches per reader and input, reversing initial
order at the second seed. The seven-reader timings use 14 batches
per reader and input. Hardware events span the process in user
space, including startup and one warmup. Each counter comparison
uses six alternating pairs or seven cyclic rotations. CPU counters
can overlap other jobs and are reported separately from timings.

To audit archived results without running the timed binaries, use
the following commands after fetching the common corpus.

```bash
set -e
dir=bench/results
for seed in 42 8259; do
  for tag in whole cut final; do
    case "$tag" in
      whole) suites='scale tails integers sticky' ;;
      cut) suites=sticky ;;
      final) suites='scale floats sticky' ;;
    esac
    for suite in $suites;do
      python3 bench/counters.py "--$suite" --pairs 6 --seed "$seed" --audit "$dir/$tag-$suite-$seed.csv"
    done
  done
  for tag in whole cut; do
    python3 bench/counters.py --scale --rotate --seed "$seed" --audit "$dir/$tag-peers-$seed.csv"
  done
  python3 bench/counters.py --rotate --seed "$seed" --audit "$dir/cut-canada-$seed.csv"
done
for suite in scale floats peers;do
  python3 bench/report.py "$dir"/whole-"$suite"-*.json
done
```
