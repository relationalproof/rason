# Sign order and decimal decoding

Rason `b4162a2` recovered the short-decimal throughput lost in the
[long decimal change](PROBE.md). Compared with `99cb025`, Direct read
**24–35% more input per second** on generated coordinates with randomly
signed integer parts and one to seven fractional digits. It won 110
of 112 paired rounds at those widths. The two Canada files
showed little consistent change in direct coordinate extraction.

## Cross-library throughput

Both Canada documents describe the same geometry using different
decimal spellings. Each [driver](POLYGON.md#what-each-driver-does)
receives a complete document with a known schema and returns one
contiguous vector of 111,126 binary64 coordinates. All seven drivers
matched the reference on every output byte in both files. This task
measures coordinate extraction. [DOM construction and traversal](COORDINATES.md)
are measured separately.

The [first run](results/compact-polygon-42.json) and
[reverse run](results/compact-polygon-8259.json) rotated seven drivers
twice per file. The cells show median input MB/s across 14 rounds.
Direct and Indexed are Rason paths.

| File | Run | Direct | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 42 | 2,533.1 | 952.3 | 688.1 | 1,783.4 | 1,060.9 | 1,008.3 | 234.4 |
| sonic-canada | 42 | 2,237.1 | 897.6 | 891.4 | 1,776.1 | 1,040.7 | 1,000.5 | 217.5 |
| serde-canada | 8259 | 2,521.7 | 965.8 | 687.3 | 1,799.6 | 1,096.6 | 1,031.8 | 232.8 |
| sonic-canada | 8259 | 2,296.3 | 942.9 | 903.5 | 1,808.4 | 1,058.9 | 1,042.5 | 233.6 |

Direct delivered 1.26–1.42× the median throughput of simdjson
On-Demand and won 55 of 56 pairs. It won all 56 pairs against each
of serde_json (2.51–3.68×), sonic-rs (2.15–2.39×), simd-json
(2.20–2.51×) and Go (9.83–10.83×). Only Go had any pairs at or
above 10× (37/56). Against serde_json the highest single ratio was
4.51×. Ratios compare drivers within the same file and run.

serde_json uses `float_roundtrip`. simd-json restores its mutable input
each iteration. simdjson reuses its parser and receives padded input.
Go decodes nested slices before flattening the output. A separate
negative-zero probe returned positive zero for sonic-rs. The other
drivers retained the sign.

## What changed

The [fixed-point reader](../src/number/fixed.rt) converts the leading
minus test to an offset of zero or one. That offset locates the first
digit. A 32-byte lookahead has room to check both initial bytes.
A leading `-0` adds one to the short path's 21-byte allowance because
the zero leaves room for 19 fractional digits. The grammar still
checks the decimal point and the digits. The long path retains the
[interval test](PROBE.md#how-it-works) and fallback.

The reader uses the sign to toggle bit 63 of the binary64 magnitude,
including zero. These operations avoid choosing between code paths
based on a randomly varying sign. The shared [whitespace scanner](../src/parser.rt)
also returns immediately for bytes above ASCII space. For all other
bytes it checks the four JSON whitespace characters.

The [native tests](../src/typed_tests.rt) mix both signs of zero across
lookahead widths, reject malformed signs and exercise all 256 bytes
after a comma before a negative number. The [integer oracle](check_floats.py)
independently checked all 589,824 components of the sign-order runs and
1,081,344 of the precision runs against both Rason readers and the
timing reference. The [proof boundary](../CONFORMANCE.md#proof-boundary)
describes which operations rely on tests, including sign application.

## Comparing revisions

Unless otherwise stated, the baseline is `99cb025`, with the same
benchmark executable as `01f9770`. Each throughput column divides
the new median input MB/s by the old median on the same bytes. The
runs use seeds 42 and 8259. Each input gets eight paired rounds per
run, alternating driver order. The second run reverses the starting
order. Wins count faster individual pairs across both runs.

The last four columns of the counter comparisons come from separate
Linux perf measurements. A used CPU 13 and seed 42. B used CPU 10
and seed 8259. Each used four alternating pairs of whole processes
including setup, warmup and 60 iterations. Percentages are changes
in median user-space event counts. Negative values mean fewer events.
Cycle counts can vary with host activity.

### Sign order

The [generator](scans.py) keeps all 16,384 magnitudes in order and
assigns exactly 8,192 minus signs, including possible negative zeros.
Grouped places the negatives in the second half. Alternating places a
minus on every second value. Shuffled permutes the signs with the
seeded generator. Each trio has identical input lengths. Widths share
the same leading digits. The last two columns show branch misses.

[Timing A](results/compact-signs-42.json) and
[timing B](results/compact-signs-8259.json) cover the same inputs as
[counter A](results/compact-signs-42.csv) and
[counter B](results/compact-signs-8259.csv).

| Order and places | 42 | 8259 | Wins | Instr. A | Instr. B | Misses A | Misses B |
|---|---:|---:|---:|---:|---:|---:|---:|
| grouped-1 | 0.99× | 1.02× | 11/16 | −5.4% | −5.4% | −0.5% | −0.1% |
| alternating-1 | 1.00× | 1.01× | 10/16 | −5.4% | −5.4% | +0.6% | +1.1% |
| shuffled-1 | 1.19× | 1.22× | 14/16 | −5.4% | −5.4% | −73.5% | −73.4% |
| grouped-6 | 1.02× | 1.03× | 13/16 | −5.1% | −5.1% | +0.9% | +0.4% |
| alternating-6 | 1.03× | 1.00× | 11/16 | −5.1% | −5.1% | +3.5% | +1.5% |
| shuffled-6 | 1.42× | 1.39× | 16/16 | −5.1% | −5.1% | −98.6% | −98.6% |
| grouped-8 | 1.05× | 1.03× | 14/16 | −5.1% | −5.1% | +0.8% | +1.8% |
| alternating-8 | 1.02× | 1.03× | 15/16 | −5.1% | −5.1% | +0.5% | +2.5% |
| shuffled-8 | 1.44× | 1.35× | 16/16 | −5.1% | −5.1% | −98.6% | −98.6% |
| grouped-15 | 1.01× | 1.04× | 10/16 | −4.5% | −4.5% | +5.4% | +5.3% |
| alternating-15 | 1.04× | 1.05× | 13/16 | −4.5% | −4.5% | +0.9% | +1.5% |
| shuffled-15 | 1.25× | 1.26× | 16/16 | −4.5% | −4.5% | −98.0% | −98.2% |
| grouped-19 | 1.04× | 1.00× | 11/16 | −4.4% | −4.4% | +1.7% | +3.7% |
| alternating-19 | 1.03× | 1.06× | 12/16 | −4.4% | −4.4% | +0.5% | +4.4% |
| shuffled-19 | 1.40× | 1.54× | 16/16 | −4.4% | −4.4% | −98.6% | −98.5% |
| grouped-20 | 1.02× | 1.03× | 13/16 | −3.9% | −3.9% | +8.0% | +10.9% |
| alternating-20 | 1.05× | 1.00× | 13/16 | −3.9% | −3.9% | +0.5% | +0.5% |
| shuffled-20 | 1.35× | 1.37× | 16/16 | −3.9% | −3.9% | −96.5% | −96.4% |

At six places, grouped and alternating signs gained 0–3%. Shuffling the
same signs yielded 39–42% more throughput and 16 wins in 16 pairs.
At 19 places the shuffled schedule gained 40–54%, also with 16 wins.
With shuffled signs at six places the median branch misses per process
fell from about 428,000 to 5,812 on CPU 13 and from 433,000 to 5,869
on CPU 10. With grouped signs both versions were already below 6,000.
The much smaller gains on Canada are consistent with its regular sign order.

### Short decimals and controls

These [fixtures](scans.py) hold integer parts in the range −90 through
90, including their signs, fixed across widths. Each width uses a prefix
of the same 17 digits. Mixed samples seven widths and mixed-all samples
all 17. The fixed, exponent and long controls encode the same values.
Long adds 32 trailing zeros to fixed. The Canada inputs come from
[Serde and sonic-rs](PEERS.md#shared-datasets).

[Timing A](results/compact-tails-42.json) and
[timing B](results/compact-tails-8259.json) accompany
[counter A](results/compact-tails-42.csv) and
[counter B](results/compact-tails-8259.csv). Here and in the precision
table the last two columns show cycles.

| Input | 42 | 8259 | Wins | Instr. A | Instr. B | Cycles A | Cycles B |
|---|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 1.01× | 0.99× | 10/16 | −4.2% | −4.2% | +0.8% | −0.3% |
| sonic-canada | 1.00× | 1.09× | 10/16 | −4.2% | −4.2% | +0.1% | −0.3% |
| integer | 1.23× | 1.23× | 16/16 | −6.9% | −6.9% | −18.6% | −19.0% |
| fixed | 1.24× | 1.23× | 16/16 | −4.7% | −4.7% | −19.2% | −18.0% |
| exponent | 1.02× | 1.02× | 14/16 | −2.4% | −2.4% | −1.1% | −0.9% |
| long | 1.19× | 1.21× | 15/16 | −2.2% | −2.3% | −18.3% | −18.4% |
| width-1 | 1.35× | 1.26× | 15/16 | −4.7% | −4.7% | −20.5% | −20.9% |
| width-2 | 1.24× | 1.24× | 15/16 | −4.7% | −4.7% | −19.2% | −20.1% |
| width-3 | 1.24× | 1.25× | 16/16 | −4.7% | −4.7% | −19.8% | −18.1% |
| width-4 | 1.24× | 1.24× | 16/16 | −4.7% | −4.7% | −21.7% | −20.6% |
| width-5 | 1.25× | 1.25× | 16/16 | −4.7% | −4.7% | −21.7% | −19.4% |
| width-6 | 1.25× | 1.25× | 16/16 | −4.7% | −4.7% | −19.7% | −20.2% |
| width-7 | 1.31× | 1.24× | 16/16 | −4.7% | −4.7% | −20.1% | −20.1% |
| width-8 | 1.23× | 1.25× | 16/16 | −4.7% | −4.7% | −19.4% | −20.3% |
| width-9 | 1.18× | 1.13× | 16/16 | −4.2% | −4.2% | −12.7% | −11.7% |
| width-10 | 1.10× | 1.13× | 16/16 | −4.2% | −4.2% | −12.1% | −12.9% |
| width-11 | 1.14× | 1.14× | 16/16 | −4.2% | −4.2% | −12.7% | −11.8% |
| width-12 | 1.14× | 1.13× | 16/16 | −4.2% | −4.2% | −11.6% | −10.7% |
| width-13 | 1.24× | 1.14× | 16/16 | −4.2% | −4.2% | −14.5% | −12.7% |
| width-14 | 1.17× | 1.13× | 15/16 | −4.2% | −4.2% | −12.0% | −11.6% |
| width-15 | 0.91× | 1.13× | 13/16 | −4.2% | −4.2% | −12.4% | −14.4% |
| width-16 | 1.14× | 1.15× | 16/16 | −4.2% | −4.2% | −12.4% | −12.5% |
| width-17 | 1.11× | 1.09× | 15/16 | −4.3% | −4.3% | −10.0% | −10.0% |
| mixed | 1.08× | 1.07× | 14/16 | −4.3% | −4.3% | −9.7% | −8.1% |
| mixed-all | 1.05× | 1.05× | 13/16 | −4.4% | −4.4% | −6.2% | −7.4% |

Widths 1–7 used 4.7% fewer instructions in both runs. The cycle
medians fell by 18–22%. Mixed-all improved by 5% in each timing run. The uniform 15-place results
disagreed (0.91× and 1.13×). We retained both runs. The Serde Canada
ratios stayed within 1% of parity after rounding. On sonic-rs Canada
one run was flat and one gained 9%.

### Long decimals

The [precision sweep](PROBE.md#precision-and-sign) uses fractions below
one. Signed alternates a positive value and a negative value. For each
width all three rows use the same magnitudes.

[Timing A](results/compact-precision-42.json) and
[timing B](results/compact-precision-8259.json) accompany
[counter A](results/compact-precision-42.csv) and
[counter B](results/compact-precision-8259.csv).

| Sign and places | 42 | 8259 | Wins | Instr. A | Instr. B | Cycles A | Cycles B |
|---|---:|---:|---:|---:|---:|---:|---:|
| positive-17 | 1.03× | 1.02× | 13/16 | −3.7% | −3.7% | −3.2% | −1.0% |
| negative-17 | 1.03× | 1.03× | 14/16 | −5.5% | −5.5% | −2.7% | −4.2% |
| signed-17 | 1.02× | 1.02× | 16/16 | −4.6% | −4.6% | −2.4% | −3.7% |
| positive-18 | 1.01× | 1.02× | 14/16 | −3.2% | −3.2% | −2.1% | −2.3% |
| negative-18 | 1.02× | 1.02× | 13/16 | −4.9% | −4.9% | −5.6% | −1.3% |
| signed-18 | 1.03× | 1.03× | 15/16 | −4.1% | −4.1% | −4.6% | −1.8% |
| positive-19 | 1.04× | 1.03× | 14/16 | −2.7% | −2.7% | −3.7% | −3.4% |
| negative-19 | 1.06× | 1.06× | 16/16 | −5.9% | −5.9% | −5.0% | −4.1% |
| signed-19 | 1.04× | 1.05× | 15/16 | −4.4% | −4.4% | −4.8% | −6.0% |
| positive-20 | 1.04× | 1.03× | 15/16 | −3.4% | −3.4% | −2.9% | −3.3% |
| negative-20 | 1.04× | 1.05× | 16/16 | −4.4% | −4.4% | −4.1% | −3.3% |
| signed-20 | 1.04× | 1.02× | 13/16 | −3.9% | −3.9% | −3.7% | −3.2% |
| positive-24 | 1.04× | 1.07× | 14/16 | −2.5% | −2.5% | −5.0% | −5.3% |
| negative-24 | 1.07× | 1.07× | 16/16 | −4.1% | −4.1% | −6.2% | −6.5% |
| signed-24 | 1.06× | 1.06× | 16/16 | −3.3% | −3.3% | −5.4% | −4.3% |
| positive-28 | 1.06× | 1.05× | 16/16 | −2.2% | −2.2% | −5.7% | −6.0% |
| negative-28 | 1.06× | 1.07× | 13/16 | −3.7% | −3.8% | −6.5% | −6.4% |
| signed-28 | 1.06× | 1.06× | 15/16 | −3.0% | −3.0% | −6.0% | −5.6% |
| positive-29 | 1.06× | 1.06× | 16/16 | −2.2% | −2.2% | −6.1% | −6.3% |
| negative-29 | 1.05× | 1.04× | 14/16 | −3.6% | −3.6% | −5.0% | −7.2% |
| signed-29 | 1.06× | 0.82× | 12/16 | −2.9% | −2.9% | −5.5% | −5.4% |
| positive-30 | 1.04× | 1.05× | 14/16 | −2.1% | −2.1% | −4.1% | −4.1% |
| negative-30 | 1.07× | 1.06× | 14/16 | −3.6% | −3.6% | −4.9% | −5.0% |
| signed-30 | 0.69× | 1.05× | 10/16 | −2.9% | −2.9% | −4.7% | −4.1% |
| positive-60 | 1.02× | 1.01× | 12/16 | −1.6% | −1.6% | −2.4% | −2.8% |
| negative-60 | 1.05× | 1.05× | 14/16 | −2.8% | −2.8% | −4.4% | −4.1% |
| signed-60 | 1.03× | 1.03× | 13/16 | −2.2% | −2.2% | −3.2% | −2.7% |
| positive-61 | 1.03× | 1.04× | 15/16 | −1.6% | −1.6% | −3.0% | −3.3% |
| negative-61 | 0.99× | 0.97× | 3/16 | −1.7% | −1.7% | +0.6% | +2.4% |
| signed-61 | 1.01× | 1.04× | 14/16 | −1.7% | −1.7% | −0.7% | −1.6% |
| positive-62 | 0.99× | 0.97× | 3/16 | −1.7% | −1.7% | +2.7% | +0.8% |
| negative-62 | 0.97× | 1.01× | 4/16 | −1.7% | −1.7% | +3.7% | +2.0% |
| signed-62 | 0.99× | 0.99× | 3/16 | −1.7% | −1.7% | +0.2% | +1.7% |

The 19-place negative case improved another 6% in both runs.
At 29 and 30 places with alternating signs the runs disagreed.
The slowest pair at 30 places fell to 0.59×. The other run had
a median throughput ratio of 1.05×. For negative inputs at 61
places and both signs at 62 the delimiter falls beyond the second
32-byte block. These still fall back, with some losses of 1–3%.

### Repeat on CPU 10

Given the variability at 29 and 30 places we repeated the entire
precision suite on CPU 10 with [seed 42](results/compact-repeat-42.json)
and [seed 8259](results/compact-repeat-8259.json). We kept the first results above.
On CPU 10 alternating signs at 29 and 30 places improved by 4–6%
and won all 32 pairs. The fallback losses persisted. The negative
61-place case and all three 62-place cases lost 1–3% in both runs.

### Comparison with the earlier short-decimal reader

The [first](results/compact-recovery-42.json) and
[reverse](results/compact-recovery-8259.json) runs use `72cc8f3`
as the baseline, before the longer lookahead and interval conversion.
The same short-decimal fixtures run against this executable directly.

| Input | 42 | 8259 | Wins |
|---|---:|---:|---:|
| serde-canada | 0.98× | 1.04× | 11/16 |
| sonic-canada | 1.01× | 1.04× | 11/16 |
| integer | 1.26× | 1.26× | 16/16 |
| fixed | 1.14× | 1.14× | 16/16 |
| exponent | 0.99× | 1.01× | 5/16 |
| long | 1.61× | 1.61× | 16/16 |
| width-1 | 1.15× | 1.16× | 15/16 |
| width-2 | 1.15× | 1.16× | 16/16 |
| width-3 | 1.21× | 1.16× | 15/16 |
| width-4 | 1.17× | 1.15× | 14/16 |
| width-5 | 1.17× | 1.16× | 15/16 |
| width-6 | 1.15× | 1.16× | 15/16 |
| width-7 | 1.15× | 1.16× | 16/16 |
| width-8 | 1.27× | 1.21× | 16/16 |
| width-9 | 1.14× | 1.12× | 16/16 |
| width-10 | 1.11× | 1.11× | 16/16 |
| width-11 | 1.11× | 1.12× | 16/16 |
| width-12 | 1.12× | 1.12× | 15/16 |
| width-13 | 1.03× | 1.12× | 15/16 |
| width-14 | 1.13× | 1.11× | 16/16 |
| width-15 | 1.12× | 1.12× | 16/16 |
| width-16 | 1.12× | 1.11× | 16/16 |
| width-17 | 1.21× | 1.22× | 16/16 |
| mixed | 1.07× | 1.08× | 16/16 |
| mixed-all | 1.00× | 1.05× | 12/16 |

The new reader won 106 of the 112 pairs at one through seven places,
with 15–21% higher throughput. The long control with 32 extra zeros
improved by 61% in both runs.

## Full document controls

The whitespace check is shared by several parsers. We therefore ran
the [array suite](ARRAYS.md#comparing-revisions) independently of
coordinate extraction. Each run compared equivalent output before
timing six alternating pairs per workload. Document indexes the
whole input and borrows strings. Value builds an owned tree. Both
retain the original number spelling without converting it to binary64.

The table gives the two median throughput ratios for the upstream
files and whitespace controls. The [first](results/compact-arrays-42.json)
and [reverse](results/compact-arrays-8259.json) archives include all
70 combinations of input and API.

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| serde-canada | 1.13× | 1.14× | 0.99× | 1.00× |
| sonic-canada | 1.13× | 1.16× | 1.01× | 1.01× |
| serde-citm_catalog | 1.00× | 1.01× | 1.00× | 1.00× |
| sonic-citm_catalog | 1.08× | 1.08× | 1.02× | 1.02× |
| serde-twitter | 1.09× | 1.09× | 1.00× | 1.00× |
| sonic-twitter | 0.99× | 1.10× | 1.00× | 1.00× |
| cpp-twitter | 1.08× | 1.08× | 1.00× | 1.00× |
| github | 1.01× | 1.01× | 1.00× | 0.99× |
| layout-compact | 1.05× | 1.06× | 1.00× | 1.01× |
| layout-spaces | 1.02× | 1.01× | 0.99× | 0.99× |
| layout-tabs | 0.98× | 0.97× | 0.97× | 0.98× |
| layout-mixed | 0.97× | 0.96× | 0.97× | 0.98× |
| padded-16384 | 0.93× | 0.95× | 1.02× | 1.01× |
| mixed-padding | 0.94× | 0.94× | 0.95× | 0.95× |

On Canada, Document gained 13–16% and won 24 of 24 pairs. Value stayed
within 1% of parity after rounding. Compact records gained 5–6% in
Document. The whitespace filter has a cost on heavy padding. Document
lost 5–7% on padded-16384. On mixed-padding Document lost 6% and Value
lost 5%. Both readers lost all 12 pairs on that input.

## Measurement and reproduction

The machine was a [shared Ryzen AI MAX+ 395](README.md#measured-environment).
All Rason builds used Rattle `3237c1496`, O3, whole-program optimization
and normal proof checking. Timings used logical CPU 8 with a separate
precision repeat on CPU 10. Each process warmed up once and targeted 30 ms of timed work for polygon
decoding and 20 ms for document parsing. Calibration, input loading
and reference checks happened outside the timer.

The [load guard](load_guard.py) retried samples above 16 busy CPUs
or below 75% child CPU share, with a 180-second timeout per sample.
Retries were 32 and 7 on tails, 2 and 7 on sign order, 12 and 3 on
Canada driver rotations, 11 and 33 on precision, and 14 and 4 against
the earlier short-decimal reader. Both the array suite and the repeat
on CPU 10 retried one sample in the first run and none in the second.
Contention and clock variation can still affect individual pairs.
The raw archives include all retained
samples and retry counts per input.

Follow the [polygon setup](POLYGON.md#reproduce) and choose available
CPU numbers. The last loop requires Linux user-space perf counters.

```sh
set -e
git worktree add --detach ../rason-probe 99cb025
git worktree add --detach ../rason-short 72cc8f3
for path in ../rason-probe ../rason-short; do
  (cd "$path" && ./build.sh build //bench:rason_bench)
done
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers
previous=../rason-probe/bazel-bin/bench/rason_bench
for suite in tails signs polygon precision recovery arrays repeat; do
  for seed in 42 8259; do
    cpu=8
    if [ "$suite" = repeat ]; then cpu=10; fi
    set -- --cpu "$cpu" --max-busy 16 --busy-timeout 180 --seed "$seed" --out "build/compact-$suite-$seed.json"
    if [ "$seed" = 8259 ]; then set -- "$@" --reverse; fi
    case "$suite" in
      polygon) python3 bench/peers.py --polygon --cycles 2 --ms 30 "$@" ;;
      recovery) python3 bench/scans.py --tails --before ../rason-short/bazel-bin/bench/rason_bench --cycles 4 --ms 30 "$@" ;;
      repeat) python3 bench/scans.py --precision --before "$previous" --cycles 4 --ms 30 "$@" ;;
      arrays) python3 bench/scans.py --arrays --before "$previous" --cycles 3 --ms 20 "$@" ;;
      *) python3 bench/scans.py "--$suite" --before "$previous" --cycles 4 --ms 30 "$@" ;;
    esac
  done
done
for suite in signs tails precision; do
  for seed in 42 8259; do
    cpu=13
    if [ "$seed" = 8259 ]; then cpu=10; fi
    python3 bench/counters.py "--$suite" --before "$previous" --seed "$seed" --cpu "$cpu" --iterations 60 --pairs 4 >"build/compact-$suite-$seed.csv"
  done
done
```

Audit the committed data without the benchmark binaries or perf.
For a local run set `dir=build`.

```sh
set -e
dir=bench/results
for suite in signs tails precision recovery arrays repeat; do
  python3 bench/report.py "$dir"/compact-"$suite"-*.json
done
python3 bench/report.py --throughput "$dir"/compact-polygon-*.json
for driver in indexed serde simdjson sonic simd go; do
  python3 bench/report.py --reference "$driver" "$dir"/compact-polygon-*.json
done
for suite in signs tails precision; do
  for seed in 42 8259; do
    python3 bench/counters.py "--$suite" --seed "$seed" --pairs 4 --audit "$dir/compact-$suite-$seed.csv"
  done
done
```
