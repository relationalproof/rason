# Decoding large integers to binary64

Rason Direct `d7a232c` used **56–69% fewer user-space CPU cycles**
than `b4ab894` on six generated polygon inputs whose integer
magnitudes exceed `2^53`. Those cases include both 16-digit and
20-digit numbers. The new reader used fewer cycles in all 72 paired
measurements across two seeds. The output type matters. This is
[typed coordinate extraction](POLYGON.md) into one contiguous vector
of doubles. The benchmark does not measure decoding to an integer
type, DOM construction, writing or arbitrary JSON.

These are hardware counts on a busy shared host. The guarded
wall-clock comparison did not complete, so we do not report an
elapsed-time speedup or MB/s for this revision.

## Where the savings come from

The [fixed-point reader](../src/number/fixed.rt) used to discard
the accumulated integer and parse the token a second time when the
magnitude exceeded `2^53`. It also abandoned the accumulator before
the twentieth digit. Now it checks multiplication and addition when
a further digit could overflow `u64`. For larger magnitudes and
exponents it can still restart at the original cursor.

Without a decimal scale, the reader can round the complete coefficient
directly. It shifts the top bit to position 63, keeps 53 bits and
uses the remaining 11 to decide whether to round up. A remainder of
1,024 is an exact tie, so the low bit of the retained significand
decides. For example, 9,007,199,254,740,993 rounds down to
9,007,199,254,740,992 while 9,007,199,254,740,995 rounds up to
9,007,199,254,740,996. Rounding before dividing by a decimal scale
could give a different answer, so the optimization only applies
to integer tokens.

