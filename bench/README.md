# Rason benchmarks

The [decimal SIMD study](PACKED.md) compares eleven ways to combine
fractional digits or validate them. It includes four-seed confirmation
of the selected mask, the regressions on short and long controls, and
seven readers on both Canada inputs.

The [joint SIMD lookahead study](DUAL.md) compares boundary scanning and
packed division with the generic pair reader. Use `--pairforms` with
`scans.py`, `counters.py` or `peers.py` to change which coordinate has
whitespace, an exponent or a long decimal while preserving every output bit.

The [two-element array study](PAIRS.md) measures the direct pair reader
against the original visitor with the same library, an earlier revision
of the parser and seven paths on the two Canada documents.

The [fractional width study](RANGE.md) measures the single range check
used by the direct decimal reader. It includes guarded timings against
two earlier revisions and seven readers on both Canada inputs.

The [short decimal division study](DIVISION.md) compares six variants
with the midpoint reader. Use `counters.py --pool SEED CSV` for each
archive to audit and combine paired results across seeds. The study
includes counter gains that did not translate to higher throughput.

The [midpoint study](MIDPOINTS.md) measures direct binary64 rounding
without rescanning the token. Use `--midpoints` with `scans.py`,
`counters.py` or `peers.py` to vary distance from a rounding midpoint
while holding input size and output bits fixed.

The [eight-digit reduction study](REDUCTION.md) compares three ways
to finish the SIMD sum, including the Canada peer rotations and a
second set of seeds and CPUs. Use `counters.py --by-order` with
`--pairs` and `--audit` to see paired cycle changes for each order.

The [fractional width study](WIDTHS.md) reports elapsed throughput
and CPU counters for short integers and decimals, including both
Canada inputs. Use `--widths` with `scans.py`, `counters.py` or
`peers.py` to vary the placement of trailing zeros while preserving
the entire decoded coordinate vector.

The [SIMD validation study](MASKS.md) compares six revisions on both
Canada documents and generated inputs. Use `--blends` with `scans.py`,
`counters.py` or `peers.py` to group, alternate or shuffle integers and
decimals while holding the spellings and document size fixed.

The [short integer study](INTGROUPS.md) compares four readers and
reports both integer gains and fractional regressions. Use `--compact`
with `scans.py`, `counters.py` or `peers.py` to vary integer width,
shuffle the same values or move the point in a nine-digit coefficient.

The [nine-place decimal study](NINE.md) compares eight revisions
and reports the gains and regressions across all 17 fractional
widths. Use `--cutoffs` with `scans.py`, `peers.py` or `counters.py`
to vary the order of coefficients around both conversion limits.
Use `--candidate` with `--before` in `scans.py` or `counters.py` to
compare saved executables.

The [compact decimal study](PAIRED.md) compares six revisions on both
Canada documents, with controls for every fractional width from 1 to
17. It includes the seven-reader comparison, results split by execution
order and instructions for auditing the raw measurements.

The [extended decimal study](WINDOWS.md) compares scalar and grouped
integer prefixes and checks when a single reciprocal product can
settle a long decimal. It includes both Canada files and separates
the cost of short numbers from the gains at high precision.

The [19-digit whole part study](WHOLE.md) revisits the split where
the retained prefix ended on the point. Use `--sticky` with
`scans.py` or `counters.py` to vary the first nonzero fractional
digit while holding the integer parts fixed.

The [decimal scale study](SCALE.md) moves the point through 19-digit
coefficients and tests sign order at 20 digits. Use `--scale` with
`scans.py`, `peers.py` or `counters.py`. The report also covers
the two Canada documents and both sides of the eight-digit boundary.

The [large integer study](INTEGERS.md) measures conversion of integer
tokens to binary64 across the exact integer and signed 64-bit boundaries.
Use `--integers` with `scans.py`, `peers.py` or `counters.py`.
The separate `--coefficients` control in `scans.py` and `counters.py`
moves the decimal point and shuffles values around `2^53`.

The [fraction suffix study](SUFFIXES.md) compares two versions of the
SIMD digit scan with the previous reader and five other libraries.
Use `--suffixes` with `scans.py` for revision comparisons or `peers.py`
for all seven polygon readers. `counters.py --suffixes --rotate` uses
the same generated documents for independent CPU measurements.

The [sign-order study](COMPACT.md) measures the effect of grouping,
alternating or shuffling minus signs while holding the number of signs,
input length and magnitudes fixed. Use `--signs` with either `scans.py`
or `counters.py`. It also compares the seven polygon drivers on Canada.

The [long decimal study](PROBE.md) compares positive, negative and
alternating signs at 11 widths with identical decimal prefixes.
Use `bench/scans.py --precision --before PATH` for throughput,
`bench/counters.py --precision --pairs 6 --before PATH` for paired
counters and `bench/check_floats.py --stress` to check the timing
reference and both Rason readers against the integer oracle.

