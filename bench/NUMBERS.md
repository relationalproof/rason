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
invocations respectively. Small differences need additional runs on an
isolated machine.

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

## Where the reader spends time

In a separate Linux `perf` run on logical CPU 3, `number::scan` accounted
for about 57% of sampled user cycles on both Canada files in the baseline
and 46–47% in the new build. The new array loop accounted for 51–52%.
On Serde Twitter the new object loop accounted for 53% and the scanner
for 4%. These are shares of samples attributed to symbols, including
inlined work. They can change with code layout and host load.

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

For the optional profile, run the following after building both drivers.

```sh
for name in serde-canada sonic-canada serde-twitter; do
  PYTHONPATH=bench python3 -c 'import common, sys; sys.stdout.buffer.write(dict(common.corpus())[sys.argv[1]])' "$name" >build/profile.json
  for driver in build/before-numbers bazel-bin/bench/rason_bench; do
    perf record -o build/numbers.perf -e cycles:u -F 3999 -- taskset -c 3 "$driver" document 1500 <build/profile.json
    perf report -i build/numbers.perf --stdio --no-children --sort symbol --percent-limit 1
  done
done
```

## Six-library comparison

**Does Rason reach 10× the throughput of serde_json?** On Serde Canada
the indexed reader reached 9.52× in the first run and 10.33× in the second.
Of 20 pairs, 10 reached 10×. The median across all 20 was 9.99×.
We paired samples by round as the ten drivers rotated through the order.
Each run's headline ratio divides two medians. Rason and
serde_json both had lower absolute throughput in the second run.
On sonic-rs Canada the two ratios were 8.42× and 8.34×. The evidence
does not support a consistent 10× claim.

Across all seven full documents the owned tree reached **1.68–2.50×**
and the read-only index reached **4.95–10.33×** the throughput of
serde_json. These ranges use the two within-run ratios for each file.

The first seven rows measure full document parsing. The last ten measure
decoding 929 Git Tree entries to typed records. Values are ranges of two
run medians in decimal input MB/s. A single number means both medians
round to the same value. A dash marks an unavailable driver. Compare
within a row. The shuffled layout depends on the seed.

Rason's first column and simd-json both build an owned tree on the full
documents. Rason Document indexes the input and borrows unescaped strings.
Both Rason representations keep validated numeric tokens. simdjson reuses
parser storage. The main simd-json column includes restoring the mutable
input. The raw results include borrowed DOMs and in-place controls.

**Canada requires special care.** Rason defers converting coordinates
to binary64. A consumer that needs doubles would pay that cost after this
benchmark. The serde_json driver enables `float_roundtrip` on Canada.
The default build produced 11,975 and 9,468 different binary64 leaves on
the two fixtures. The timed drivers matched the reference after decoding
their full outputs. See the [driver descriptions](PEERS.md#what-the-drivers-do)
and [correctness checks](PEERS.md#correctness-checks).

The [first](results/numbers-peers-42.json) and
[second](results/numbers-peers-8259.json) runs use the same Rason executable
as the revision experiment. The other four executables match the
[previous comparison](results/structure-peers-42.json). The starting
order was reversed for the second run. Each run rotated through all
drivers once per input, with 10 samples per full document driver, 7 per
owned typed driver and 6 per borrowed typed driver. The target was 30 ms
per sample with the same CPU and load guard. All decoders matched 840
field orders and 4,342 unsigned values. All non-Go typed drivers rejected
62 invalid inputs in each ownership mode.
We retained 1,125 samples in each run and retried 99 and 328 invocations
respectively.

| Input | Rason | Rason Document | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 613–812 | 2,593–3,088 | 251–324 | 1,731–1,773 | 1,476–1,581 | 521–579 | 76–93 |
| serde-citm_catalog | 1,641–1,838 | 3,647–4,135 | 736–823 | 5,928–6,559 | 3,563–4,068 | 1,058–1,148 | 150–174 |
| serde-twitter | 1,113–1,252 | 2,638–3,090 | 464–550 | 5,391–6,534 | 3,019–3,418 | 767–860 | 111–126 |
| sonic-canada | 564–732 | 2,449–2,831 | 294–336 | 1,483–1,731 | 1,428–1,470 | 488–523 | 72–83 |
| sonic-citm_catalog | 564–649 | 1,608–1,958 | 255–296 | 2,157–2,503 | 1,628–1,918 | 315–364 | 46–52 |
| sonic-twitter | 985–1,008 | 3,350–3,359 | 447–448 | 5,162–5,238 | 3,160–3,211 | 615–639 | 98–101 |
| cpp-twitter | 1,157–1,239 | 2,873–3,083 | 514–540 | 6,142–6,462 | 3,187–3,375 | 815–847 | 112–125 |
| owned/original | 3,273–3,370 | — | 1,024–1,031 | 2,592–2,600 | 1,536–1,547 | 1,600–1,612 | 516–521 |
| owned/compact | 3,010–3,152 | — | 888–920 | 1,808–1,850 | 1,398–1,450 | 1,331–1,358 | 429–440 |
| owned/shuffled | 2,041–2,090 | — | 699–708 | 1,459–1,517 | 1,092–1,135 | 1,073–1,093 | 350–363 |
| owned/escaped | 1,936–2,125 | — | 737–821 | 1,731–1,765 | 1,184–1,270 | 1,163–1,323 | 268–324 |
| owned/extended | 2,127–2,481 | — | 804–884 | 1,688–1,989 | 1,183–1,330 | 1,092–1,175 | 340–390 |
| borrowed/original | 3,144–3,593 | — | 1,251–1,416 | 4,664–5,243 | 2,133–2,392 | 1,748–2,090 | — |
| borrowed/compact | 3,087–3,593 | — | 1,112–1,337 | 3,810–3,985 | 2,327–2,463 | 1,571–1,780 | — |
| borrowed/shuffled | 2,009–2,247 | — | 998–1,063 | 3,969–4,162 | 1,921–2,063 | 1,708–1,749 | — |
| borrowed/escaped | 2,263–2,395 | — | 922–1,012 | 3,678–3,709 | 1,790–1,894 | 1,592–1,722 | — |
| borrowed/extended | 2,260–2,437 | — | 1,068–1,090 | 2,846–3,107 | 1,703–1,768 | 1,305–1,441 | — |

In both runs, Rason Document led the two Canada files and simdjson led
the five CITM and Twitter files. Across all five Git Tree layouts, Rason
had the highest throughput when decoding to owned strings and simdjson
had the highest throughput when borrowing strings.

After [building the peer drivers](PEERS.md#reproduce), reproduce both
runs with the following commands.

```sh
python3 bench/peers.py --cpu 8 --max-busy 16 --cycles 1 --ms 30 --seed 42 --out build/numbers-peers-42.json
python3 bench/peers.py --cpu 8 --max-busy 16 --cycles 1 --ms 30 --seed 8259 --reverse --out build/numbers-peers-8259.json
python3 bench/report.py --throughput build/numbers-peers-42.json build/numbers-peers-8259.json
```

To audit the published samples or compare the two Rason representations
with serde_json, run

```sh
python3 bench/report.py --throughput bench/results/numbers-peers-42.json bench/results/numbers-peers-8259.json
python3 bench/report.py --group dom bench/results/numbers-peers-42.json bench/results/numbers-peers-8259.json
python3 bench/report.py --group dom --engine document bench/results/numbers-peers-42.json bench/results/numbers-peers-8259.json
```
