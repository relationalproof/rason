# Scanning short integers and decimal fractions

Rason `836bf6b` improved indexed throughput over `f31227d` by **49–53%**
on the two Canada fixtures. Every one of the 32 paired timings for those
two documents favored the new reader. The five CITM and Twitter files
stayed within 3% of the previous indexed throughput. Building a full
owned tree showed smaller and less consistent gains.

## What changed

The [reader](../src/number.rt) handles a sign and the first digit before
entering the general automaton loop. Zero goes straight to suffix handling.
For a nonzero first digit, the reader checks up to three more digits before
loading a SIMD vector. A decimal point requires a digit, then the reader
can scan the rest of the fraction in 32-byte blocks. A comma or closing
delimiter can end a successful scan immediately. The enclosing parser
checks whether the delimiter is legal there. The general loop handles
exponents and remaining bytes, including short inputs near EOF.

Both Canada fixtures contain 111,126 coordinate tokens. Their integer
parts have two or three digits. A short scalar check lets the reader find
the point without first loading a vector, extracting a digit mask and
using the result to locate the start of the fraction. This choice also
applies to short integers with no decimal point.

During development we tried a single vector probe followed by a scalar
restart on long runs. We stopped that experiment after observing lower
throughput on 64-digit fractions and 65-digit integers. The published
revision keeps scanning whole SIMD blocks until the first non-digit or a
short tail. The revision measurements compare the complete set of changes.

## What the checks cover

