# Decimal dispatch and SIMD validation

**Rason Direct used 3.0–5.5% fewer user-space cycles on the two
Canada files than the previous integer reader.** It won 35 of 40
pairs on each document. We kept `biased` for that gain and the
performance on fixed fractional widths. It combines signed SIMD
digit checks, joint validation of two groups and a split at nine
decimal places.

There are tradeoffs. One-digit integers took 6.7–6.8% more cycles.
The `mixed` fractional control took 2.9–5.4% more. Host load
prevented reliable elapsed-time measurements. All changes here refer
to hardware counters on one shared machine.

In the [seven-reader rotations](#seven-reader-comparison-for-biased)
on Canada, serde_json used 2.32–3.27× the cycles of Rason Direct
and simdjson used 1.86–2.05×. These measurements do not support
a tenfold advantage over serde_json.

| Selected input | Cycle change at seed 42 | Cycle change at seed 8259 | Pairs won |
|---|---:|---:|---:|
| serde-canada | -4.3% | -3.7% | 35/40 |
| sonic-canada | -3.0% | -5.5% | 35/40 |
| integer | -1.9% | -0.3% | 23/40 |
| width-15 | -3.5% | -1.1% | 32/40 |
| mixed | +2.9% | +5.4% | 15/40 |
| mixed-all | +1.5% | +1.1% | 19/40 |
| int-1 | +6.8% | +6.7% | 1/40 |
| int-shuffled | +3.5% | +3.5% | 10/40 |
| near-53 | +6.1% | +5.8% | 7/40 |
| blend-grouped-16 | -4.8% | -1.9% | 30/40 |
| blend-alternating-16 | -5.6% | -0.6% | 26/40 |
| blend-shuffled-16 | +1.0% | +0.2% | 17/40 |

## What varies

This is typed polygon decoding into binary64 coordinates. Both
Canada documents encode the same geometry. See [the task and the
reader implementations](POLYGON.md#what-each-driver-does) for allocation
and numeric semantics. Results do not cover general JSON parsing,
validation alone or writing.

The new [blend generator](scans.py) samples 4,096 signed coefficients
per seed and takes prefixes of 8, 11, 16 and 18 digits. Each spelling
occurs once as an integer and once with a point after two digits.
Within a width the three documents have the same length, token
multiset and order within each kind. The grouped document puts all
integers first. The alternating document puts one of each kind in
each point. The shuffled document permutes just the sequence of kinds,
using the same permutation at every width. These are synthetic
controls. Their coordinate values can lie outside geographic bounds.

[Tests](test_scans.py) check spellings and ordering. The [stress
checker](check_floats.py) compares all seven drivers and the timing
reference with integer rounding for 196,608 components across seeds
42 and 8259. The [native tests](../src/number/fixed.rt) cover single
byte substitutions and simultaneous errors in both eight-byte groups.

## Experiments

The six candidate builds use normal Rattle proof checking. The tags
below are filenames for archived measurements. Each revision can
be rebuilt from the commit in the reproduction commands.

- `longfirst` tests for 10–16 fractional digits before individual
  widths. This changes the order of decisions for short fractions.
- `pairmask` keeps the original order and combines two SIMD masks
  with a lane-wise OR. A single test rejects either group. The
  [proof](../proofs/Tail.antt) derives both
  individual checks from the combined one.
- `masktree` adds a split at nine places. The longer side tests
  for up to 16 places and handles a seventeenth digit separately.
  The shorter side handles widths one and nine with a scalar last
  digit. All other short widths need just one group.
- `biased` starts from `masktree` and adds 80 to each input byte
  modulo 256. A signed comparison now accepts only −128 through
  −119 in active lanes, exactly ASCII digits. Inactive limits are
  127 so the entire byte range passes. The weights on these lanes
  are zero. The proof separates digit validity from the coefficient
  identity for a full eight-byte group.
- `splittree` uses the same split at nine with the original
  unsigned comparison and separate checks. A failed integer probe
  can return before weighted arithmetic.
- `signedtree` adds signed validation to `splittree` and retains
  the separate checks.

Each row compares a revision to the [integer reader](INTGROUPS.md)
at `da18829`. The initial runs used six alternating pairs per seed.
Cells show the percentage change in median user-space cycles for
seed 42 / 8259. Negative values favor the candidate. A pair is a win
when the candidate uses fewer cycles. The two seeds use separate
logical CPUs. They repeat the same real documents and generate
different synthetic inputs. Branches and instructions are available
in the [raw files](results/).

| Input | longfirst | pairmask | masktree | biased | splittree | signedtree |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | -14.3% / -0.2% | -3.0% / +1.5% | -4.2% / -0.5% | -1.8% / -5.4% | -0.5% / +9.5% | +0.4% / -3.0% |
| sonic-canada | -5.8% / +8.9% | -3.6% / +5.2% | -3.9% / -5.9% | -6.9% / -5.3% | +8.1% / +1.7% | -10.6% / -3.4% |
| integer | +6.2% / +4.6% | +11.3% / +4.7% | +5.2% / +3.6% | +0.0% / -0.6% | -8.9% / -10.1% | +2.0% / +3.2% |
| mixed | -1.1% / +13.5% | -1.0% / -10.8% | +10.1% / +0.8% | +2.9% / +3.1% | +12.5% / +14.9% | +5.3% / +7.6% |
| mixed-all | +9.0% / +3.5% | -3.8% / -1.8% | -1.4% / -5.9% | +3.5% / -0.8% | +2.6% / +8.2% | -4.3% / +7.0% |
| int-1 | +14.1% / +15.9% | +2.3% / +1.9% | +10.9% / +12.5% | +7.1% / +6.3% | +16.3% / +2.5% | +10.3% / +10.2% |
| point-4 | +4.8% / +16.5% | +18.1% / +5.7% | +6.1% / +6.5% | +3.9% / +0.0% | +6.9% / +4.0% | +1.5% / -0.0% |
| near-53 | +8.3% / +6.9% | +3.8% / +4.9% | +8.6% / +8.2% | +6.0% / +7.0% | +3.4% / -3.7% | +2.6% / +2.1% |
| blend-shuffled-18 | +4.6% / +2.1% | -3.1% / -2.9% | +2.3% / +1.2% | +0.6% / -2.2% | +3.7% / +3.0% | +2.3% / +2.2% |

## Confirmation

The longer runs used 20 pairs per seed. Changes below divide each
candidate median by the corresponding baseline median before
subtracting one. Wins pool both seeds. On a busy shared machine,
cycle changes can include scheduling and sibling-core effects.
Treat small or inconsistent changes as inconclusive.

On the two real documents, `biased` cut instructions by 5.2% and
4.7% and branches by 10.9% and 9.5%. It won 17 of 20 pairs when
the baseline ran first and 18 of 20 in the reverse order on each.
The direct comparison to `c48657a` puts the earlier regression in
perspective. Canada results ranged from −1.2% to +2.1% against that
older reader. The integer control still took 26.2% fewer cycles on
both seeds and won all 12 pairs.

The split has a cost when token widths vary. Although `biased`
used fewer cycles in both runs at each fixed width from 2 to 17,
`mixed` lost 25 of 40 pairs. For 16-digit coefficients the grouped
and alternating blends won 30 and 26 pairs. Shuffling the same
spellings won just 17. This is why a fixed-width result alone
does not predict mixed-input performance.

Integers near 2⁵³ still took 5.8–6.1% more cycles. The one-digit
integer control lost 39 of 40 pairs with essentially unchanged
instruction counts. For points after four through seven digits,
the integer probe computes a weighted sum even on a rejected
block. These probes retired 4.3–4.9% more instructions. The
separate-check alternative did not consistently improve the two
real documents or shuffled long coefficients.

<details>
<summary>Full results for <code>masktree</code> against both baselines</summary>

### masktree against da18829

| Input | Instructions | Cycles | Pairs won |
|---|---:|---:|---:|
| serde-canada | -3.9% / -3.9% | -3.9% / -4.0% | 34/40 |
| sonic-canada | -3.4% / -3.4% | -4.6% / -4.1% | 31/40 |
| integer | -0.0% / -0.0% | +3.8% / +5.0% | 12/40 |
| fixed | +2.7% / +2.7% | +0.1% / -0.2% | 20/40 |
| exponent | -0.0% / -0.0% | -1.7% / -1.8% | 32/40 |
| long | +0.2% / +0.2% | +1.0% / +3.5% | 10/40 |
| width-1 | +2.7% / +2.7% | +0.0% / +0.1% | 23/40 |
| width-2 | +2.7% / +2.7% | -0.4% / -0.7% | 22/40 |
| width-3 | +2.7% / +2.7% | +0.5% / -0.0% | 20/40 |
| width-4 | +2.7% / +2.7% | +0.1% / +1.3% | 18/40 |
| width-5 | +2.7% / +2.7% | -0.5% / -0.3% | 20/40 |
| width-6 | +2.7% / +2.7% | +1.2% / +1.0% | 14/40 |
| width-7 | +2.7% / +2.7% | +1.5% / -2.0% | 16/40 |
| width-8 | +2.7% / +2.7% | -1.0% / -0.4% | 18/40 |
| width-9 | +0.0% / +0.0% | -1.3% / -1.8% | 32/40 |
| width-10 | -4.0% / -4.0% | -2.4% / -2.9% | 32/40 |
| width-11 | -4.0% / -4.0% | -1.0% / -4.2% | 28/40 |
| width-12 | -4.0% / -4.0% | -2.0% / -1.6% | 29/40 |
| width-13 | -4.0% / -4.0% | -2.5% / -3.2% | 26/40 |
| width-14 | -4.0% / -4.0% | -5.1% / -2.5% | 28/40 |
| width-15 | -4.0% / -4.0% | -3.6% / -2.8% | 30/40 |
| width-16 | -4.0% / -4.0% | -1.4% / -1.4% | 27/40 |
| width-17 | -3.8% / -3.8% | -0.0% / -0.5% | 18/40 |
| mixed | -1.8% / -1.8% | +7.6% / +4.6% | 4/40 |
| mixed-all | -0.9% / -1.0% | +0.9% / -0.3% | 20/40 |
| int-1 | +0.0% / -0.0% | +8.7% / +9.4% | 0/40 |
| int-2 | -0.0% / -0.0% | +6.8% / +7.1% | 3/40 |
| int-3 | -0.0% / -0.0% | +5.4% / +7.5% | 2/40 |
| int-4 | -0.0% / -0.0% | +3.4% / +4.2% | 5/40 |
| int-5 | -0.0% / -0.0% | +1.5% / +0.8% | 9/40 |
| int-6 | -0.0% / -0.0% | +2.3% / +3.6% | 16/40 |
| int-7 | -0.0% / -0.0% | +1.7% / +2.6% | 11/40 |
| int-8 | -0.0% / -0.0% | +5.0% / +2.0% | 12/40 |
| int-9 | -0.0% / -0.0% | +1.7% / +1.9% | 10/40 |
| int-10 | -0.0% / -0.0% | +1.5% / +0.4% | 14/40 |
| int-11 | -0.0% / -0.0% | +2.1% / +1.1% | 14/40 |
| int-12 | -0.0% / -0.0% | +2.6% / +1.3% | 11/40 |
| int-13 | +0.0% / +0.0% | +1.9% / -0.2% | 17/40 |
| int-14 | -0.0% / -0.0% | -0.5% / +1.3% | 17/40 |
| int-grouped | -0.0% / -0.0% | +1.9% / +1.9% | 5/40 |
| int-shuffled | -0.0% / -0.0% | +5.5% / +4.2% | 4/40 |
| point-1 | +2.9% / +2.9% | -0.8% / -2.3% | 31/40 |
| point-2 | +2.7% / +2.7% | +1.0% / +1.7% | 17/40 |
| point-3 | +2.7% / +2.7% | +0.1% / -1.3% | 22/40 |
| point-4 | +6.4% / +6.4% | +6.3% / +6.2% | 1/40 |
| point-5 | +6.1% / +6.1% | +7.6% / +5.5% | 1/40 |
| point-6 | +5.9% / +5.9% | +6.7% / +5.4% | 1/40 |
| point-7 | +5.6% / +5.6% | +5.4% / +7.3% | 2/40 |
| point-8 | +5.9% / +5.9% | +1.1% / +1.2% | 11/40 |
| digits-15 | +0.0% / +0.0% | +0.9% / +2.6% | 14/40 |
| exact-16 | +0.0% / -0.0% | +1.0% / -0.3% | 16/40 |
| large-16 | -0.0% / -0.0% | -1.9% / +0.0% | 28/40 |
| digits-17 | +0.0% / -0.0% | -0.5% / -1.6% | 19/40 |
| digits-18 | -0.0% / +0.0% | -1.8% / +1.1% | 21/40 |
| signed-19 | +0.0% / +0.0% | -8.2% / -2.1% | 23/40 |
| unsigned-19 | -0.0% / +0.0% | +0.6% / +0.1% | 16/40 |
| digits-20 | -0.0% / -0.0% | -0.1% / -2.5% | 25/40 |
| near-53 | +0.0% / -0.0% | +8.1% / +9.2% | 0/40 |
| blend-grouped-8 | +1.3% / +1.3% | +2.5% / +2.4% | 11/40 |
| blend-alternating-8 | +1.3% / +1.3% | +0.6% / -0.2% | 13/40 |
| blend-shuffled-8 | +1.3% / +1.3% | +1.4% / +2.0% | 14/40 |
| blend-grouped-11 | +0.0% / +0.0% | +0.6% / +4.4% | 14/40 |
| blend-alternating-11 | +0.0% / +0.0% | -0.0% / +0.4% | 24/40 |
| blend-shuffled-11 | +0.0% / +0.0% | +1.3% / +0.0% | 17/40 |
| blend-grouped-16 | -2.0% / -2.0% | -1.2% / -0.3% | 25/40 |
| blend-alternating-16 | -2.0% / -2.0% | -0.7% / -1.6% | 20/40 |
| blend-shuffled-16 | -2.0% / -2.0% | +3.6% / +1.6% | 12/40 |
| blend-grouped-18 | -1.9% / -1.9% | -2.6% / -0.9% | 31/40 |
| blend-alternating-18 | -1.9% / -1.9% | -2.7% / -2.3% | 32/40 |
| blend-shuffled-18 | -1.9% / -1.9% | +1.0% / +1.1% | 12/40 |

For the same 40 pairs, the next table reports the median of the
individual cycle changes grouped by execution order. Parentheses give
wins within each order.

| Input | Baseline first | Candidate first |
|---|---:|---:|
| serde-canada | -3.0% (18/20) | -3.7% (16/20) |
| sonic-canada | -5.1% (17/20) | -3.0% (14/20) |
| integer | +4.5% (4/20) | +3.7% (8/20) |
| fixed | -0.1% (10/20) | +0.3% (10/20) |
| exponent | -2.8% (18/20) | -1.5% (14/20) |
| long | +1.8% (8/20) | +2.4% (2/20) |
| width-1 | -0.6% (12/20) | -0.2% (11/20) |
| width-2 | -0.9% (13/20) | +0.9% (9/20) |
| width-3 | +0.5% (9/20) | -0.2% (11/20) |
| width-4 | +0.4% (7/20) | -0.2% (11/20) |
| width-5 | +0.5% (8/20) | -0.6% (12/20) |
| width-6 | +0.6% (7/20) | +1.3% (7/20) |
| width-7 | +1.2% (9/20) | +1.6% (7/20) |
| width-8 | -0.7% (11/20) | +0.3% (7/20) |
| width-9 | -3.2% (16/20) | -1.2% (16/20) |
| width-10 | -1.1% (14/20) | -2.8% (18/20) |
| width-11 | -1.9% (14/20) | -2.7% (14/20) |
| width-12 | -2.3% (16/20) | -1.1% (13/20) |
| width-13 | -1.5% (12/20) | -2.7% (14/20) |
| width-14 | -4.5% (13/20) | -3.8% (15/20) |
| width-15 | -1.9% (16/20) | -2.1% (14/20) |
| width-16 | -2.7% (15/20) | -1.6% (12/20) |
| width-17 | +0.7% (9/20) | +1.3% (9/20) |
| mixed | +6.2% (3/20) | +7.2% (1/20) |
| mixed-all | -0.4% (11/20) | +0.6% (9/20) |

### masktree against c48657a

This separate six-pair check uses the [nine-place reader](NINE.md)
from before the integer change.

| Input | Instructions | Cycles | Pairs won |
|---|---:|---:|---:|
| serde-canada | -5.0% / -5.0% | +3.9% / +1.6% | 4/12 |
| sonic-canada | -4.6% / -4.6% | +1.0% / -0.4% | 4/12 |
| integer | -9.8% / -9.8% | -25.0% / -25.5% | 12/12 |
| fixed | +0.3% / +0.3% | +0.5% / -0.3% | 6/12 |
| exponent | +0.4% / +0.4% | -1.1% / -0.8% | 8/12 |
| long | +0.8% / +0.8% | -2.3% / +2.1% | 9/12 |
| width-1 | +2.3% / +2.3% | +0.4% / -0.0% | 5/12 |
| width-2 | +0.3% / +0.3% | +1.3% / +0.7% | 5/12 |
| width-3 | +0.3% / +0.3% | -2.2% / +0.1% | 7/12 |
| width-4 | +0.3% / +0.3% | +0.3% / +1.7% | 5/12 |
| width-5 | +0.3% / +0.3% | +4.2% / -0.4% | 5/12 |
| width-6 | +0.3% / +0.3% | +0.8% / +1.4% | 5/12 |
| width-7 | +0.3% / +0.3% | -5.1% / +2.6% | 6/12 |
| width-8 | +0.3% / +0.3% | +10.2% / +1.4% | 4/12 |
| width-9 | +0.3% / +0.3% | +1.5% / +1.8% | 4/12 |
| width-10 | -5.0% / -5.0% | +4.2% / +8.8% | 3/12 |
| width-11 | -5.0% / -5.0% | +3.7% / +2.9% | 5/12 |
| width-12 | -5.0% / -5.0% | +2.3% / -2.3% | 5/12 |
| width-13 | -5.0% / -5.0% | -0.8% / +2.1% | 6/12 |
| width-14 | -5.0% / -5.0% | +1.1% / +3.3% | 2/12 |
| width-15 | -5.0% / -5.0% | -3.0% / +2.7% | 5/12 |
| width-16 | -5.0% / -5.0% | +9.9% / -2.7% | 4/12 |
| width-17 | -3.2% / -3.2% | +6.5% / +10.2% | 3/12 |
| mixed | -2.7% / -2.7% | +5.9% / +9.3% | 2/12 |
| mixed-all | -2.3% / -2.3% | +4.7% / +2.6% | 2/12 |

</details>

<details>
<summary>Full results for <code>biased</code> against both baselines</summary>

### biased against da18829

| Input | Instructions | Cycles | Pairs won |
|---|---:|---:|---:|
| serde-canada | -5.2% / -5.2% | -4.3% / -3.7% | 35/40 |
| sonic-canada | -4.7% / -4.7% | -3.0% / -5.5% | 35/40 |
| integer | -1.1% / -1.1% | -1.9% / -0.3% | 23/40 |
| fixed | +1.6% / +1.6% | +1.9% / -0.5% | 22/40 |
| exponent | -0.0% / -0.0% | -0.6% / +0.1% | 24/40 |
| long | +0.1% / +0.1% | +2.0% / +1.8% | 10/40 |
| width-1 | +2.7% / +2.7% | +0.3% / +0.3% | 17/40 |
| width-2 | +1.6% / +1.6% | -2.3% / -0.9% | 23/40 |
| width-3 | +1.6% / +1.6% | -0.6% / -2.0% | 28/40 |
| width-4 | +1.6% / +1.6% | -2.5% / -2.8% | 32/40 |
| width-5 | +1.6% / +1.6% | -0.6% / -1.1% | 25/40 |
| width-6 | +1.6% / +1.6% | -0.5% / -2.4% | 27/40 |
| width-7 | +1.6% / +1.6% | -3.1% / -2.0% | 32/40 |
| width-8 | +1.6% / +1.6% | -3.1% / -1.5% | 30/40 |
| width-9 | -1.1% / -1.1% | -1.4% / -4.2% | 33/40 |
| width-10 | -5.3% / -5.3% | -1.2% / -1.6% | 28/40 |
| width-11 | -5.3% / -5.3% | -1.0% / -1.3% | 24/40 |
| width-12 | -5.3% / -5.3% | -3.6% / -2.3% | 29/40 |
| width-13 | -5.3% / -5.3% | -1.7% / -2.7% | 31/40 |
| width-14 | -5.3% / -5.3% | -2.0% / -2.1% | 31/40 |
| width-15 | -5.3% / -5.3% | -3.5% / -1.1% | 32/40 |
| width-16 | -5.3% / -5.3% | -1.7% / -3.2% | 31/40 |
| width-17 | -5.1% / -5.1% | -1.5% / -1.2% | 25/40 |
| mixed | -3.0% / -3.0% | +2.9% / +5.4% | 15/40 |
| mixed-all | -2.1% / -2.1% | +1.5% / +1.1% | 19/40 |
| int-1 | -0.0% / -0.0% | +6.8% / +6.7% | 1/40 |
| int-2 | -0.0% / -0.0% | +3.3% / +2.6% | 8/40 |
| int-3 | -0.0% / -0.0% | +3.2% / -0.2% | 12/40 |
| int-4 | -1.1% / -1.1% | +0.9% / -2.2% | 23/40 |
| int-5 | -1.1% / -1.1% | -1.7% / -2.2% | 24/40 |
| int-6 | -1.1% / -1.1% | +0.2% / +1.9% | 20/40 |
| int-7 | -1.1% / -1.1% | -2.0% / +1.0% | 25/40 |
| int-8 | -1.1% / -1.1% | -2.2% / -1.2% | 22/40 |
| int-9 | -1.1% / -1.1% | +1.7% / +0.2% | 18/40 |
| int-10 | -1.1% / -1.1% | -8.6% / +0.6% | 19/40 |
| int-11 | -1.1% / -1.1% | +1.0% / -1.0% | 22/40 |
| int-12 | -1.9% / -1.9% | -1.2% / -0.9% | 24/40 |
| int-13 | -1.9% / -1.9% | -2.2% / -4.9% | 25/40 |
| int-14 | -1.9% / -1.9% | -2.5% / +5.9% | 24/40 |
| int-grouped | -1.1% / -1.1% | +1.3% / +0.2% | 20/40 |
| int-shuffled | -1.1% / -1.1% | +3.5% / +3.5% | 10/40 |
| point-1 | +1.7% / +1.7% | -4.9% / -4.4% | 36/40 |
| point-2 | +1.6% / +1.6% | +0.8% / -3.3% | 20/40 |
| point-3 | +1.6% / +1.6% | -0.5% / -1.0% | 22/40 |
| point-4 | +4.9% / +4.9% | +5.3% / +2.5% | 10/40 |
| point-5 | +4.7% / +4.7% | +3.3% / +2.2% | 7/40 |
| point-6 | +4.5% / +4.5% | +4.1% / +4.1% | 4/40 |
| point-7 | +4.3% / +4.3% | +2.4% / +2.9% | 6/40 |
| point-8 | +5.2% / +5.2% | -0.9% / -0.2% | 22/40 |
| digits-15 | -1.9% / -1.9% | -0.8% / -3.2% | 27/40 |
| exact-16 | -1.9% / -1.9% | -2.6% / -0.9% | 30/40 |
| large-16 | -1.7% / -1.7% | +1.0% / -0.6% | 18/40 |
| digits-17 | -1.7% / -1.7% | +2.6% / -1.0% | 18/40 |
| digits-18 | -1.7% / -1.7% | -0.7% / -0.5% | 27/40 |
| signed-19 | -1.7% / -1.7% | -1.4% / -0.7% | 24/40 |
| unsigned-19 | -1.7% / -1.7% | +0.6% / -0.6% | 17/40 |
| digits-20 | -0.6% / -0.6% | -2.7% / -3.2% | 31/40 |
| near-53 | -1.8% / -1.8% | +6.1% / +5.8% | 7/40 |
| blend-grouped-8 | +0.3% / +0.3% | -0.5% / -1.6% | 25/40 |
| blend-alternating-8 | +0.3% / +0.3% | -0.1% / -1.0% | 23/40 |
| blend-shuffled-8 | +0.3% / +0.3% | -3.3% / -0.7% | 22/40 |
| blend-grouped-11 | -1.1% / -1.1% | -1.6% / -1.6% | 21/40 |
| blend-alternating-11 | -1.1% / -1.1% | -1.6% / -1.1% | 30/40 |
| blend-shuffled-11 | -1.1% / -1.1% | -2.9% / -5.0% | 33/40 |
| blend-grouped-16 | -3.6% / -3.6% | -4.8% / -1.9% | 30/40 |
| blend-alternating-16 | -3.6% / -3.6% | -5.6% / -0.6% | 26/40 |
| blend-shuffled-16 | -3.6% / -3.6% | +1.0% / +0.2% | 17/40 |
| blend-grouped-18 | -3.4% / -3.4% | -0.9% / -1.5% | 26/40 |
| blend-alternating-18 | -3.4% / -3.4% | -2.3% / -0.8% | 28/40 |
| blend-shuffled-18 | -3.4% / -3.4% | +0.2% / -1.2% | 18/40 |

For the same 40 pairs, the next table reports the median of the
individual cycle changes grouped by execution order. Parentheses give
wins within each order.

| Input | Baseline first | Candidate first |
|---|---:|---:|
| serde-canada | -4.0% (17/20) | -3.0% (18/20) |
| sonic-canada | -5.2% (17/20) | -2.3% (18/20) |
| integer | -0.5% (11/20) | -0.8% (12/20) |
| fixed | +1.0% (9/20) | -2.1% (13/20) |
| exponent | +0.5% (7/20) | -2.2% (17/20) |
| long | +1.6% (7/20) | +2.0% (3/20) |
| width-1 | -0.7% (11/20) | +1.7% (6/20) |
| width-2 | +0.3% (10/20) | -1.1% (13/20) |
| width-3 | -2.0% (16/20) | -0.5% (12/20) |
| width-4 | -3.6% (17/20) | -1.8% (15/20) |
| width-5 | -0.7% (12/20) | -0.6% (13/20) |
| width-6 | -1.7% (14/20) | -2.0% (13/20) |
| width-7 | -2.0% (17/20) | -1.7% (15/20) |
| width-8 | -1.9% (16/20) | -1.7% (14/20) |
| width-9 | -1.6% (14/20) | -3.3% (19/20) |
| width-10 | -0.9% (12/20) | -3.0% (16/20) |
| width-11 | -1.9% (13/20) | -0.3% (11/20) |
| width-12 | -2.5% (13/20) | -3.0% (16/20) |
| width-13 | -1.9% (14/20) | -3.9% (17/20) |
| width-14 | -2.9% (17/20) | -1.7% (14/20) |
| width-15 | -3.0% (17/20) | -1.6% (15/20) |
| width-16 | -3.5% (17/20) | -2.0% (14/20) |
| width-17 | -1.3% (14/20) | -0.4% (11/20) |
| mixed | +0.3% (10/20) | +5.8% (5/20) |
| mixed-all | -1.0% (11/20) | +0.9% (8/20) |

### biased against c48657a

This separate six-pair check uses the [nine-place reader](NINE.md)
from before the integer change.

| Input | Instructions | Cycles | Pairs won |
|---|---:|---:|---:|
| serde-canada | -6.3% / -6.3% | +0.2% / +2.1% | 6/12 |
| sonic-canada | -5.9% / -5.9% | -1.2% / -0.2% | 7/12 |
| integer | -10.8% / -10.8% | -26.2% / -26.2% | 12/12 |
| fixed | -0.8% / -0.8% | -4.8% / -0.3% | 9/12 |
| exponent | +0.4% / +0.4% | +0.5% / +2.0% | 4/12 |
| long | +0.7% / +0.7% | -2.2% / -0.3% | 8/12 |
| width-1 | +2.3% / +2.3% | -3.0% / -1.4% | 9/12 |
| width-2 | -0.8% / -0.8% | -0.5% / -1.9% | 7/12 |
| width-3 | -0.8% / -0.8% | -3.6% / -3.0% | 11/12 |
| width-4 | -0.8% / -0.8% | +0.3% / -2.5% | 7/12 |
| width-5 | -0.8% / -0.8% | -1.3% / +0.9% | 6/12 |
| width-6 | -0.8% / -0.8% | -1.1% / -0.9% | 8/12 |
| width-7 | -0.8% / -0.8% | +0.3% / -3.7% | 8/12 |
| width-8 | -0.8% / -0.8% | -1.0% / -1.5% | 9/12 |
| width-9 | -0.8% / -0.8% | -0.3% / +1.8% | 5/12 |
| width-10 | -6.3% / -6.3% | -1.6% / +3.6% | 3/12 |
| width-11 | -6.3% / -6.3% | +6.2% / +0.9% | 4/12 |
| width-12 | -6.3% / -6.3% | +1.6% / +1.6% | 5/12 |
| width-13 | -6.3% / -6.3% | +4.1% / +0.5% | 5/12 |
| width-14 | -6.3% / -6.3% | +3.0% / -3.1% | 7/12 |
| width-15 | -6.3% / -6.3% | -3.6% / +1.1% | 6/12 |
| width-16 | -6.3% / -6.3% | -1.3% / +0.2% | 6/12 |
| width-17 | -4.5% / -4.5% | +2.6% / +6.2% | 2/12 |
| mixed | -4.0% / -3.9% | +7.3% / +6.6% | 3/12 |
| mixed-all | -3.4% / -3.4% | -0.2% / +2.2% | 4/12 |

</details>

## Seven-reader comparison for biased

These ratios divide median cycles for each reader by median cycles
for Rason Direct. Higher numbers favor Direct. Each driver ran in
every position once for each input and seed. CPUs 12 and 13 used
30 iterations per invocation. See the [driver descriptions](POLYGON.md#what-each-driver-does)
and the raw rotations for [Canada](results/biased-canada-42.csv)
and [generated inputs](results/biased-blendpeers-42.csv).

| Input | Rason Index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.42× / 2.58× | 3.15× / 3.27× | 2.00× / 2.05× | 2.10× / 2.18× | 2.13× / 2.23× | 11.89× / 12.42× |
| sonic-canada | 2.35× / 2.36× | 2.35× / 2.32× | 1.86× / 1.86× | 2.10× / 2.06× | 2.00× / 1.96× | 11.65× / 11.45× |
| blend-grouped-8 | 3.41× / 3.41× | 2.57× / 2.56× | 2.54× / 2.42× | 2.27× / 2.24× | 2.44× / 2.37× | 12.89× / 12.73× |
| blend-alternating-8 | 2.92× / 2.95× | 2.33× / 2.33× | 2.33× / 2.34× | 2.06× / 2.11× | 2.33× / 2.28× | 12.21× / 12.33× |
| blend-shuffled-8 | 3.16× / 3.09× | 2.29× / 2.30× | 1.96× / 1.95× | 2.04× / 2.00× | 2.10× / 2.07× | 10.70× / 10.56× |
| blend-grouped-11 | 3.54× / 3.51× | 2.75× / 2.74× | 2.61× / 2.61× | 2.41× / 2.41× | 2.38× / 2.42× | 13.51× / 13.58× |
| blend-alternating-11 | 3.09× / 3.05× | 2.50× / 2.47× | 2.51× / 2.51× | 2.21× / 2.16× | 2.28× / 2.25× | 12.74× / 12.57× |
| blend-shuffled-11 | 3.34× / 3.25× | 2.43× / 2.42× | 2.35× / 2.20× | 2.19× / 2.14× | 2.18× / 2.10× | 11.64× / 11.17× |
| blend-grouped-16 | 2.98× / 2.97× | 2.47× / 2.41× | 2.44× / 2.36× | 1.99× / 1.92× | 2.16× / 2.10× | 12.25× / 11.99× |
| blend-alternating-16 | 2.74× / 2.71× | 2.38× / 2.35× | 2.45× / 2.42× | 1.86× / 1.88× | 2.13× / 2.13× | 12.08× / 12.02× |
| blend-shuffled-16 | 2.87× / 2.87× | 2.25× / 2.28× | 2.06× / 2.17× | 1.79× / 1.79× | 1.93× / 1.98× | 10.34× / 10.68× |
| blend-grouped-18 | 2.98× / 3.00× | 2.95× / 3.02× | 2.34× / 2.41× | 3.04× / 3.11× | 2.19× / 2.21× | 11.66× / 12.08× |
| blend-alternating-18 | 2.69× / 2.61× | 2.78× / 2.77× | 2.42× / 2.34× | 2.96× / 2.85× | 2.12× / 2.10× | 11.74× / 11.66× |
| blend-shuffled-18 | 2.74× / 2.71× | 2.57× / 2.55× | 2.12× / 2.06× | 2.67× / 2.64× | 1.93× / 1.91× | 10.10× / 10.06× |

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
save_reader intblocks da18829
save_reader flat9 c48657a
save_reader longfirst ab38628
save_reader pairmask 421f154
save_reader masktree b4dec76
save_reader biased b6d0fcc
save_reader splittree 4f3fe45
save_reader signedtree 4db2b50

# File prefix, suite, baseline, candidate, pairs, iterations, first CPU, file suffix
compare_readers() {
  for seed in 42 8259; do
    cpu=$7
    if [ "$seed" = 8259 ]; then cpu=$((cpu + 1)); fi
    python3 bench/counters.py "--$2" --before "build/$3" --candidate "build/$4" \
      --pairs "$5" --iterations "$6" --cpu "$cpu" --seed "$seed" >"build/$1-$8-$seed.csv"
  done
}
for tag in longfirst pairmask masktree biased splittree signedtree; do
  compare_readers "$tag" tails intblocks "$tag" 6 60 6 tails
  compare_readers "$tag" compact intblocks "$tag" 6 100 8 compact
  compare_readers "$tag" integers intblocks "$tag" 6 100 10 integers
  compare_readers "$tag" blends intblocks "$tag" 6 100 12 blends
done
for tag in masktree biased; do
  cpu=10
  if [ "$tag" = biased ]; then cpu=20; fi
  compare_readers "$tag" tails flat9 "$tag" 6 60 "$cpu" previous
  compare_readers "$tag" tails intblocks "$tag" 20 80 2 repeat
  compare_readers "$tag" compact intblocks "$tag" 20 100 4 sweep
  compare_readers "$tag" integers intblocks "$tag" 20 100 14 large
  compare_readers "$tag" blends intblocks "$tag" 20 100 16 distribution
done

# Use the selected Rason executable for both Direct and Index.
cmp build/biased bazel-bin/bench/rason_bench
for seed in 42 8259; do
  cpu=12
  if [ "$seed" = 8259 ]; then cpu=13; fi
  python3 bench/counters.py --rotate --iterations 30 --cpu "$cpu" --seed "$seed" >"build/biased-canada-$seed.csv"
  python3 bench/counters.py --rotate --blends --iterations 30 --cpu "$cpu" --seed "$seed" >"build/biased-blendpeers-$seed.csv"
done
```

Use available logical CPUs on your machine. The original runs used
concurrent seeds, with some suites overlapping on separate CPUs.
The commands above run sequentially. The selected executable was
byte-identical to the final build with the additional native test.

Elapsed-time attempts for both confirmation builds and both seeds
timed out on the load guard. To try the same guard locally, run

```bash
for tag in masktree biased; do
  python3 bench/scans.py --tails --before build/intblocks --candidate "build/$tag" \
    --cpu 18 --seed 42 --ms 30 --cycles 4 --max-busy 16 --busy-timeout 120 --out "build/$tag-tails-42.json"
  python3 bench/scans.py --tails --before build/intblocks --candidate "build/$tag" \
    --cpu 19 --seed 8259 --reverse --ms 30 --cycles 4 --max-busy 16 --busy-timeout 120 --out "build/$tag-tails-8259.json"
done
```

### Audit the 72 counter files

The commands below check 23,852 rows. They regenerate input and output digests,
check binary identities within each run, and verify row order and
completeness. They require the corpus but no performance counters.

```bash
set -e
for file in bench/results/{longfirst,pairmask,masktree,biased,splittree,signedtree}-*.csv; do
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
    distribution) args=(--blends --pairs 20) ;;
    blendpeers) args=(--blends --rotate) ;;
    *) args=("--$suite" --pairs 6) ;;
  esac
  python3 bench/counters.py "${args[@]}" --seed "$seed" --audit "$file"
done
```
