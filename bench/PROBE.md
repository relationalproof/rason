# Direct decoding of long JSON decimals

In the [signed precision sweep](#precision-and-sign), Rason `01f9770`
decoded negative fractions with 19 decimal places at **1.89–1.94×**
the throughput of `72cc8f3`. All 24 paired measurements favored the new
reader. Throughput rose from 1,269 to 2,466 MB/s in the first run and
from 1,384 to 2,619 MB/s in the second. Positive fractions at that
width gained only 3%. The difference
comes from removing an early fallback triggered by the extra minus sign.

With alternating signs and 20, 24, 28, 29, 30 or 60 fractional digits,
the throughput ratios were **1.33–1.38×**. These are generated numbers
with magnitude below one. Widths outside the lookahead can still
regress. At 62 places the second run lost 6–7% with a single sign.

The improvement is specific to decimal conversion. Short inputs can
cost more, and the Canada counter runs do not show a consistent
cycle improvement over the previous revision. This test decodes
typed coordinates. For full DOM measurements see the
[separate comparison](COORDINATES.md).

## How it works

A delimiter after `0.` and 19 digits sits at byte offset 21. A leading
minus moves it to 22, past the old cutoff. The [direct reader](../src/number/fixed.rt)
now allows the extra byte for `-0.`. It also stops the scalar fraction
loop at the known boundary, lets the variable-width SIMD reduction
finish exact groups of eight and checks for an exponent with a single
ASCII case fold.

When a fraction has more digits, the reader keeps 19 coefficient
digits and checks every remaining byte. Let the retained integer
be `a`, with `p` places after the point. The exact unsigned magnitude
is in the interval

```text
[a / 10^p, (a + 1) / 10^p)
```

Rounding to nearest is monotone. When both endpoints convert to the
same binary64 bits, those bits are valid for the whole interval. The
reader applies the sign last. If either endpoint conversion is
uncertain or the answers differ, it restarts at the original cursor
using the general number parser.

For example, `0.50000000000000005551` and `0.50000000000000005552`
share the same retained prefix. They lie on opposite sides of a
rounding midpoint. The [regression tests](../src/typed_tests.rt)
check that both reach the fallback and produce neighboring bit
patterns. They also inject punctuation into each of 42 possible
suffix positions and check exponent handling around both block ends.

The [lookahead](../proofs/Boundary.antt) locates a byte outside
`'-'..='9'`. That range includes punctuation, so the grammar still
checks all bytes. A second SIMD load is possible only after a full
first block and with at least 64 bytes available. The delimiter
must fit within the lookahead. For `0.` followed by 61 digits the
delimiter sits at offset 63. For `-0.` and the same fraction it
sits at 64. The latter uses the full parser, as do both signs at 62
places. Inputs shorter than 32 bytes retain the short-slice path.

The [AnTT loop invariant](../proofs/Invariants.antt) and
[proof](../proofs/Lib.antt) establish the integer interval, the
fractional digit count and the automaton state. The
[proof boundary](../CONFORMANCE.md#proof-boundary) explains where
the implementation still relies on bitwise tests. The independent
[integer oracle](check_floats.py) checked **1,875,586 signed values**
per Rason reader, including 1.5 million midpoint neighbors and dense
fractions through 62 places. The stress run separately reconstructs
all 1,081,344 components in the two precision sweeps using integer
arithmetic. Both Rason readers and the timing reference matched those
bits. All seven drivers matched on 20 generated polygons.

## Revision comparisons

Each throughput column divides the new median input MB/s by the old
median on logical CPU 8 of a shared Ryzen AI MAX+ 395. A value above
1.00× favors Rason `01f9770` over `72cc8f3`. Each workload has 12
paired rounds per run, alternating which binary ran first. Run 8259
reversed the starting order and changed the seed. Wins count faster
pairs across both runs.

The last five columns summarize separate Linux perf runs with six
alternating pairs per workload on each CPU. A used CPU 13 and seed
42. B used CPU 10 and seed 8259. Each row in the CSV covers a whole
process with setup, warmup and 60 iterations. Percentages are changes
in median user-space event counts. Negative means fewer instructions
or cycles. The final column counts pairs with fewer cycles.
The counter runs took place on a busy host. Even the same fixture
with stable instruction counts can have different cycle counts across
runs. Only the precision suite has a complete set of guarded timings.

### Precision and sign

The [generator](scans.py) uses 16,384 components per polygon. Within
each seed the fractions share their leading digits across widths.
Each width has three versions with identical magnitudes. The alternating
version has a positive first component and a negative second component
in every pair. This isolates the cost of the minus sign and the extra
byte it occupies.

The [first timing run](results/probe-precision-42.json) and
[reverse-order run](results/probe-precision-8259.json) use the same
inputs as the [A](results/probe-precision-42.csv) and
[B](results/probe-precision-8259.csv) counter archives.

| Places and sign | 42 | 8259 | Wins | Instr. A | Instr. B | Cycles A | Cycles B | Fewer cycles |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 17 positive | 1.05× | 1.04× | 21/24 | −5.3% | −5.3% | −3.6% | −5.0% | 10/12 |
| 17 negative | 1.05× | 1.04× | 22/24 | −4.5% | −4.5% | −0.4% | −1.5% | 7/12 |
| 17 alternating | 1.04× | 1.04× | 19/24 | −4.9% | −4.9% | <0.1% | −0.7% | 7/12 |
| 18 positive | 1.05× | 1.05× | 24/24 | −5.1% | −5.1% | −3.7% | +0.4% | 9/12 |
| 18 negative | 1.01× | 1.04× | 19/24 | −4.4% | −4.3% | −0.5% | −0.1% | 7/12 |
| 18 alternating | 1.00× | 1.04× | 18/24 | −4.7% | −4.7% | <0.1% | −0.5% | 7/12 |
| 19 positive | 1.03× | 1.03× | 20/24 | −4.9% | −4.9% | −2.4% | −1.4% | 12/12 |
| 19 negative | 1.94× | 1.89× | 24/24 | −47.8% | −47.9% | −49.0% | −50.1% | 12/12 |
| 19 alternating | 1.48× | 1.50× | 24/24 | −33.0% | −33.0% | −35.0% | −33.8% | 12/12 |
| 20 positive | 1.33× | 1.35× | 24/24 | −31.1% | −31.1% | −34.0% | −32.8% | 12/12 |
| 20 negative | 1.34× | 1.35× | 24/24 | −30.9% | −30.9% | −34.0% | −32.8% | 12/12 |
| 20 alternating | 1.36× | 1.38× | 24/24 | −31.0% | −31.0% | −34.4% | −31.3% | 11/12 |
| 24 positive | 1.37× | 1.36× | 24/24 | −30.2% | −30.2% | −33.7% | −32.9% | 12/12 |
| 24 negative | 1.34× | 1.37× | 24/24 | −29.5% | −29.5% | −32.3% | −33.6% | 12/12 |
| 24 alternating | 1.37× | 1.37× | 24/24 | −29.8% | −29.9% | −33.4% | −33.3% | 12/12 |
| 28 positive | 1.36× | 1.38× | 24/24 | −27.8% | −27.8% | −32.7% | −22.1% | 12/12 |
| 28 negative | 1.36× | 1.34× | 24/24 | −27.1% | −27.1% | −35.5% | −29.3% | 10/12 |
| 28 alternating | 1.37× | 1.37× | 24/24 | −27.4% | −27.5% | −32.4% | −24.0% | 12/12 |
| 29 positive | 1.35× | 1.35× | 24/24 | −27.4% | −27.4% | −30.1% | −50.1% | 12/12 |
| 29 negative | 1.37× | 1.32× | 23/24 | −25.1% | −25.1% | −32.6% | −24.2% | 12/12 |
| 29 alternating | 1.33× | 1.34× | 22/24 | −26.2% | −26.3% | −31.7% | −27.6% | 12/12 |
| 30 positive | 1.32× | 1.33× | 24/24 | −25.4% | −25.5% | −28.8% | −23.3% | 12/12 |
| 30 negative | 1.36× | 1.34× | 24/24 | −24.8% | −24.9% | −31.4% | −24.3% | 12/12 |
| 30 alternating | 1.33× | 1.33× | 24/24 | −25.1% | −25.2% | −32.0% | −23.4% | 12/12 |
| 60 positive | 1.40× | 1.48× | 24/24 | −24.0% | −24.1% | −30.0% | −27.4% | 12/12 |
| 60 negative | 1.34× | 1.40× | 24/24 | −23.5% | −23.6% | −29.0% | −26.1% | 12/12 |
| 60 alternating | 1.36× | 1.38× | 24/24 | −23.8% | −23.8% | −29.8% | −27.3% | 12/12 |
| 61 positive | 1.35× | 1.45× | 24/24 | −23.7% | −23.8% | −28.3% | −16.2% | 12/12 |
| 61 negative | 1.04× | 1.02× | 12/24 | +1.4% | +1.4% | +0.3% | −3.3% | 6/12 |
| 61 alternating | 1.16× | 1.13× | 23/24 | −11.1% | −11.2% | −12.3% | −16.1% | 10/12 |
| 62 positive | 1.01× | 0.94× | 9/24 | +1.4% | +1.4% | <0.1% | −11.8% | 7/12 |
| 62 negative | 1.00× | 0.93× | 8/24 | +1.3% | +1.3% | +2.5% | −0.2% | 5/12 |
| 62 alternating | 1.00× | 0.99× | 6/24 | +1.3% | +1.3% | −1.9% | +0.3% | 5/12 |

The [load guard](load_guard.py) retried samples when average host
activity exceeded 16 busy CPUs or the child process received less than
75% CPU share. Each timed process warmed up once and targeted 40 ms of
work. The precision runs retried 57 and 19 samples respectively.
Calibration, input loading and reference checks occurred outside the
timer. The guard cannot remove all scheduling and clock variation.

### Short, mixed and fallback controls

The [previous width sweep](SHORT.md#comparing-rason-revisions) holds
the integer parts and signs fixed. Its integer parts range from −90
through 90. The six-digit control shares values with the exponent
and long-fraction controls. The latter adds 32 trailing zeros.
The mixed inputs sample seven or seventeen widths. The Canada files
contain the same geometry with different decimal spellings.

The [A](results/probe-tails-42.csv) and [B](results/probe-tails-8259.csv)
counter archives cover all 25 controls. The 17-digit input saved
4.9% of instructions in each run. Short fractions cost more. Widths
1–7 each required 2.8% more instructions, and the six-digit control
needed 5.6–6.5% more cycles. The long-fraction control saved 26–28%
of cycles. We did not get a complete timing run for these controls.
We stopped after sustained host contention with 13 of 25 workloads
complete in the first run. All seven short widths had lower throughput
in that partial run. We excluded the incomplete timings from the tables.
The [earlier throughput comparison](SHORT.md) applies to the previous reader.

| Input or fractional digits | Instr. A | Instr. B | Cycles A | Cycles B | Fewer cycles |
|---|---:|---:|---:|---:|---:|
| Serde Canada | +0.8% | +0.8% | −2.0% | +1.8% | 5/12 |
| sonic-rs Canada | +0.9% | +0.9% | +21.1% | −2.5% | 4/12 |
| Integer | −2.7% | −2.7% | −2.8% | −3.4% | 10/12 |
| Six-digit control | +2.8% | +2.8% | +5.6% | +6.5% | 2/12 |
| Exponent | +0.3% | +0.3% | −0.6% | +1.7% | 6/12 |
| Long fraction | −25.9% | −25.9% | −28.1% | −26.4% | 12/12 |
| 1 | +2.8% | +2.8% | −1.1% | +12.3% | 3/12 |
| 2 | +2.8% | +2.8% | +5.8% | +6.0% | 3/12 |
| 3 | +2.8% | +2.8% | +6.2% | +4.6% | 3/12 |
| 4 | +2.8% | +2.8% | +20.2% | −3.9% | 3/12 |
| 5 | +2.8% | +2.8% | +1.0% | +4.0% | 5/12 |
| 6 | +2.8% | +2.8% | +11.4% | +6.2% | 4/12 |
| 7 | +2.8% | +2.8% | +11.1% | +14.3% | 3/12 |
| 8 | +2.3% | +2.3% | +6.2% | +0.8% | 5/12 |
| 9 | +0.7% | +0.7% | +16.5% | −3.1% | 5/12 |
| 10 | +0.7% | +0.7% | +2.8% | +20.2% | 5/12 |
| 11 | +0.7% | +0.7% | −4.0% | +13.1% | 4/12 |
| 12 | +0.7% | +0.7% | +2.8% | −14.8% | 7/12 |
| 13 | +0.7% | +0.7% | +14.8% | −2.7% | 3/12 |
| 14 | +0.7% | +0.7% | +4.4% | +15.5% | 5/12 |
| 15 | +0.7% | +0.7% | +11.5% | +4.4% | 6/12 |
| 16 | +0.7% | +0.7% | +1.8% | −10.4% | 5/12 |
| 17 | −4.9% | −4.9% | −1.8% | −14.9% | 8/12 |
| Mixed (7 widths) | +0.2% | +0.2% | +4.1% | −0.8% | 2/12 |
| Mixed (17 widths) | +1.1% | +1.1% | +4.3% | −15.4% | 6/12 |

The timing and counter runs used different CPU cores and experienced
different host contention. In particular, the sonic-rs Canada cycle
medians moved in opposite directions (+21.1% and −2.5%) with similar
instruction counts. A repeated count of instructions is useful for
tracking extra work. It cannot establish an elapsed speedup.

### Canada driver counters

The two Canada fixtures describe the same geometry. Each [driver](POLYGON.md#what-each-driver-does)
takes a complete document with a known schema and collects 111,126
binary64 values into a contiguous vector. The [reference check](polygon.py)
compared all 889,008 output bytes per file before collecting counters.

Each cell shows the median of seven observations in **millions of
user-space cycles**. On [CPU 13](results/probe-peers-13.csv) and
[CPU 10](results/probe-peers-10.csv) each driver occupied each position
in the order once. Each process ran 60 iterations plus warmup, as in the revision comparison.
Direct and Indexed are Rason paths. The serde_json driver enables
`float_roundtrip`. simd-json restores its mutable input per iteration.
simdjson uses a reusable On-Demand parser with padded input. Go decodes
a nested result before flattening it.

| File | CPU | Direct | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Serde Canada | 13 | 445.2 | 1,070.1 | 1,401.5 | 696.7 | 872.3 | 888.6 | 4,377.7 |
| sonic-rs Canada | 13 | 453.8 | 1,055.6 | 1,078.8 | 636.6 | 919.8 | 861.9 | 5,157.6 |
| Serde Canada | 10 | 320.5 | 892.5 | 1,244.5 | 701.7 | 870.1 | 861.4 | 5,085.0 |
| sonic-rs Canada | 10 | 477.9 | 1,055.6 | 1,090.3 | 681.7 | 920.9 | 896.5 | 5,232.1 |

Direct had the lowest median cycle count in all four comparisons.
This measures CPU work for extracting coordinates from these files.
We have no new seven-driver elapsed timings for this revision.
The [previous throughput results](SHORT.md) use an older Rason binary.

## Reproduce

Use the [polygon toolchain](POLYGON.md#reproduce) and select available
logical CPUs. The commands use the measurement host's CPU numbers.
The perf commands require access to user-space performance counters.

```sh
git worktree add --detach ../rason-before-probe 72cc8f3
(cd ../rason-before-probe && ./build.sh build //bench:rason_bench)
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --peers --stress
before=../rason-before-probe/bazel-bin/bench/rason_bench
for suite in precision tails; do
  for seed in 42 8259; do
    cpu=13
    if [ "$seed" = 8259 ]; then cpu=10; fi
    python3 bench/counters.py --cpu "$cpu" --iterations 60 --pairs 6 "--$suite" --before "$before" --seed "$seed" >"build/probe-$suite-$seed.csv"
  done
done
for cpu in 13 10; do
  python3 bench/counters.py --rotate --cpu "$cpu" --iterations 60 >"build/probe-peers-$cpu.csv"
done
for suite in precision tails polygon; do
  for seed in 42 8259; do
    set -- --ms 40 --cpu 8 --max-busy 16 --busy-timeout 180 --seed "$seed"
    if [ "$seed" = 8259 ]; then set -- "$@" --reverse; fi
    if [ "$suite" = polygon ]; then
      python3 bench/peers.py --polygon --cycles 2 "$@" --out "build/probe-polygon-$seed.json"
    else
      python3 bench/scans.py "--$suite" --before "$before" --cycles 6 "$@" --out "build/probe-$suite-$seed.json"
    fi
  done
done
```

To verify the archived data, run the following commands without perf
or the benchmark binaries. Replace `bench/results/` with `build/` to
audit a local run.

```sh
for suite in precision tails; do
  for seed in 42 8259; do
    python3 bench/counters.py "--$suite" --pairs 6 --seed "$seed" --audit "bench/results/probe-$suite-$seed.csv"
  done
done
for cpu in 13 10; do
  python3 bench/counters.py --rotate --audit "bench/results/probe-peers-$cpu.csv"
done
python3 bench/report.py bench/results/probe-precision-*.json
```