The [earlier short decimal study](SHORT.md) compares direct polygon decoding
against two previous Rason revisions and five other libraries. It
includes guarded wall-clock timings and independent CPU counters.
Use `bench/counters.py --rotate` to run each driver in every position
and `bench/counters.py --rotate --audit FILE` to check a saved CSV.

The [earlier variable-width SIMD comparison](TAIL.md) measures CPU cycles,
branch misses and instructions across 25 polygon workloads. Use
`bench/counters.py --tails --pairs 6 --before PATH` to alternate
revisions and `--tails --pairs 6 --audit FILE` to check a saved CSV.

The [earlier four-digit SIMD comparison](FOUR.md) measures typed polygon
decoding across libraries and two Rason revisions. Use
`bench/scans.py --tails --before PATH` for widths 1–17, two mixtures
and controls. Add `--misses` to `bench/counters.py` to collect branch
mispredictions as well as instructions and branches.

The [earlier eight-digit SIMD comparison](EIGHT.md) covers the Canada files,
seven fixed widths, a mixed-width input and four controls. Use
`bench/scans.py --fractions --before PATH` for paired timings and
`bench/counters.py` for Linux instruction and branch counts.

The [earlier direct binary64 comparison](FIXED.md) measures the fixed-point
reader against the previous Rason revision and five other libraries.
Use `bench/scans.py --floats --before PATH` to compare revisions, including
exponent and long-fraction controls.

