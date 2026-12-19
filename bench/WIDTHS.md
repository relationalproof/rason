# Short integers and changing decimal widths

**On Canada, Rason Direct decoded 5–9% more input bytes per second
than [the previous reader](MASKS.md) at `a9eae60`.** The two files
encode the same geometry. Each reader decodes the first polygon
into a flat vector of binary64 coordinates. The timed work includes
allocation and traversal. See [the driver definitions](POLYGON.md#what-each-driver-does)
for the differences among implementations. This experiment does
not establish performance on arbitrary JSON, DOM construction or
writing.

On the shuffled eight- and nine-place control, throughput improved by
44–50%. Grouping the same tokens or alternating them regularly did
not show a consistent gain. Uniform widths from two through nine
places generally lost throughput.
We kept `finishrow` because both Canada inputs, mixed decimals and
short integers improved in guarded elapsed-time runs.

## Throughput relative to a9eae60

Higher ratios favor the new reader. Each CPU column divides the old
median time per document by the new median. CPUs 26 and 8 used seed
42. CPUs 27 and 9 used seed 8259 in reverse order. The first two
CPU columns have eight measurements each. The other two repeat
the experiment with twelve measurements each. The last columns use all
available paired ratios. These pairs share one host and input data.
The second series completed the fractional sweep. One width run
timed out on the load guard. We stopped the remaining width and peer
repeats under sustained load. The compact repeat never started.
Only the complete series for each suite are included. Dashes indicate
unavailable results.

| Input | CPU 26 | CPU 27 | CPU 8 | CPU 9 | Median pair | Wins |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 1.08× | 1.08× | 1.09× | 1.05× | 1.07× | 40/40 |
| sonic-canada | 1.05× | 1.07× | 1.05× | 1.05× | 1.07× | 37/40 |
| integer | 1.05× | 1.06× | 1.06× | 1.05× | 1.06× | 36/40 |
| fixed | 0.97× | 0.97× | 0.97× | 0.97× | 0.97× | 6/40 |
| width-2 | 0.93× | 0.94× | 0.94× | 0.94× | 0.94× | 7/40 |
| width-8 | 0.95× | 0.97× | 0.96× | 0.96× | 0.97× | 4/40 |
| width-9 | 0.94× | 0.94× | 0.93× | 0.95× | 0.95× | 3/40 |
| width-15 | 1.06× | 1.07× | 1.06× | 1.06× | 1.06× | 40/40 |
| mixed | 1.07× | 1.05× | 1.08× | 1.07× | 1.07× | 37/40 |
| mixed-all | 1.01× | 1.02× | 1.02× | 1.02× | 1.02× | 33/40 |
| int-1 | 1.07× | 1.09× | — | — | 1.08× | 15/16 |
| int-2 | 1.29× | 1.29× | — | — | 1.29× | 16/16 |
| int-3 | 1.20× | 1.21× | — | — | 1.21× | 16/16 |
| int-shuffled | 1.02× | 1.00× | — | — | 1.01× | 11/16 |
| widths-grouped-8 | 0.82× | 1.04× | — | — | 0.93× | 7/16 |
| widths-alternating-8 | 1.02× | 0.96× | — | — | 0.94× | 6/16 |
| widths-shuffled-8 | 1.50× | 1.44× | — | — | 1.45× | 16/16 |
| widths-shuffled-9 | 1.02× | 1.00× | — | — | 1.01× | 10/16 |

## Holding the output constant

The [width generator](scans.py) samples 2,048 signed decimals with
two whole digits and repeats them in the second half of the polygon.
One copy of each value gets a trailing zero. The three orders put
the extra zero on the second copy, alternate the choice in the first
half or shuffle those choices. The second half always inverts the
choice. The trailing number in each label gives the shorter fractional
width. For example, `widths-shuffled-8` contains eight and nine places.

For each width and seed the three documents have equal byte counts,
the same multiset of tokens and exactly the same decoded vector in
the same order. [Tests](test_scans.py) check all three properties.
[Integer rounding checks](check_floats.py) covered 172,032 components
across seven drivers and the timing reference. Both Canada files
also produced the expected 889,008 output bytes.

In the first six-pair comparison with `da18829`, the previous reader
had 79.1% and 89.6% more branch misses on shuffled eight and nine
places. It used 9.7% and 10.1% more cycles. The same change reduced
misses at the next boundary. The [raw comparison](results/recheck-widths-42.csv)
motivated testing digit collection and conversion separately.

## Seven readers on Canada

Each number below is decimal MB/s of input. Each driver ran in every
position in each rotation. Each row compares all seven drivers within
one run. The separate negative-zero probe again found that sonic-rs
returned positive zero for `-0.0`. All timed outputs matched bit for
bit. See [the correctness checks](POLYGON.md#correctness).

| File | CPU | Direct | Index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 8 | 2697.8 | 943.4 | 660.4 | 1758.7 | 1079.1 | 1019.3 | 229.2 |
| serde-canada | 9 | 2700.7 | 942.8 | 663.4 | 1765.8 | 1082.8 | 1020.2 | 229.6 |
| sonic-canada | 8 | 2377.8 | 913.0 | 875.8 | 1755.1 | 1028.6 | 971.6 | 215.5 |
| sonic-canada | 9 | 2380.9 | 909.4 | 879.3 | 1753.3 | 1026.6 | 1005.6 | 217.8 |

The following ratios divide Direct throughput by each peer's throughput
on the same file and CPU. The ranges include both runs. No Canada
run reached 10× against serde_json.

| File | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|
| serde-canada | 4.07–4.08× | 1.53× | 2.49–2.50× | 2.65× | 11.76–11.77× |
| sonic-canada | 2.71× | 1.35–1.36× | 2.31–2.32× | 2.37–2.45× | 10.93–11.03× |

## What changed in the reader

The [implementation](../src/number/fixed.rt) returns a complete
one- to three-digit integer when the unrolled cursor reaches the
lookahead boundary. If the next byte is a point, both width checks
are safe to evaluate together in the 32-byte window. At two through
nine places, one vector consumes all but the last fractional digit.
The [scalar proof](../proofs/Lib.antt) covers the last step. Longer
fractions keep the two-group check.

The previous conversion selected the coefficient limit with a
separate test for nine places. The new table stores the limit next
to the power of ten. The [proof](../proofs/Fixed.antt) checks every
divisor and bounds every limit by 2⁵³. The thresholds and fallback
policy are unchanged. This is a proof about the operands and the
safety of division. The full binary64 reader is still tested against
an independent oracle.

| Variant | Revision | Changes from the indicated parent |
|---|---|---|
| earlyend | `e16ba14` | Return completed short integers before testing for a point |
| finish | `3c3f24c` | earlyend plus a scalar last digit for two to nine places |
| front | `162c3a0` | earlyend plus a scalar first digit for one to nine places |
| range | `24080c8` | earlyend plus simultaneous width checks |
| frontrow | `eb181cd` | front plus indexed coefficient limits |
| endrow | `2d3e6bd` | earlyend plus indexed coefficient limits |
| finishrow | `fec330e` | range plus a scalar last digit and indexed limits |

### Comparing four candidates

Each cell gives throughput relative to `a9eae60` at seeds 42 / 8259.
Each candidate was compared directly with the baseline. The candidates
ran at different times, so small differences between columns may
reflect changes in host load.

| Input | earlyend | range | frontrow | finishrow |
|---|---:|---:|---:|---:|
| serde-canada | 0.99× / 1.01× | 1.00× / 1.04× | 1.08× / 1.12× | 1.08× / 1.08× |
| sonic-canada | 0.95× / 1.01× | 1.01× / 0.99× | 1.11× / 1.07× | 1.05× / 1.07× |
| integer | 1.07× / 1.01× | 1.00× / 1.05× | 1.03× / 1.01× | 1.05× / 1.06× |
| fixed | 1.01× / 1.04× | 0.99× / 0.99× | 1.04× / 1.00× | 0.97× / 0.97× |
| width-2 | 1.04× / 0.96× | 1.04× / 1.04× | 0.98× / 0.96× | 0.93× / 0.94× |
| width-8 | 1.04× / 1.02× | 1.01× / 1.00× | 1.01× / 0.99× | 0.95× / 0.97× |
| width-9 | 1.03× / 0.99× | 1.00× / 1.00× | 0.89× / 0.99× | 0.94× / 0.94× |
| width-15 | 0.94× / 1.11× | 1.00× / 1.01× | 1.15× / 1.08× | 1.06× / 1.07× |
| mixed | 0.99× / 0.98× | 1.01× / 0.98× | 1.04× / 1.01× | 1.07× / 1.05× |
| mixed-all | 0.99× / 0.99× | 0.96× / 1.01× | 1.01× / 1.01× | 1.01× / 1.02× |

<details>
<summary>All elapsed comparisons for the selected reader</summary>

| Input | CPU 26 | CPU 27 | CPU 8 | CPU 9 | Median pair | Wins |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 1.08× | 1.08× | 1.09× | 1.05× | 1.07× | 40/40 |
| sonic-canada | 1.05× | 1.07× | 1.05× | 1.05× | 1.07× | 37/40 |
| integer | 1.05× | 1.06× | 1.06× | 1.05× | 1.06× | 36/40 |
| fixed | 0.97× | 0.97× | 0.97× | 0.97× | 0.97× | 6/40 |
| exponent | 1.02× | 1.02× | 1.00× | 1.03× | 1.02× | 31/40 |
| long | 1.01× | 1.01× | 1.02× | 1.00× | 1.01× | 24/40 |
| width-1 | 1.01× | 1.01× | 0.99× | 1.01× | 1.00× | 22/40 |
| width-2 | 0.93× | 0.94× | 0.94× | 0.94× | 0.94× | 7/40 |
| width-3 | 0.95× | 0.96× | 0.95× | 0.95× | 0.95× | 3/40 |
| width-4 | 0.94× | 0.95× | 0.95× | 0.95× | 0.95× | 3/40 |
| width-5 | 0.96× | 0.96× | 0.96× | 0.96× | 0.96× | 4/40 |
| width-6 | 0.97× | 0.97× | 0.97× | 0.96× | 0.97× | 1/40 |
| width-7 | 0.94× | 0.97× | 0.95× | 0.97× | 0.96× | 5/40 |
| width-8 | 0.95× | 0.97× | 0.96× | 0.96× | 0.97× | 4/40 |
| width-9 | 0.94× | 0.94× | 0.93× | 0.95× | 0.95× | 3/40 |
| width-10 | 1.08× | 1.06× | 1.06× | 1.05× | 1.06× | 38/40 |
| width-11 | 1.06× | 1.07× | 1.07× | 1.06× | 1.07× | 39/40 |
| width-12 | 1.07× | 1.07× | 1.06× | 1.06× | 1.06× | 36/40 |
| width-13 | 1.06× | 1.06× | 1.06× | 1.06× | 1.06× | 36/40 |
| width-14 | 1.06× | 1.08× | 1.06× | 1.06× | 1.06× | 38/40 |
| width-15 | 1.06× | 1.07× | 1.06× | 1.06× | 1.06× | 40/40 |
| width-16 | 1.07× | 1.08× | 1.07× | 1.06× | 1.07× | 40/40 |
| width-17 | 1.02× | 1.04× | 1.04× | 1.04× | 1.04× | 35/40 |
| mixed | 1.07× | 1.05× | 1.08× | 1.07× | 1.07× | 37/40 |
| mixed-all | 1.01× | 1.02× | 1.02× | 1.02× | 1.02× | 33/40 |

| Input | CPU 26 | CPU 27 | CPU 8 | CPU 9 | Median pair | Wins |
|---|---:|---:|---:|---:|---:|---:|
| int-1 | 1.07× | 1.09× | — | — | 1.08× | 15/16 |
| int-2 | 1.29× | 1.29× | — | — | 1.29× | 16/16 |
| int-3 | 1.20× | 1.21× | — | — | 1.21× | 16/16 |
| int-4 | 1.06× | 1.06× | — | — | 1.06× | 16/16 |
| int-5 | 1.07× | 1.06× | — | — | 1.06× | 16/16 |
| int-6 | 1.07× | 1.06× | — | — | 1.06× | 15/16 |
| int-7 | 1.06× | 1.04× | — | — | 1.05× | 12/16 |
| int-8 | 1.06× | 1.06× | — | — | 1.06× | 16/16 |
| int-9 | 1.07× | 1.06× | — | — | 1.06× | 14/16 |
| int-10 | 1.06× | 1.06× | — | — | 1.06× | 15/16 |
| int-11 | 1.07× | 1.06× | — | — | 1.06× | 15/16 |
| int-12 | 1.06× | 1.06× | — | — | 1.06× | 14/16 |
| int-13 | 1.06× | 1.05× | — | — | 1.05× | 15/16 |
| int-14 | 1.07× | 1.23× | — | — | 1.07× | 13/16 |
| int-grouped | 1.09× | 1.08× | — | — | 1.08× | 15/16 |
| int-shuffled | 1.02× | 1.00× | — | — | 1.01× | 11/16 |
| point-1 | 0.90× | 0.85× | — | — | 0.89× | 2/16 |
| point-2 | 1.02× | 0.94× | — | — | 0.95× | 6/16 |
| point-3 | 0.96× | 0.83× | — | — | 0.92× | 3/16 |
| point-4 | 1.07× | 1.08× | — | — | 1.07× | 14/16 |
| point-5 | 1.08× | 1.21× | — | — | 1.08× | 16/16 |
| point-6 | 1.08× | 1.08× | — | — | 1.08× | 15/16 |
| point-7 | 1.07× | 1.13× | — | — | 1.09× | 14/16 |
| point-8 | 1.13× | 1.03× | — | — | 1.12× | 14/16 |

| Input | CPU 26 | CPU 27 | CPU 8 | CPU 9 | Median pair | Wins |
|---|---:|---:|---:|---:|---:|---:|
| widths-grouped-1 | 1.00× | 0.95× | — | — | 0.98× | 4/16 |
| widths-alternating-1 | 1.01× | 0.96× | — | — | 0.97× | 1/16 |
| widths-shuffled-1 | 1.02× | 1.04× | — | — | 1.03× | 13/16 |
| widths-grouped-7 | 0.94× | 0.94× | — | — | 0.94× | 0/16 |
| widths-alternating-7 | 0.98× | 0.97× | — | — | 0.98× | 4/16 |
| widths-shuffled-7 | 1.02× | 0.94× | — | — | 0.97× | 6/16 |
| widths-grouped-8 | 0.82× | 1.04× | — | — | 0.93× | 7/16 |
| widths-alternating-8 | 1.02× | 0.96× | — | — | 0.94× | 6/16 |
| widths-shuffled-8 | 1.50× | 1.44× | — | — | 1.45× | 16/16 |
| widths-grouped-9 | 1.03× | 1.04× | — | — | 1.00× | 8/16 |
| widths-alternating-9 | 1.08× | 1.11× | — | — | 1.07× | 12/16 |
| widths-shuffled-9 | 1.02× | 1.00× | — | — | 1.01× | 10/16 |
| widths-grouped-10 | 1.10× | 1.05× | — | — | 1.05× | 12/16 |
| widths-alternating-10 | 1.01× | 1.01× | — | — | 1.03× | 10/16 |
| widths-shuffled-10 | 1.03× | 1.05× | — | — | 1.07× | 12/16 |
| widths-grouped-14 | 1.06× | 1.03× | — | — | 1.07× | 12/16 |
| widths-alternating-14 | 1.05× | 1.11× | — | — | 1.07× | 11/16 |
| widths-shuffled-14 | 1.07× | 1.05× | — | — | 1.06× | 12/16 |
| widths-grouped-16 | 1.02× | 1.00× | — | — | 1.02× | 10/16 |
| widths-alternating-16 | 1.05× | 1.02× | — | — | 1.06× | 14/16 |
| widths-shuffled-16 | 0.98× | 1.00× | — | — | 0.99× | 5/16 |

</details>

## Hardware counters

The counters measure user-space events. Each cell below shows the
change in the median at seed 42 / 8259 for `widths-shuffled-8` against
`a9eae60`. A negative change means fewer events. Six alternating pairs
per seed screened the variants. Four builds also ran with 20 pairs
per seed.

| Build | Pairs per seed | Instructions | Branch misses | Cycles | Cycle wins |
|---|---:|---:|---:|---:|---:|
| earlyend | 6 | -3.2% / -3.2% | -21.0% / -17.7% | -2.5% / -0.2% | 9/12 |
| earlyend | 20 | -3.2% / -3.2% | -20.7% / -18.1% | -2.1% / -1.6% | 28/40 |
| finish | 6 | +4.3% / +4.3% | -19.3% / -16.2% | -3.7% / -3.6% | 8/12 |
| front | 6 | +4.8% / +4.8% | -19.8% / -18.2% | -1.4% / -2.2% | 8/12 |
| range | 6 | -0.3% / -0.3% | -40.2% / -41.8% | +0.4% / -13.7% | 10/12 |
| range | 20 | -0.3% / -0.3% | -39.9% / -41.1% | -8.5% / -14.4% | 34/40 |
| frontrow | 6 | +3.7% / +3.7% | -97.1% / -97.2% | -24.6% / -43.9% | 11/12 |
| frontrow | 20 | +3.7% / +3.7% | -97.1% / -97.2% | -21.8% / -15.8% | 40/40 |
| endrow | 6 | -1.6% / -1.6% | -21.9% / -21.5% | -3.3% / -1.4% | 7/12 |
| finishrow | 6 | +6.9% / +6.9% | -97.1% / -97.1% | -18.1% / -15.6% | 11/12 |
| finishrow | 20 | +6.9% / +6.9% | -97.1% / -97.2% | -23.6% / -29.2% | 33/40 |

Eliminating both width decisions reduced branch misses by about
97% on this particular shuffle. It increased instruction count.
On predictable inputs the extra instructions can cost more than
the avoided misses save. Moving the scalar step alone or changing
only the table did not reproduce the full reduction.

Counter runs were pinned but lacked the elapsed-time load guard.
Several cycle results were noisy. For example, the two `mixed`
runs changed by −33.9% and +16.2%. We use the guarded times for
throughput claims.

<details>
<summary>Selected reader against a9eae60, 20 alternating pairs per seed</summary>

| Input | Instructions | Cycles | Cycle wins |
|---|---:|---:|---:|
| serde-canada | +0.7% / +0.7% | -7.4% / -5.3% | 33/40 |
| sonic-canada | +1.1% / +1.1% | -6.1% / -6.7% | 30/40 |
| integer | -2.2% / -2.2% | -3.9% / +11.2% | 23/40 |
| fixed | +4.9% / +4.9% | +13.0% / -7.8% | 9/40 |
| exponent | -0.7% / -0.7% | -20.0% / +4.2% | 26/40 |
| long | -0.8% / -0.8% | +8.4% / +9.0% | 21/40 |
| width-1 | +0.3% / +0.3% | -2.1% / -9.4% | 30/40 |
| width-2 | +5.0% / +5.0% | +1.7% / +0.9% | 8/40 |
| width-3 | +5.0% / +5.0% | -2.8% / +8.8% | 9/40 |
| width-4 | +5.0% / +5.0% | +2.0% / +16.7% | 11/40 |
| width-5 | +5.0% / +5.0% | +9.2% / +11.3% | 7/40 |
| width-6 | +5.0% / +5.0% | +1.2% / +9.8% | 10/40 |
| width-7 | +5.0% / +5.0% | +6.6% / +5.4% | 4/40 |
| width-8 | +5.0% / +5.0% | +0.2% / +3.8% | 11/40 |
| width-9 | +9.6% / +9.6% | +0.3% / -0.8% | 11/40 |
| width-10 | +0.7% / +0.7% | -5.6% / -6.5% | 33/40 |
| width-11 | +0.7% / +0.7% | -4.6% / -5.7% | 31/40 |
| width-12 | +0.7% / +0.7% | -6.1% / -12.6% | 37/40 |
| width-13 | +0.7% / +0.7% | -6.4% / -6.4% | 32/40 |
| width-14 | +0.7% / +0.7% | -4.8% / -6.1% | 32/40 |
| width-15 | +0.7% / +0.7% | -8.5% / -5.8% | 35/40 |
| width-16 | +0.7% / +0.7% | -2.9% / +26.4% | 32/40 |
| width-17 | +0.7% / +0.7% | -7.0% / +13.1% | 28/40 |
| mixed | +2.9% / +2.9% | -33.9% / +16.2% | 31/40 |
| mixed-all | +2.8% / +2.8% | -1.7% / -9.9% | 25/40 |
| int-1 | -6.9% / -6.9% | -9.3% / -8.6% | 34/40 |
| int-2 | -10.1% / -10.1% | -7.8% / -7.2% | 33/40 |
| int-3 | -7.7% / -7.7% | +4.6% / +5.0% | 7/40 |
| int-4 | -2.2% / -2.2% | +1.5% / +0.1% | 13/40 |
| int-5 | -2.2% / -2.2% | -0.2% / +3.3% | 20/40 |
| int-6 | -2.2% / -2.2% | +0.6% / -4.1% | 18/40 |
| int-7 | -2.2% / -2.2% | -0.9% / +9.2% | 19/40 |
| int-8 | -2.2% / -2.2% | +35.0% / -3.8% | 19/40 |
| int-9 | -2.2% / -2.2% | -14.3% / +8.1% | 21/40 |
| int-10 | -2.2% / -2.2% | +6.5% / +9.7% | 13/40 |
| int-11 | -2.2% / -2.2% | +38.3% / +14.7% | 12/40 |
| int-12 | -1.4% / -1.4% | -20.5% / -29.7% | 25/40 |
| int-13 | -1.4% / -1.4% | -3.9% / +2.6% | 21/40 |
| int-14 | -1.4% / -1.4% | -7.0% / -4.0% | 29/40 |
| int-grouped | -2.9% / -2.9% | -8.0% / -4.1% | 34/40 |
| int-shuffled | -2.9% / -2.9% | -1.1% / -2.2% | 27/40 |
| point-1 | +7.9% / +7.9% | +6.4% / +10.7% | 6/40 |
| point-2 | +4.7% / +4.7% | +6.1% / +4.0% | 9/40 |
| point-3 | +6.3% / +6.3% | +7.9% / +6.7% | 5/40 |
| point-4 | -2.5% / -2.5% | -6.9% / -7.0% | 35/40 |
| point-5 | -2.4% / -2.4% | -7.9% / -7.8% | 36/40 |
| point-6 | -2.3% / -2.3% | -7.5% / -7.4% | 33/40 |
| point-7 | -2.2% / -2.2% | -7.9% / -7.6% | 32/40 |
| point-8 | -2.1% / -2.1% | -10.0% / -10.3% | 34/40 |
| digits-15 | -1.4% / -1.4% | -9.7% / +3.7% | 23/40 |
| exact-16 | -1.4% / -1.4% | -2.4% / -7.9% | 22/40 |
| large-16 | -1.3% / -1.3% | -7.1% / -13.3% | 33/40 |
| digits-17 | -1.3% / -1.3% | -7.7% / -3.0% | 28/40 |
| digits-18 | -1.3% / -1.3% | -8.6% / -4.6% | 29/40 |
| signed-19 | -1.3% / -1.3% | -5.5% / -3.3% | 28/40 |
| unsigned-19 | -1.3% / -1.3% | -2.8% / -11.5% | 26/40 |
| digits-20 | -0.6% / -0.6% | -6.4% / -7.0% | 30/40 |
| near-53 | -1.3% / -1.3% | +0.2% / -3.9% | 25/40 |
| widths-grouped-1 | +2.6% / +2.6% | +26.5% / -1.7% | 16/40 |
| widths-alternating-1 | +2.6% / +2.6% | +4.4% / +6.0% | 15/40 |
| widths-shuffled-1 | +2.6% / +2.6% | +3.2% / +2.0% | 15/40 |
| widths-grouped-7 | +4.7% / +4.7% | +10.1% / +12.2% | 9/40 |
| widths-alternating-7 | +4.7% / +4.7% | +7.3% / +13.9% | 13/40 |
| widths-shuffled-7 | +4.7% / +4.7% | +8.0% / -0.4% | 17/40 |
| widths-grouped-8 | +6.9% / +6.9% | +19.1% / +13.2% | 12/40 |
| widths-alternating-8 | +6.9% / +6.9% | +6.4% / +4.7% | 17/40 |
| widths-shuffled-8 | +6.9% / +6.9% | -23.6% / -29.2% | 33/40 |
| widths-grouped-9 | +4.5% / +4.5% | -1.2% / +15.4% | 21/40 |
| widths-alternating-9 | +4.5% / +4.5% | -6.9% / +8.0% | 20/40 |
| widths-shuffled-9 | +4.5% / +4.5% | +12.1% / +4.9% | 17/40 |
| widths-grouped-10 | +0.5% / +0.5% | -5.6% / -19.0% | 33/40 |
| widths-alternating-10 | +0.5% / +0.5% | +7.5% / -17.1% | 24/40 |
| widths-shuffled-10 | +0.5% / +0.5% | -3.8% / -6.3% | 26/40 |
| widths-grouped-14 | +0.5% / +0.5% | +12.1% / -7.9% | 15/40 |
| widths-alternating-14 | +0.5% / +0.5% | -27.5% / -1.5% | 26/40 |
| widths-shuffled-14 | +0.5% / +0.5% | -3.5% / +2.2% | 22/40 |
| widths-grouped-16 | +0.5% / +0.5% | +3.0% / -4.1% | 25/40 |
| widths-alternating-16 | +0.5% / +0.5% | -4.3% / -3.7% | 23/40 |
| widths-shuffled-16 | +0.5% / +0.5% | -5.3% / -4.0% | 26/40 |

</details>

<details>
<summary>Seven-reader counter rotations, median user cycles divided by Direct cycles</summary>

| Input | Index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.87× / 3.37× | 4.85× / 4.08× | 2.35× / 2.37× | 2.48× / 2.79× | 2.68× / 2.63× | 12.55× / 12.62× |
| sonic-canada | 2.76× / 3.00× | 3.06× / 3.63× | 2.34× / 2.16× | 2.52× / 2.47× | 2.63× / 3.05× | 13.27× / 16.03× |
| widths-grouped-1 | 2.55× / 3.19× | 1.98× / 2.51× | 1.80× / 2.42× | 1.71× / 2.32× | 1.80× / 2.31× | 9.06× / 10.48× |
| widths-alternating-1 | 2.43× / 3.27× | 2.06× / 2.48× | 2.15× / 2.40× | 2.31× / 2.23× | 2.15× / 2.37× | 8.94× / 10.99× |
| widths-shuffled-1 | 2.20× / 2.21× | 2.02× / 2.43× | 1.23× / 1.95× | 1.75× / 1.53× | 1.51× / 2.08× | 6.39× / 9.90× |
| widths-grouped-7 | 2.92× / 2.12× | 2.56× / 1.74× | 2.45× / 1.91× | 2.47× / 2.20× | 2.25× / 2.11× | 9.80× / 7.00× |
| widths-alternating-7 | 2.88× / 3.64× | 2.56× / 2.66× | 1.74× / 2.92× | 1.77× / 2.35× | 1.90× / 2.45× | 7.68× / 12.85× |
| widths-shuffled-7 | 3.42× / 3.45× | 4.31× / 3.19× | 2.41× / 2.26× | 2.98× / 2.89× | 2.72× / 2.58× | 17.42× / 12.24× |
| widths-grouped-8 | 3.80× / 3.36× | 3.43× / 2.80× | 2.11× / 2.32× | 2.56× / 2.47× | 2.31× / 2.38× | 15.74× / 11.16× |
| widths-alternating-8 | 3.37× / 3.45× | 2.72× / 2.72× | 2.36× / 2.35× | 2.45× / 2.45× | 2.36× / 2.37× | 11.46× / 11.34× |
| widths-shuffled-8 | 3.40× / 3.66× | 3.13× / 3.35× | 2.17× / 2.28× | 2.78× / 2.91× | 2.36× / 2.42× | 12.11× / 13.30× |
| widths-grouped-9 | 3.65× / 3.33× | 3.03× / 2.80× | 2.41× / 2.63× | 2.70× / 2.52× | 2.42× / 2.38× | 11.14× / 11.43× |
| widths-alternating-9 | 3.37× / 3.24× | 2.55× / 2.90× | 2.80× / 2.97× | 2.49× / 2.48× | 2.21× / 2.24× | 10.81× / 11.83× |
| widths-shuffled-9 | 2.66× / 2.64× | 2.43× / 2.42× | 1.94× / 1.80× | 2.28× / 2.17× | 1.94× / 1.98× | 9.43× / 10.13× |
| widths-grouped-10 | 3.17× / 3.14× | 2.69× / 2.53× | 2.41× / 2.49× | 2.42× / 2.37× | 2.12× / 2.35× | 12.39× / 10.97× |
| widths-alternating-10 | 3.26× / 3.18× | 2.67× / 2.56× | 2.59× / 2.46× | 2.52× / 2.45× | 2.13× / 2.12× | 11.43× / 10.68× |
| widths-shuffled-10 | 3.35× / 3.18× | 3.08× / 2.93× | 2.34× / 2.06× | 2.76× / 2.65× | 2.06× / 1.97× | 12.43× / 11.87× |
| widths-grouped-14 | 3.27× / 3.28× | 3.67× / 3.53× | 2.63× / 2.50× | 2.65× / 2.55× | 2.52× / 2.46× | 12.72× / 11.82× |
| widths-alternating-14 | 3.30× / 3.33× | 3.65× / 3.66× | 2.75× / 2.51× | 2.60× / 2.55× | 2.54× / 2.57× | 12.53× / 11.86× |
| widths-shuffled-14 | 3.48× / 3.39× | 4.19× / 3.92× | 2.62× / 2.41× | 2.96× / 2.80× | 2.56× / 2.54× | 13.30× / 12.90× |
| widths-grouped-16 | 2.77× / 2.71× | 3.72× / 3.62× | 1.97× / 1.91× | 4.78× / 4.93× | 2.62× / 2.53× | 10.05× / 9.98× |
| widths-alternating-16 | 2.78× / 2.84× | 3.79× / 3.79× | 1.99× / 2.02× | 4.79× / 4.91× | 2.68× / 2.70× | 9.80× / 10.22× |
| widths-shuffled-16 | 2.93× / 3.00× | 4.12× / 4.08× | 2.13× / 2.18× | 5.10× / 5.24× | 2.82× / 2.80× | 10.96× / 11.34× |

</details>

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
./build.sh build //bench:rason_bench
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers

save_reader() {
  git worktree add --detach "../compact-$1" "$2"
  (cd "../compact-$1" && ./build.sh build //bench:rason_bench)
  cp "../compact-$1/bazel-bin/bench/rason_bench" "build/$1"
}

save_reader intblocks da18829
save_reader biased a9eae60
save_reader earlyend e16ba14
save_reader finish 3c3f24c
save_reader front 162c3a0
save_reader range 24080c8
save_reader frontrow eb181cd
save_reader endrow 2d3e6bd
save_reader finishrow fec330e
cmp build/finishrow bazel-bin/bench/rason_bench
```

The selected benchmark binary matched the final build byte for byte.
Pick available logical CPUs on other machines.
The original measurements ran both seeds concurrently, with several
suites overlapping. The examples run sequentially.

### Guarded elapsed time

The runner rejects measurements above 16 busy logical CPUs or below
75% child CPU share. The timeout applies to each sample. Earlier
attempts for nonselected readers timed out or were interrupted when
their CPU assignments overlapped. They were restarted separately.
Only complete reports appear in [results](results/).

```bash
measure_pair() {
  local candidate=$1 label=$2 suite=$3 cpu=$4 cycles=$5
  python3 bench/scans.py "--$suite" --before build/biased --candidate "build/$candidate" \
    --cycles "$cycles" --ms 30 --cpu "$cpu" --seed 42 --max-busy 16 --busy-timeout 120 \
    --out "build/$label-$suite-42.json"
  python3 bench/scans.py "--$suite" --before build/biased --candidate "build/$candidate" \
    --cycles "$cycles" --ms 30 --cpu "$((cpu+1))" --seed 8259 --reverse --max-busy 16 --busy-timeout 120 \
    --out "build/$label-$suite-8259.json"
}
for tag in earlyend range frontrow; do
  measure_pair "$tag" "$tag" tails 18 4
done
for suite in tails widths compact; do
  measure_pair finishrow finishrow "$suite" 26 4
done
measure_pair finishrow retest tails 8 6
python3 bench/peers.py --polygon --cycles 3 --ms 40 --cpu 8 --seed 42 \
  --max-busy 16 --busy-timeout 120 --out build/finishrow-polygon-42.json
python3 bench/peers.py --polygon --cycles 3 --ms 40 --cpu 9 --seed 8259 --reverse \
  --max-busy 16 --busy-timeout 120 --out build/finishrow-polygon-8259.json
```

### Counter runs

```bash
# File prefix, suite, baseline, candidate, pairs, iterations, first CPU, file suffix
compare_readers() {
  for seed in 42 8259; do
    cpu=$7
    if [ "$seed" = 8259 ]; then cpu=$((cpu + 1)); fi
    python3 bench/counters.py "--$2" --before "build/$3" --candidate "build/$4" \
      --pairs "$5" --iterations "$6" --cpu "$cpu" --seed "$seed" >"build/$1-$8-$seed.csv"
  done
}
for pair in "recheck intblocks biased" "earlyend biased earlyend" "finish biased finish" \
    "front biased front" "range biased range" "frontrow biased frontrow" \
    "endrow biased endrow" "finishrow biased finishrow"; do
  read -r tag old new <<< "$pair"
  compare_readers "$tag" tails "$old" "$new" 6 60 6 tails
  compare_readers "$tag" compact "$old" "$new" 6 100 8 compact
  compare_readers "$tag" widths "$old" "$new" 6 100 10 widths
done
for tag in earlyend range frontrow finishrow; do
  compare_readers "$tag" tails intblocks "$tag" 6 60 20 previous
  compare_readers "$tag" blends biased "$tag" 6 100 22 blends
  compare_readers "$tag" tails biased "$tag" 20 80 2 repeat
  compare_readers "$tag" compact biased "$tag" 20 100 4 sweep
  compare_readers "$tag" integers biased "$tag" 20 100 14 large
  compare_readers "$tag" widths biased "$tag" 20 100 16 distribution
done
for tag in frontrow finishrow; do
  compare_readers "$tag" cutoffs biased "$tag" 6 60 24 cutoffs
done
# Use the selected Rason executable for both Direct and Index.
cmp build/finishrow bazel-bin/bench/rason_bench
for seed in 42 8259; do
  cpu=12
  if [ "$seed" = 8259 ]; then cpu=13; fi
  python3 bench/counters.py --rotate --iterations 30 --cpu "$cpu" --seed "$seed" >"build/finishrow-canada-$seed.csv"
  python3 bench/counters.py --rotate --widths --iterations 30 --cpu "$cpu" --seed "$seed" >"build/finishrow-widthpeers-$seed.csv"
done
```

## Audit the saved results

These checks require the pinned corpus. They audit all 104 CSV files
(45,870 rows) and all 16 timing reports without running the drivers.
The [timing auditor](report.py) recomputes output digests, elapsed
ratios and throughput. The [counter auditor](counters.py) checks
digests and row order within each run.

```bash
set -e
for suite in tails widths compact; do
  python3 bench/report.py bench/results/finishrow-"$suite"-*.json
done
python3 bench/report.py bench/results/retest-tails-*.json
for tag in earlyend range frontrow; do
  python3 bench/report.py bench/results/"$tag"-tails-*.json
done
python3 bench/report.py --throughput bench/results/finishrow-polygon-*.json
for file in bench/results/{recheck,earlyend,finish,front,range,frontrow,endrow,finishrow}-*.csv; do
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
    distribution) args=(--widths --pairs 20) ;;
    widthpeers) args=(--widths --rotate) ;;
    *) args=("--$suite" --pairs 6) ;;
  esac
  python3 bench/counters.py "${args[@]}" --seed "$seed" --audit "$file"
done
```