- The [AnTT loop invariants](../proofs/Invariants.antt) track the state
  reached by the prefix and the result of resuming on the suffix. The
  [SIMD proof](../proofs/Digits.antt) shows that skipping the leading
  digits of a block preserves that state. The scanner proves full
  consumption for a valid standalone number and validity of any returned
  prefix. [Conformance](../CONFORMANCE.md#proof-boundary) covers the limits
  of the proofs.
- The [native tests](../src/tests.rt) check the exact prefix length for
  8,192 byte substitutions in four accepting states. The Python grammar
  tests cover 1,260 distinct tokens and 616 boundary documents. The
  [revision check](../tests/compare_numbers.py) compares the exit status,
  output and diagnostics of the owned, indexed and validation modes.
  All 14,208 comparisons matched, including 11,448 syntax error offsets.

## Comparing revisions

The [runner](scans.py) compares `f31227d` and `836bf6b` on 34 inputs.
Each iteration parses and drops an entire document from memory.
`Document` builds a read-only index and borrows unescaped strings.
`Value` builds an owned tree. Both retain exact number spellings.
Before timing, the runner checks the baseline output against the input
with Python while preserving number tokens. Both executables then have to
produce byte-identical output.

The runs used Rattle `3237c1496`, normal proofs, O3 and whole-program
optimization on logical CPU 8 of a [shared Ryzen AI MAX+ 395](README.md#measured-environment).
The baseline driver hash matches the [previous experiment](results/structure-42.json).
We alternated the order of the two drivers over eight rounds per input
and API, targeting 20 ms per sample. The second seed started in reverse.
The [load guard](load_guard.py) retries invocations above 16 busy CPUs or
below 75% child CPU share. Other jobs and clock speeds still affect the
timings. We retained 1,088 samples per run and retried 84 and 9
invocations respectively. Small differences need additional runs on an isolated machine.

Each cell divides the baseline median time per document by the new median
for the same input and API. The column numbers are seeds. Ratios above
1 mean higher throughput.

### Shared files

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| serde-canada | 1.52× | 1.50× | 0.97× | 1.12× |
| serde-citm_catalog | 1.03× | 1.00× | 1.00× | 0.99× |
| serde-twitter | 0.97× | 1.00× | 0.99× | 1.00× |
| sonic-canada | 1.53× | 1.49× | 1.11× | 1.14× |
| sonic-citm_catalog | 1.00× | 1.00× | 1.00× | 1.01× |
| sonic-twitter | 1.01× | 1.02× | 1.01× | 1.01× |
| cpp-twitter | 1.02× | 1.01× | 1.00× | 0.99× |

Owned parsing of sonic-canada gained 11–14%. On serde-canada the two
runs disagreed, with a 3% drop and a 12% gain. See the
[shared fixture descriptions](PEERS.md#shared-datasets) for the upstream
sources and differences in precision and formatting.

### Moving the same digits

For each width, the [generator](scans.py) creates 2,048 digit runs and
uses the same runs in three arrays. Each run follows `-` in an integer,
`-23.` in a fraction and `1E-` in an exponent. The width excludes that
prefix. The digits range from 1 to 9 so a leading zero cannot invalidate
an integer. A fresh seed changes the digits.

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| integer-2 | 1.59× | 1.58× | 1.12× | 1.10× |
| decimal-2 | 1.38× | 1.37× | 1.24× | 1.24× |
| exponent-2 | 1.16× | 1.18× | 1.07× | 1.06× |
| integer-15 | 1.12× | 1.08× | 1.05× | 1.04× |
| decimal-15 | 1.76× | 1.73× | 1.24× | 1.24× |
| exponent-15 | 1.15× | 1.18× | 1.06× | 1.05× |
| integer-32 | 0.98× | 1.11× | 1.02× | 1.03× |
| decimal-32 | 1.59× | 1.64× | 1.22× | 1.22× |
| exponent-32 | 0.89× | 1.16× | 1.07× | 1.05× |
| integer-33 | 1.13× | 1.19× | 1.05× | 1.04× |
| decimal-33 | 1.96× | 1.69× | 1.23× | 1.27× |
| exponent-33 | 1.17× | 1.14× | 1.05× | 1.06× |
| integer-65 | 1.24× | 1.24× | 1.02× | 1.04× |
| decimal-65 | 1.71× | 1.75× | 1.22× | 1.24× |
| exponent-65 | 1.18× | 1.18× | 1.05× | 1.06× |

At 15 digits, the indexed parser gained 73–76% on fractions and 8–12%
on integers. The 32-digit integer and exponent cases moved in opposite
directions between runs. These ratios compare revisions within each
row. Absolute throughput also depends on the prefix and document size.

### Other controls

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| padded-16384 | 1.07× | 1.08× | 1.03× | 1.02× |
| records | 1.15× | 1.11× | 1.02× | 1.03× |
| numbers | 1.02× | 0.99× | 1.02× | 1.04× |
| nested | 1.05× | 1.08× | 1.04× | 1.03× |
| digits | 1.40× | 1.40× | 1.13× | 1.14× |
| fraction-16 | 1.32× | 1.36× | 1.06× | 1.06× |
| fraction-64 | 1.34× | 1.36× | 1.14× | 1.11× |
| fraction-256 | 1.45× | 1.43× | 1.12× | 1.10× |
| fraction-1024 | 1.25× | 1.26× | 1.08× | 1.06× |
| fraction-4096 | 1.86× | 1.77× | 1.32× | 1.06× |
| mixed-padding | 0.99× | 1.00× | 1.00× | 1.00× |
| deep-tabs | 1.04× | 1.04× | 1.01× | 1.02× |

The earlier [numeric controls](SCANS.md) include a fixed 256 KiB of
fractional digits split into different token lengths. The new indexed
reader gained 25–86% on those five arrays. The mixed `numbers` control
has 30,000 values generated by dividing random signed integers by 16.
Its indexed results were within 2% of the baseline.

## Reproduce

Start at the repository root after [building Rattle](../README.md#build).
The sibling worktree preserves the relative Bazel dependency. Select an
available logical CPU and allow the runner to fetch missing fixtures.

```sh
git worktree add --detach ../rason-f31227d f31227d
(cd ../rason-f31227d && ./build.sh build //bench:rason_bench //cli:rason_cli)
mkdir -p build
cp ../rason-f31227d/bazel-bin/bench/rason_bench build/before-numbers
./test.sh
python3 tests/compare_numbers.py --before ../rason-f31227d/bazel-bin/cli/rason_cli
./build.sh build //bench:rason_bench
python3 -m unittest discover -s bench
python3 bench/scans.py --decimals --cycles 4 --ms 20 --before build/before-numbers --cpu 8 --max-busy 16 --seed 42 --out build/numbers-42.json
python3 bench/scans.py --decimals --cycles 4 --ms 20 --before build/before-numbers --cpu 8 --max-busy 16 --seed 8259 --reverse --out build/numbers-8259.json
python3 bench/report.py build/numbers-42.json build/numbers-8259.json
```

Audit the archived [first](results/numbers-42.json) and [second](results/numbers-8259.json)
runs and print throughput without rebuilding either driver.

```sh
python3 bench/report.py bench/results/numbers-42.json bench/results/numbers-8259.json
python3 bench/report.py --throughput bench/results/numbers-42.json bench/results/numbers-8259.json
```