The [earlier typed polygon benchmark](POLYGON.md) compares six libraries
extracting a contiguous vector of doubles from the two Canada files.
It includes a Rason index control and [timings for prepared inputs](POLYGON.md#where-the-time-goes).
Run `bench/peers.py --polygon` for the full workload and `--stages`
for the Rason controls.

The [coordinate benchmark](COORDINATES.md) compares six libraries on
two Canada files. It includes building a DOM, converting every coordinate
to binary64 and collecting the results in a contiguous vector. The
[bitwise checks](COORDINATES.md#bitwise-checks) verify both outputs and
cover rounding boundaries separately.

The [whitespace inlining experiment](INLINE.md) measures a change that
we left out of the parser. It improved indexed throughput on indented
Twitter files and reduced it on compact single-digit arrays.

The [numeric array benchmark](ARRAYS.md) groups the same sequence of numbers
into rows of different widths and measures the effect of whitespace and
mixed element types. It includes [hardware counters](ARRAYS.md#instructions-and-branches)
and a [six-library comparison](ARRAYS.md#six-library-comparison) using the
same Rason executable.

The earlier [number scanner benchmark](NUMBERS.md) covers 34 inputs. It compares
integer, fraction and exponent runs at five widths and includes a
[six-library comparison](NUMBERS.md#six-library-comparison) on seven
shared documents and ten typed workloads. The report shows how often
the indexed reader reached 10× the throughput of serde_json on Canada.

The earlier [container benchmark](STRUCTURE.md) compares indexed and owned parsing
before and after changes to array, object and whitespace handling. Its
25 inputs include four layouts of the same records, flat scalar arrays
and deep nesting. The [six-library comparison](STRUCTURE.md#six-library-comparison)
uses the same executable on seven shared documents and ten typed workloads.

The [combined string scan](FUSED.md) compares `ef9194c` with
`a72252a`. It covers 36 inputs and isolates the effect of moving a
multibyte character from the start to the end of a string.

The [UTF-8 comparison](UTF8.md) measures the 32-byte validator on 30
inputs, including long multilingual strings and pure ASCII controls.
Both the indexed and owned parsers run on every input. The same build
also appears in the [six-library comparison](UTF8.md#six-library-comparison)
on seven shared files and ten typed workloads.

The [string scanner comparison](STRINGS.md) measures the effects of
borrowing verified ASCII prefixes. It covers the shared documents, a Git
Tree, unescaped and escaped strings, and multibyte text. The earlier
[number and whitespace comparison](SCANS.md) includes controlled series
for long numbers and indentation.

The earlier [six-library comparison](PEERS.md) covers seven files
from the Canada, CITM Catalog and Twitter suites plus typed Git Tree
decoding. The report compares Rason, serde_json, simdjson, sonic-rs,
simd-json and Go on the same host, with complete output checks.

## Earlier experiments

- [Full document parsing](DOCUMENTS.md) compares the two Rason tree formats.
- [Typed GitHub benchmarks](GITHUB.md) introduce the Git Tree schema.
- [Derives](DERIVE.md) compare generated and handwritten schemas.
- [Repeated keys](HEADERS.md) measure field order and prefix caching.

## Where Rason reaches 10× the throughput of serde_json

The results below describe the earlier benchmark revision listed under
[measured environment](#measured-environment).

Two input patterns cleared 10× on this machine. Long runs of single digits
and commas can be decoded directly into a byte vector. A small JSON object
with 16 KiB of total space-padded storage also crosses 10× when parsed into
a full dynamic tree. The latter spends most of its time checking padding.
The ordinary records, text, number and nested document cases all stay below
10×, as do all writes.

## Reproduce

Run from the repository root after [building Rattle](../README.md#build).
Use Linux x86-64 with AVX2, Go 1.22+, Python 3.9+, and Cargo with a stable
Rust compiler supporting edition 2024. The Rust portable SIMD control
also needs the indicated nightly. Pick a CPU allowed by your affinity mask.

```sh
rustup toolchain install nightly-2026-08-15 --profile minimal
./test.sh
bench/build.sh
python3 bench/run.py --cpu 8 --rounds 10 --ms 100 --seed 42 --out build/42.json
python3 bench/run.py --cpu 8 --rounds 10 --ms 100 --seed 8259 --out build/8259.json
python3 bench/report.py build/42.json build/8259.json
```

If mise shims shadow rustup, prepend `$HOME/.cargo/bin` to PATH before
running these commands. With Go managed by mise, the build command on the
measurement host is `mise x go@1.27.3 -- bench/build.sh`.

To audit the [first run](results/42.json) and [second run](results/8259.json)
with only Python, run the following from the same checkout.

```sh
python3 bench/report.py bench/results/42.json bench/results/8259.json
```

The report regenerates fixtures, verifies their sizes and SHA-256 digests,
checks the driver set, and recalculates throughput and ratios from elapsed
nanoseconds and iteration counts. The last column counts paired rounds
at or above 10×. Timings vary with the processor, frequency, allocator,
toolchain and system load. The report checks arithmetic and inputs. A fresh
benchmark run is needed to reproduce performance.

## Comparisons

- `bytes` materializes every element into a newly allocated byte vector.
  [Rason](../src/parser/byte_array.rt) reads an array of unsigned byte
  literals, [Rust](rust/src/main.rs) calls `serde_json::from_slice::<Vec<u8>>`
  and [Go](go.go) calls `json.Unmarshal` into a fresh `[]byte`.
  They share the tested array grammar. General input policies can differ,
  for example Go also accepts base64 strings for a byte slice.
  The general Rason `typed::from_slice` API goes through an intermediate
  tree and is outside this measurement.
- `parse` builds a complete owned dynamic tree with `rason::from_slice`,
  `serde_json::from_slice::<Value>` or `json.Unmarshal` into `any`.
  Rason preserves numeric spelling, serde_json stores numeric values and
  Go uses float64 here. The generated numeric fixtures use small integers
  and exactly representable binary fractions.
- `write` produces a new compact buffer from a tree constructed before the
  timer. Rason can reuse the numeric spelling. MB/s is normalized to the
  original document size for all modes. It can exceed emitted MB/s when
  writing a compact version of an indented document.

[The harness](run.py) checks complete output before timing. For byte arrays
it compares raw bytes with the original values. For trees it decodes the
serialized result with Python, ignoring key order and comparing numeric
values as decimals. Separate conformance tests enforce Rason's exact number
spelling. All five byte drivers must also pass 20 valid inputs and reject
128 single-byte corruptions covering two complete SIMD blocks.

Each timed sample starts a fresh process, reads the document and warms up
before starting an internal timer. The timer covers repeated in-memory
calls including allocation and result disposal in Rattle and Rust. Go
uses fresh results with `runtime.KeepAlive` and normal GC. Rattle and
Rust use `black_box` on inputs and results. The runner pins the processes
to one logical CPU, targets 100 ms per sample after calibration and rotates
driver order across rounds. One large decode can take more than 100 ms.
File I/O, process startup, warm-up and printing are outside the timer.
These are repeated reads of the same input, so cache residency matters.

## Measured environment

- Benchmark revision `a0996e9`, Rattle `3237c1496` with O3 and whole-program
  optimization. Normal proofs enabled.
- AMD Ryzen AI MAX+ 395, logical CPU 8, 1 MiB L2 and 32 MiB shared L3 in
  its cache group, performance governor, Linux 7.2.15-1-omarchy.
- serde_json 1.0.157 with default features, rustc 1.99.1,
  `--release --locked`, native CPU, LTO and one codegen unit.
  [Rust SIMD](control.rs) uses rustc 1.99.0-nightly (2026-08-14),
  AVX2, -O, LTO and one codegen unit.
- Go 1.27.3, `GOMAXPROCS=1`, Python 3.14.10.

## Results

The table reports decimal input MB/s for seed 42 and ratios of median
times for both runs. Values above 1× favor Rason.

| Workload | Rason | serde_json | Go | Ratio 42 | Ratio 8259 | ≥10× rounds |
|---|---:|---:|---:|---:|---:|---:|
| `bytes/tiny` | 1,298.4 | 357.8 | 74.0 | 3.63× | 3.59× | 0/20 |
| `bytes/digits` | 59,093.6 | 438.4 | 100.1 | 134.80× | 134.29× | 20/20 |
| `bytes/large` | 29,028.8 | 422.1 | 100.1 | 68.77× | 66.08× | 20/20 |
| `bytes/two-digit-mix` | 1,278.7 | 582.9 | 140.7 | 2.19× | 2.18× | 0/20 |
| `bytes/mixed` | 832.4 | 460.7 | 134.3 | 1.81× | 1.79× | 0/20 |
| `bytes/spaced` | 1,401.2 | 607.3 | 145.7 | 2.31× | 2.32× | 0/20 |
| `parse/small` | 386.3 | 303.1 | 49.8 | 1.27× | 1.29× | 0/20 |
| `parse/padded-4096` | 11,561.7 | 2,003.1 | 1,007.2 | 5.77× | 5.72× | 0/20 |
| `parse/padded-16384` | 36,785.0 | 2,717.0 | 1,849.7 | 13.54× | 13.42× | 20/20 |
| `parse/records` | 358.1 | 192.9 | 53.4 | 1.86× | 1.86× | 0/20 |
| `parse/numbers` | 461.6 | 506.8 | 71.6 | 0.91× | 0.91× | 0/20 |
| `parse/text` | 1,885.5 | 2,519.0 | 724.2 | 0.75× | 0.75× | 0/20 |
| `parse/escapes` | 878.0 | 894.9 | 310.4 | 0.98× | 1.00× | 0/20 |
| `parse/nested` | 822.2 | 338.9 | 92.1 | 2.43× | 2.43× | 0/20 |
| `parse/bazel-lock` | 1,346.2 | 1,258.3 | 407.0 | 1.07× | 1.06× | 0/20 |
| `parse/digits` | 170.1 | 174.4 | 19.9 | 0.98× | 0.97× | 0/20 |
| `write/small` | 730.0 | 1,215.2 | 87.3 | 0.60× | 0.57× | 0/20 |
| `write/records` | 1,064.8 | 1,154.4 | 171.3 | 0.92× | 0.95× | 0/20 |
| `write/numbers` | 2,402.6 | 884.5 | 118.7 | 2.72× | 2.70× | 0/20 |
| `write/text` | 2,882.5 | 2,401.1 | 1,387.3 | 1.20× | 1.36× | 0/20 |
| `write/escapes` | 2,908.1 | 3,489.6 | 1,013.5 | 0.83× | 0.88× | 0/20 |
| `write/nested` | 2,478.9 | 3,620.9 | 419.2 | 0.68× | 0.71× | 0/20 |
| `write/bazel-lock` | 2,077.2 | 2,144.6 | 863.1 | 0.97× | 0.95× | 0/20 |
| `write/digits` | 438.5 | 482.9 | 25.1 | 0.91× | 0.90× | 0/20 |

### How to interpret the gap

The seed 42 `digits` fixture has 65,536 one-digit values in 131,073 bytes.
The typed and dynamic measurements use byte-identical input. Direct decoding
took 2.22 µs in Rason and 299 µs in serde_json. Building the full tree took
770 µs and 751 µs respectively. The direct path recognizes 32 digit-comma
pairs per step and appends 32 checked values. It requires a final scalar
value and checks the closing bracket and end of input. An irregular block
switches the rest of the document to scalar decoding. Random values from
0 through 255 or spaces after commas are enough to remove most of the gain.

The larger input has 25,165,824 values in 50,331,649 bytes. Input alone
exceeds the L3 cache of this CPU group. Each decode writes 24 MiB of output.
Seed 42 took 1.73 ms in Rason and 119.23 ms in serde_json. The controls
help explain the gap.

| Direct byte decoder | Seed 42 GB/s | Seed 8259 GB/s |
|---|---:|---:|
| Rason SIMD | 29.03 | 28.07 |
| Rason scalar | 0.97 | 0.97 |
| Rust with the same SIMD algorithm | 27.40 | 26.53 |
| serde_json | 0.42 | 0.42 |

The Rust control has similar throughput. This points to the specialization
and vectorization as the primary sources of the speedup. Differences in
compiler flags, libraries and allocation paths limit language comparisons.

For `parse/padded-16384`, seed 42 contains a 93-byte record followed by
16,291 ASCII spaces. Rason checks 32 space bytes per vector comparison.
The record alone takes 241 ns in Rason and 307 ns in serde_json, increasing
to 445 ns and 6,030 ns with padding. Over 99% of that input is whitespace.
The `records` case contains 3,000 ordinary objects. The `bazel-lock` case
uses this repository's lockfile. Neither shows a 10× advantage.
