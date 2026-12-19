# How a minus sign changed the decimal reader

The [follow-up study](WHOLE.md) covers the 19-whole-digit fallback
described here. This report records the earlier reader at `892e651`.

The [Direct reader](../src/number/fixed.rt) used to send a positive
20-digit decimal back through the general number parser while the
same magnitude with a minus sign could use a short interval to
decide how it rounds. Rason now counts the sign and the zero in
`0.` separately. The same 19 coefficient digits are retained for
either sign.

This study measures [typed polygon extraction](POLYGON.md). All
readers parse a complete document and collect its coordinates into a
contiguous binary64 vector. A coordinate with 20 significant digits
is a useful stress case. It is uncommon in the Canada files. These
results do not extend to building a DOM, decoding integers to integer
types, or writing JSON.

## What changed

- At `9847458`, a 32-byte lookahead that finds 21 bytes in a
  token such as `1.2345678901234567890` can invoke the interval reader.
  The previous 21-byte allowance was enough for a sign, a point and
  19 digits. It was one byte too generous for a positive number with
  a nonzero integer part. Twenty-digit integers still take the
  [integer path](INTEGERS.md).
- At `d8ff741`, a single fractional digit left before the lookahead
  boundary uses one scalar step. This also handles the ninth place
  after an eight-digit group.
- At `892e651`, the reader first tests whether the token exceeds
  20 bytes. Only longer tokens need the sign and leading-zero
  adjustment. The cost on shorter numbers motivated this last change.