[AnTT](../proofs/Fixed.antt) checks the normalized leading bit, the
significand bounds, distance to the nearest integer and even parity
at ties. Exponent assembly, sign and integration with token parsing
are tested. See the [proof boundary](../CONFORMANCE.md#proof-boundary).
The [integer oracle](check_floats.py) checks 198 signed midpoint
neighbors from the `2^53` binade through `2^63`, including a carry
to `2^64`. All seven readers matched the oracle on 147,456 components
in the two sweeps, including their signs.

## Revision comparison

Each [generated input](scans.py) contains 8,192 components. The
magnitude ranges are inclusive. Most inputs alternate signs. To keep
all numbers in the common signed or unsigned 64-bit domain, the
last two size ranges use positive values only. The simd-json driver
rejected an exploratory input containing negative magnitudes greater
than `2^63`. The [Rason tests](../src/typed_tests.rt) cover both signs
up to `u64::MAX` and the fallback beyond it.

| Input | Magnitudes |
|---|---|
| digits-15 | 10¹⁴ through 10¹⁵ − 1 |
| exact-16 | 10¹⁵ through 2⁵³ |
| large-16 | 2⁵³ + 1 through 10¹⁶ − 1 |
| digits-17 | 10¹⁶ through 10¹⁷ − 1 |
| digits-18 | 10¹⁷ through 10¹⁸ − 1 |
| signed-19 | 10¹⁸ through 2⁶³ − 1 |
| unsigned-19 | 2⁶³ through 10¹⁹ − 1 |
| digits-20 | 10¹⁹ through 2⁶⁴ − 1 |
| near-53 | 2⁵³ − 4,096 through 2⁵³ + 4,095 |

The [A run](results/wide-integers-42.csv) used seed 42 on logical
CPU 13. [B](results/wide-integers-8259.csv) used seed 8259 on CPU 12.
Each ran six pairs per input and alternated the starting revision.
Percentages compare the two medians. Negative values mean less work.
The last column counts pairs with fewer cycles on the new reader.

| Input | Instructions A | Instructions B | Cycles A | Cycles B | Fewer cycles |
|---|---:|---:|---:|---:|---:|
| digits-15 | +0.7% | +0.7% | −9.5% | −12.5% | 12/12 |
| exact-16 | +0.7% | +0.7% | −7.7% | −8.9% | 12/12 |
| large-16 | −63.3% | −63.4% | −68.7% | −69.0% | 12/12 |
| digits-17 | −58.7% | −58.6% | −63.7% | −61.4% | 12/12 |
| digits-18 | −56.2% | −56.2% | −61.0% | −59.9% | 12/12 |
| signed-19 | −55.8% | −55.8% | −59.4% | −60.7% | 12/12 |
| unsigned-19 | −55.7% | −55.7% | −58.1% | −59.5% | 12/12 |
| digits-20 | −54.3% | −54.3% | −56.3% | −57.3% | 12/12 |
| near-53 | −47.4% | −46.7% | −51.8% | −51.3% | 12/12 |

At 15 digits and on the exact side of the 16-digit boundary, the
new code executed 0.7% more instructions. Clock and contention
effects can change the cycle estimates. The large drop in both
metrics begins above the exact-integer limit.

## Cross-library comparison

Each [driver](POLYGON.md#what-each-driver-does) ran once in each
of seven positions. Entries are median user-space cycles for the
column divided by the median for Direct. **Above 1× favors Direct**.
The values are [A](results/wide-peers-42.csv) and
[B](results/wide-peers-8259.csv), in that order. The CSV files
also include instructions, branches, misses and input, output and
binary hashes.

| Input | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| digits-15 | 2.22× / 2.19× | 1.77× / 1.72× | 2.52× / 2.42× | 1.52× / 1.51× | 1.73× / 1.73× | 9.88× / 9.41× |
| exact-16 | 2.12× / 2.06× | 1.75× / 1.73× | 2.52× / 2.48× | 1.21× / 1.23× | 1.72× / 1.70× | 10.01× / 9.64× |
| large-16 | 2.61× / 2.68× | 1.54× / 1.51× | 2.41× / 2.41× | 1.06× / 1.07× | 1.54× / 1.56× | 8.49× / 8.66× |
| digits-17 | 2.10× / 2.13× | 1.54× / 1.53× | 2.39× / 2.42× | 1.09× / 1.05× | 1.52× / 1.50× | 8.79× / 8.79× |
| digits-18 | 1.89× / 1.95× | 1.54× / 1.53× | 2.48× / 2.44× | 1.12× / 1.12× | 1.52× / 1.51× | 8.75× / 8.33× |
| signed-19 | 1.86× / 1.85× | 1.50× / 1.52× | 2.43× / 2.43× | 1.10× / 1.09× | 2.13× / 2.19× | 8.25× / 8.17× |
| unsigned-19 | 1.86× / 1.83× | 1.44× / 1.46× | 2.49× / 2.40× | 1.10× / 1.06× | 2.15× / 2.04× | 7.85× / 7.56× |
| digits-20 | 1.75× / 1.81× | 1.40× / 1.41× | 4.62× / 4.68× | 1.07× / 1.06× | 2.01× / 2.02× | 7.76× / 7.82× |
| near-53 | 2.12× / 2.15× | 1.37× / 1.36× | 2.19× / 2.16× | 0.94× / 0.98× | 1.31× / 1.33× | 7.26× / 7.23× |

On the six inputs entirely above `2^53`, serde_json used 1.40–1.54×
the median cycles of Direct. The closest external competitor was
sonic-rs at 1.05–1.12×. The `near-53` mixture reversed that result.
There sonic-rs used 2–6% fewer cycles than Direct, although Direct
still halved the cycles of the previous Rason reader.

## Controls

The [short controls A](results/wide-tails-42.csv) and
[B](results/wide-tails-8259.csv) show a cost of 0.8% more instructions
on both Canada documents. The cycle changes ranged from −2.6% to
+1.2%. Neither file shows a clear speedup. Exponent inputs used
1.0–4.5% more cycles. They still use the general converter.

The [coefficient controls A](results/wide-coefficients-42.csv) and
[B](results/wide-coefficients-8259.csv) hold 16 significant digits
constant and vary the position of the decimal point. They include
coefficients below or equal to `2^53`, above it, grouped by that
boundary, or shuffled with the same values. These controls test
whether the integer change hurts fractional inputs. The rows below
show selected controls. The archives include all 49.

| Input | Instructions A | Instructions B | Cycles A | Cycles B | Fewer cycles |
|---|---:|---:|---:|---:|---:|
| serde-canada | +0.8% | +0.8% | +0.6% | +1.2% | 5/12 |
| sonic-canada | +0.8% | +0.8% | −2.6% | +1.2% | 7/12 |
| integer | +1.0% | +1.0% | −6.6% | −8.1% | 12/12 |
| fixed | +0.9% | +0.9% | +1.9% | −2.8% | 7/12 |
| exponent | +0.3% | +0.3% | +4.5% | +1.0% | 0/12 |
| long | −2.8% | −2.8% | −6.7% | −5.2% | 11/12 |
| mixed | +0.8% | +0.8% | −0.1% | −0.9% | 7/12 |
| mixed-all | +0.8% | +0.8% | +2.0% | +0.4% | 4/12 |
| shuffled-8 | +0.7% | +0.7% | −0.6% | +0.3% | 5/12 |
| shuffled-9 | +0.7% | +0.7% | −0.4% | −3.2% | 9/12 |
| shuffled-12 | +0.7% | +0.7% | −5.2% | +0.6% | 5/12 |
| shuffled-14 | +0.8% | +0.8% | +0.5% | +1.7% | 8/12 |
| shuffled-15 | +0.8% | +0.8% | −1.0% | −0.9% | 6/12 |
| shuffled-16 | +0.4% | +0.4% | −1.0% | +4.3% | 6/12 |

## Reproduce and audit

The shared host ran Linux on a Ryzen AI MAX+ 395. Rattle `3237c1496`
used the normal proof-enabled build. The other drivers used
serde_json 1.0.157 with `float_roundtrip`, sonic-rs 0.5.12,
simd-json 0.19.0, simdjson 5.2.0 On-Demand and Go 1.27.3.
Linux perf counted the entire user-space process including setup,
one warmup and 60 iterations per revision or 20 per rotated driver.
Compare counts within one experiment and input.

Follow the [polygon setup](POLYGON.md#reproduce) and use available
CPU numbers. Run from the repository root at `d7a232c`.

```sh
set -e
git worktree add --detach ../rason-before-integers b4ab894
(cd ../rason-before-integers && ./build.sh build //bench:rason_bench)
previous=../rason-before-integers/bazel-bin/bench/rason_bench
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers
for seed in 42 8259; do
  cpu=13
  if [ "$seed" = 8259 ]; then cpu=12; fi
  for suite in integers tails coefficients; do
    python3 bench/counters.py "--$suite" --before "$previous" --pairs 6 --iterations 60 --cpu "$cpu" --seed "$seed" >"build/wide-$suite-$seed.csv"
  done
  python3 bench/counters.py --integers --rotate --iterations 20 --cpu "$cpu" --seed "$seed" >"build/wide-peers-$seed.csv"
done
```

To collect elapsed times on a quiet host, keep the previous binary
available and run the following commands.

```sh
set -e
for seed in 42 8259; do
  cpu=3
  if [ "$seed" = 8259 ]; then cpu=5; fi
  set -- --cpu "$cpu" --seed "$seed" --ms 30 --max-busy 16 --busy-timeout 300
  if [ "$seed" = 8259 ]; then set -- "$@" --reverse; fi
  python3 bench/scans.py --integers --before ../rason-before-integers/bazel-bin/bench/rason_bench --cycles 4 "$@" --out "build/wide-integers-$seed.json"
  python3 bench/peers.py --integers --cycles 2 "$@" --out "build/wide-peers-$seed.json"
done
```

Audit the committed files without perf or compiled drivers. The
auditor regenerates inputs, verifies output hashes and checks the
complete driver order. Use `dir=build` for local files.

```sh
set -e
dir=bench/results
for seed in 42 8259; do
  for suite in integers tails coefficients; do
    python3 bench/counters.py "--$suite" --pairs 6 --seed "$seed" --audit "$dir/wide-$suite-$seed.csv"
  done
  python3 bench/counters.py --integers --rotate --seed "$seed" --audit "$dir/wide-peers-$seed.csv"
done
```