The [proofs](../CONFORMANCE.md#proof-boundary) establish the retained
coefficient, scale and an interval enclosing the remaining digits.
If both endpoints produce identical bits, the reader returns those
bits. A prefix ending at the point has no fractional digit and
defers to the general parser. So does a prefix that cannot settle
rounding. The [native tests](../src/typed_tests.rt) check both signs
of `1.0000000000000001110` and `1.0000000000000001111`. The last digit
puts them on opposite sides of the midpoint above 1. The reader's
final binary64 result is tested against an integer oracle. There is
no end-to-end equivalence proof.

## Inputs and correctness

The [scale sweep](scans.py) has 37 inputs per seed, each containing
8,192 components. The first 19 inputs move only the point through
the same signed 19-digit coefficients, once at each split and once
with random positions. The next 18 use the same 20-digit magnitudes
with the point after 1, 4, 11, 18 or 19 digits, or at random positions
from 1 to 19. Each split is repeated with positive, negative and
alternating signs. The range includes both sides of `u64::MAX`.

Across seeds 42 and 8259, all seven readers agreed on all **606,208**
components with [rounding by integer arithmetic](check_floats.py).
A separate stress sweep covers both signs at the sum and product
overflow boundaries for one through sixteen fractional places.

## Throughput against the previous revision

Every comparison here uses `3b2aee7` as its baseline. Columns A and B
give ratios of median throughputs at seeds 42 and 8259. A ratio above
1 favors the changed code. The last column counts paired samples
where the changed code was faster, pooling the two runs. Each pair
measures a batch of documents.

### Canada and four controls

The first implementation (`d8ff741`) inspected the sign and first
digit on every wide lookahead. On Canada it added 0.6–0.7% instructions
and lost throughput on both files. The final implementation
(`892e651`) executed about 2% fewer instructions than the baseline.
The throughput results below vary substantially across runs. In
particular, the final reader was faster in only 12 of 24 pairs on
sonic-canada. There is no reliable Canada speedup to claim here.

| Input | First A / B | First faster | Final A / B | Final faster |
|---|---:|---:|---:|---:|
| serde-canada | 0.93× / 0.98× | 6/24 | 1.03× / 1.15× | 15/24 |
| sonic-canada | 0.98× / 0.96× | 7/24 | 1.17× / 1.00× | 12/24 |
| integer | 0.97× / 0.68× | 5/24 | 1.17× / 1.10× | 15/24 |
| fixed | 1.05× / 0.97× | 12/24 | 1.02× / 0.98× | 14/24 |
| exponent | 0.99× / 1.00× | 9/24 | 0.99× / 1.04× | 14/24 |
| long | 1.04× / 1.05× | 17/24 | 1.05× / 1.02× | 16/24 |

The [first A](results/decimal-floats-42.json) and
[first B](results/decimal-floats-8259.json) controls ran on CPUs 8 and
10. The [final A](results/window-floats-42.json) and
[final B](results/window-floats-8259.json) controls ran on CPUs 3 and 5.
Each run alternated the baseline and candidate. Differences between
these ratios also reflect changes in the host and core.

### Moving the decimal point

The [first A](results/decimal-scale-42.json) and
[first B](results/decimal-scale-8259.json) runs use `d8ff741`.
Here `digits20-4` means four digits before the point and sixteen
after it. The positive and alternating groups improve most. The
negative groups were already eligible for interval rounding. The
19-digit mixed control is nearly unchanged.

| Input | First A / B | Faster |
|---|---:|---:|
| whole-mixed | 1.01× / 1.00× | 12/16 |
| digits20-1-positive | 1.78× / 1.78× | 16/16 |
| digits20-1-negative | 1.00× / 1.00× | 10/16 |
| digits20-1-alternating | 1.38× / 1.36× | 16/16 |
| digits20-4-positive | 1.61× / 1.67× | 16/16 |
| digits20-4-negative | 1.01× / 1.03× | 14/16 |
| digits20-4-alternating | 1.32× / 1.32× | 16/16 |
| digits20-11-positive | 1.80× / 1.77× | 16/16 |
| digits20-11-negative | 1.01× / 1.02× | 10/16 |
| digits20-11-alternating | 1.41× / 1.44× | 16/16 |
| digits20-18-positive | 1.90× / 1.92× | 16/16 |
| digits20-18-negative | 1.01× / 1.02× | 15/16 |
| digits20-18-alternating | 1.47× / 1.45× | 16/16 |
| digits20-19-positive | 0.98× / 0.97× | 5/16 |
| digits20-19-negative | 0.99× / 1.00× | 8/16 |
| digits20-19-alternating | 0.96× / 1.07× | 4/16 |
| digits20-mixed-positive | 1.75× / 1.76× | 16/16 |
| digits20-mixed-negative | 1.11× / 1.06× | 15/16 |
| digits20-mixed-alternating | 1.40× / 1.42× | 16/16 |

On the final revision both the scale comparison and the seven-reader
timing run hit the 120-second host-load timeout. We excluded all
partial samples. The scale throughput table therefore applies only
to `d8ff741`. The counters below cover the final binary. The separate
Canada runs completed for both revisions.

## Final revision hardware counters

These are the ratios of medians from alternating pairs of processes
on a busy host, with six pairs per input per seed. A is CPU 13 and B
is CPU 12. Negative percentages mean that `892e651` used fewer
instructions or cycles than `3b2aee7`. All results are available in
the [scale A](results/window-scale-42.csv),
[scale B](results/window-scale-8259.csv),
[tails A](results/window-tails-42.csv) and
[tails B](results/window-tails-8259.csv) archives.

| Input | Instructions A / B | Cycles A / B | Fewer cycles |
|---|---:|---:|---:|
| digits20-mixed-positive | −46.3% / −46.2% | −42.6% / −43.9% | 12/12 |
| digits20-mixed-negative | −0.8% / −0.8% | +3.4% / −6.1% | 7/12 |
| digits20-mixed-alternating | −30.2% / −30.3% | −8.3% / −27.2% | 10/12 |
| digits20-19-positive | +0.3% / +0.3% | +2.7% / +12.8% | 2/12 |
| whole-mixed | −0.5% / −0.5% | −1.1% / +37.6% | 3/12 |
| serde-canada | −1.9% / −1.9% | −14.8% / −7.7% | 7/12 |
| sonic-canada | −2.1% / −2.1% | +0.9% / +3.9% | 6/12 |
| width-1 | −26.4% / −26.4% | −20.3% / −20.3% | 9/12 |
| width-9 | −19.1% / −19.1% | −10.3% / −14.6% | 11/12 |
| mixed-all | −5.2% / −5.2% | −3.2% / −1.8% | 8/12 |

On the [integer A](results/window-integers-42.csv) and
[integer B](results/window-integers-8259.csv) controls, instructions
fell 2.1–2.4% but cycle changes ranged from −10.2% to +38.9%.
The mixed 19-digit case also had a large cycle increase on CPU 12.
The data support a reduction in work on positive 20-digit fractions.
They do not establish a general speedup on shorter inputs.

## Comparing readers

Each driver ran in all seven positions once per seed. The table
shows median user-space cycles for each driver divided by those
of Direct. Higher than 1 favors Direct. The columns show
[A on CPU 11](results/window-peers-42.csv) and
[B on CPU 10](results/window-peers-8259.csv). The fixed split at
19 whole digits is less favorable for Direct than the mixed splits.
The archives include all tested split points and controls.

| Input | Indexed | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| whole-mixed | 1.92× / 1.97× | 2.47× / 2.57× | 2.04× / 2.04× | 3.64× / 3.78× | 2.31× / 2.32× | 8.66× / 8.90× |
| digits20-mixed-positive | 1.47× / 1.48× | 3.06× / 3.03× | 3.18× / 3.19× | 2.70× / 2.70× | 2.31× / 2.33× | 6.54× / 6.63× |
| digits20-mixed-negative | 1.47× / 1.49× | 2.97× / 2.98× | 3.19× / 3.13× | 2.62× / 2.60× | 2.27× / 2.28× | 6.06× / 6.28× |
| digits20-mixed-alternating | 1.51× / 1.46× | 3.02× / 2.95× | 3.13× / 3.12× | 2.64× / 2.65× | 2.34× / 2.27× | 6.57× / 6.43× |
| digits20-19-positive | 0.76× / 0.79× | 1.70× / 1.69× | 2.07× / 2.07× | 0.64× / 0.64× | 1.26× / 1.26× | 3.80× / 3.79× |
| digits20-19-negative | 0.75× / 0.70× | 1.63× / 1.56× | 2.03× / 1.99× | 0.61× / 0.60× | 1.20× / 1.21× | 3.42× / 3.40× |
| digits20-19-alternating | 0.74× / 0.72× | 1.66× / 1.60× | 1.94× / 1.84× | 0.61× / 0.61× | 1.23× / 1.20× | 3.65× / 3.51× |

With 19 whole digits and one fractional digit, Direct deferred to
the general parser. In those three cases sonic-rs used 60–64% of
Direct's cycles. On the mixed alternating input, serde_json used
2.95–3.02 times as many cycles as Direct. The figures compare CPU
work for the same output shape.

The archive prefixes identify the measured binaries. We checked
that all revisions and readers recorded the same output hash for
each of 140 distinct inputs across the counter files.

| Files | Revision | Rason benchmark SHA-256 |
|---|---|---|
| Baseline | `3b2aee7` | `e9ce33d04f8506fd7e1b24355701eeb245248a8a20f3e48ad08174707d07d8f6` |
| `decimal-*` | `d8ff741` | `ecab5366b886af0578fc4c59c093e1021d682026997198642c4d73ed30ac618c` |
| `window-*` | `892e651` | `09cf7a57e66a8f20faf65bd17b0e15a924f29102c45527bb2cf904295e556b40` |

## Reproduction

The shared host ran Linux on a Ryzen AI MAX+ 395. The proof-enabled
Rattle build used compiler `3237c1496`. The peer builds used serde_json
1.0.157 with `float_roundtrip`, sonic-rs 0.5.12, simd-json 0.19.0,
simdjson 5.2.0 On-Demand and Go 1.27.3. See the
[driver descriptions](POLYGON.md#what-each-driver-does) and
[setup](POLYGON.md#reproduce).

Start in the repository at `892e651`. To reproduce the first version
run at `d8ff741` and use `tag=decimal`. Keep the same baseline for both.

```sh
set -e
git worktree add --detach ../rason-scale-before 3b2aee7
(cd ../rason-scale-before && ./build.sh build //bench:rason_bench)
base=../rason-scale-before/bazel-bin/bench/rason_bench
bench/build-peers.sh
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers
tag=window
for seed in 42 8259; do
  cpu=13
  peer=11
  timer=3
  check=7
  set --
  if [ "$seed" = 8259 ]; then
    cpu=12
    peer=10
    timer=5
    check=14
    set -- --reverse
  fi
  for suite in scale tails integers; do
    python3 bench/counters.py "--$suite" --before "$base" --pairs 6 --iterations 60 --cpu "$cpu" --seed "$seed" >"build/$tag-$suite-$seed.csv"
  done
  python3 bench/counters.py --scale --rotate --iterations 20 --cpu "$peer" --seed "$seed" >"build/$tag-peers-$seed.csv"
  control=$timer
  if [ "$tag" = decimal ]; then
    control=8
    if [ "$seed" = 8259 ]; then control=10; fi
    python3 bench/counters.py --floats --before "$base" --pairs 20 --iterations 80 --cpu "$check" --seed "$seed" >"build/$tag-floats-$seed.csv"
  fi
  python3 bench/scans.py --floats --before "$base" --cycles 6 --cpu "$control" --seed "$seed" --ms 30 --max-busy 16 --busy-timeout 120 "$@" --out "build/$tag-floats-$seed.json"
  timeout=120
  if [ "$tag" = decimal ]; then timeout=180; fi
  python3 bench/scans.py --scale --before "$base" --cycles 4 --cpu "$timer" --seed "$seed" --ms 30 --max-busy 16 --busy-timeout "$timeout" "$@" --out "build/$tag-scale-$seed.json"
done
```

To collect cross-library elapsed times on a quiet host, use
`python3 bench/peers.py --scale --cycles 2 --ms 30 --cpu 8 --seed 42 --max-busy 16 --busy-timeout 120 --out build/window-peers-42.json`.
Repeat with CPU 10, seed 8259, `--reverse` and a distinct output file.
The cross-library table above uses hardware counters.

The timer requires at most 16 active CPUs on average and at least
75% child CPU share during a sample. A and B start in opposite
orders. The timer rejects samples using host counters alone.
Guarded runs can still vary with CPU scheduling, frequency and
other work on the machine. Hardware events cover user space across
the whole process, including setup and one warmup per process.
The counter and elapsed-time experiments can overlap on different
logical CPUs. The two kinds of measurements are reported separately.

### Audit the archived data

The [counter auditor](counters.py) checks inputs, output hashes,
event counts, binary consistency and driver order. The
[timing auditor](report.py) regenerates the inputs and checks the
sample arithmetic. Neither audit requires compiled benchmark drivers.

```sh
set -e
dir=bench/results
for tag in decimal window; do
  for seed in 42 8259; do
    for suite in scale tails integers; do
      python3 bench/counters.py "--$suite" --pairs 6 --seed "$seed" --audit "$dir/$tag-$suite-$seed.csv"
    done
    python3 bench/counters.py --scale --rotate --seed "$seed" --audit "$dir/$tag-peers-$seed.csv"
  done
  python3 bench/report.py "$dir"/"$tag"-floats-*.json
done
for seed in 42 8259; do
  python3 bench/counters.py --floats --pairs 20 --seed "$seed" --audit "$dir/decimal-floats-$seed.csv"
done
python3 bench/report.py "$dir"/decimal-scale-*.json
```
