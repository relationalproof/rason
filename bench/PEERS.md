# Comparing six JSON libraries on the same bytes

This report covers revision `898b821`. The [scanner follow-up](SCANS.md#six-library-follow-up)
reruns the same suite after the number and whitespace changes.

This benchmark asks two questions. How quickly can each library build its
native document representation? How quickly can it decode a complete Git
Tree into application records? The first test uses established benchmark
files from upstream projects. The second holds the fields and the choice
of owned or borrowed strings constant.

## What changed the ranking

- **Full documents.** simdjson's DOM led all seven rows in both runs.
  sonic-rs was second. On the Serde version of Canada, Rason's indexed
  document reached about half the throughput of simdjson. Converting
  Rason's retained number tokens to doubles would be additional work.
- **Owned Git Trees.** Rason led all five layouts in both runs. On the
  original response it took 87.5 µs in the first run, compared with
  103.9 µs for this simdjson On-Demand implementation and 265.0 µs
  for serde_json. The [repeated key experiment](HEADERS.md) isolates an
  optimization used by Rason on this workload.
- **Borrowed Git Trees.** simdjson led all five layouts in both runs.
  In the first run simdjson completed the original
  response in 51.4 µs and Rason in 78.8 µs. Changing ownership can reverse
  the ranking even on the same bytes.

Compare input MB/s within a row. For example, in the first run simdjson
processed the larger CITM file at 6,635 MB/s and the compact one at
2,522 MB/s. The smaller one still finished sooner, in 198 µs versus 260 µs.
The two files contain the same decoded values.

## Shared datasets

[The manifest](common.py) pins the upstream commits and SHA-256 digests.
The runner downloads the original bytes into `build/common/`. Each row
uses identical input for every driver. We keep seven distinct files.

| Upstream | Canada | CITM catalog | Twitter |
|---|---:|---:|---:|
| [Serde](https://github.com/serde-rs/json-benchmark/tree/17b13dd2d7a5e5fdd5594e847077932f955b5e2b/data) and [simd-json](https://github.com/simd-lite/simd-json/tree/00a71f6a931f7f365c23d7fc8d1f84ad693304d3/data) | 2,251,051 | 1,727,204 | 631,514 |
| [simdjson-data](https://github.com/simdjson/simdjson-data/tree/4197c425e857f0ec38e89822fdd0bd9ea21f4daf/jsonexamples) | same | same | 631,515 |
| [sonic-rs](https://github.com/cloudwego/sonic-rs/tree/c143c0e7138ae0fe1d4e1ecb928d0d42c108880d/benchmarks/benches/testdata) | 2,090,234 | 500,299 | 466,906 |

Sizes are bytes. Canada contains GeoJSON coordinates, CITM contains nested
catalog objects, and Twitter includes UTF-8 text and large integer IDs.
The two larger Twitter files differ in content even though their lengths
differ by just one byte. For example, the first numeric ID is
`505874924095815700` in Serde's file and `505874924095815681` in simdjson's.
The parsed Serde and simdjson Twitter trees differ at 177 leaves.
The sonic-rs versions of CITM and Twitter match Serde's decoded values.
Canada's two versions match at binary64 precision, although 80,834
coordinates differ when compared as exact decimal numbers. Each file is
checked against its own contents. These are variants of three workloads,
so we report per-file measurements and avoid averaging the rows.

The separate [Git Tree workload](GITHUB.md#inputs-and-method) covers 929
entries in the original response and four variants. The two seeds only
change the shuffled order. No aggregate mixes these layouts with the
shared corpus.

## What the drivers do

| Library | Full document | Typed Git Tree |
|---|---|---|
| [Rason](src/main.rt) | Owned `Value` or indexed `Document` with borrowed slices | [Generated decoders](src/github.rt) with `String` or `Text` |
| [serde_json 1.0.157](rust/src/main.rs) | `Value` | [Serde derives](rust/src/github.rs) with `String` or `Cow<str>` |
| [simdjson 5.2.0](simdjson.cpp) | C++ DOM with parser-owned storage | On-Demand field iteration into a vector of structs with `std::string` or `std::string_view` |
| [sonic-rs 0.5.12](rust/src/peers.rs) | `sonic_rs::Value` | Checked `from_slice` and the same Serde structs |
| [simd-json 0.19.0](rust/src/peers.rs) | `OwnedValue` or `BorrowedValue` | Same Serde structs, reusable scratch buffers and mutable input |
| [Go 1.27.3](go.go) | `any` with `UseNumber` for Twitter | Tagged structs, owned strings only |

An indexed document, a parser-owned tape and an independent mutable map
have different lifetimes, memory costs and lookup behavior. Rason retains
validated number tokens. Other libraries may convert coordinates to doubles
during parsing. The DOM test builds the complete representation.
It excludes later numeric conversion, traversal, copying into an owned tree
and serialization. Results describe these APIs on this machine.

The C++ driver prepares a padded input once and reuses a parser, including
its storage, across iterations. The typed path reads all fields in order of
appearance, unescapes keys, checks required and duplicate fields, and walks
unknown values. Its views borrow the parser's string buffer and expire
before the next parse. The benchmark never times just creating a lazy
document handle.

[simd-json rewrites its input](https://docs.rs/simd-json/0.19.0/simd_json/serde/fn.from_slice_with_buffers.html).
The main columns include copying the source into an existing mutable buffer
on each iteration. The in-place controls restore the bytes outside the timer
and time each parse and drop separately. The controls include extra clock
reads and may benefit from warm caches. Both variants reuse scratch buffers.
Borrowed strings can point into rewritten input even after unescaping.

## Correctness checks

Before each comparison, the harness serializes the entire result and checks
the decoded output against Python. Object order and whitespace may change.
Numbers are tagged separately from booleans. The checks use exact decimal
values for Twitter, CITM and the Git Tree. Canada coordinates are compared
as binary64, without a tolerance. Integer tokens are parsed as integers.

On the Canada files the default serde_json build produced 11,975 and 9,468
leaves respectively that differed after conversion to binary64. The harness
records those counts separately. It times a second build with
`serde_json/float_roundtrip` on Canada to match the reference. The other
serde_json cases use the default build.

The typed preflight covers all 840 entry orders with and without size,
4,342 unsigned values and repeated keys with varying whitespace. All
non-Go typed drivers must reject 62 invalid inputs in each ownership mode.
Go allows missing fields and repeated keys. The timed inputs are valid.

## Reproduce

Start with the [build prerequisites](README.md#reproduce). The expanded
suite also requires pkg-config, a C++20 compiler and the simdjson development
headers and library. The recorded runs used revision `898b821`,
GCC 16.2.1 and simdjson 5.2.0.
The [build script](build-peers.sh) builds the existing drivers, a separate
Cargo binary with the optional peers feature, and a native C++ binary with
`-O3 -DNDEBUG -march=native -flto`. Run from the root of this repository.

```sh
./test.sh
bench/build-peers.sh
cargo test --locked --features peers --manifest-path bench/rust/Cargo.toml --target-dir build/peers
python3 bench/test_peers.py
python3 bench/peers.py --cpu 8 --max-busy 16 --cycles 2 --ms 40 --seed 42 --out build/peers-42.json
python3 bench/peers.py --cpu 8 --max-busy 16 --cycles 2 --ms 40 --seed 8259 --reverse --out build/peers-8259.json
```

Use an available logical CPU. On the [test host](README.md#measured-environment)
we pinned the runner and its children to CPU 8. Each sample parses the same
in-memory input repeatedly. A new process warms up before timing. Calibration,
file I/O and output checks are outside the timer. Go uses normal GC.
The other drivers dispose of results within the loop, retaining reusable
parser storage where indicated.

Driver order rotates for two full cycles per run. That yields 20 samples
per DOM driver, 14 per owned typed driver and 12 per borrowed typed driver.
The second run starts with the reverse order. The 40 ms target is approximate.
The optional [Linux load guard](load_guard.py) retries a timed invocation
if either of two conditions holds over the child process invocation.

- The host, including the benchmark, averages more than 16 busy logical CPUs out of 32.
- The child receives less than 75% of one CPU as measured by user plus
  system CPU time divided by wall time, including its startup and warmup.

The guard uses operating system counters independently of the reported
parse time. We discarded two incomplete attempts during heavy compilation,
one without a guard and one using only an eight-CPU threshold. Both final
runs start from scratch under the same rules. Raw results include retry
counts. The runs retained 2,250 samples each, with 6 retries in the
first and 53 in the second. This is a shared machine. Contention, CPU frequency changes and
timer granularity can still affect the results.

Audit both archived runs ([42](results/peers-42.json), [8259](results/peers-8259.json))
with the following commands. Replace `bench/results` with `build` for your
own runs. The audit reconstructs each fixture and checks digests, driver sets,
sample counts, medians and ratios.

```sh
python3 bench/report.py --throughput bench/results/peers-{42,8259}.json
python3 bench/report.py --group dom --engine document --reference simdjson bench/results/peers-{42,8259}.json
python3 bench/report.py --group owned --reference sonic bench/results/peers-{42,8259}.json
python3 bench/report.py --group borrowed --reference simd bench/results/peers-{42,8259}.json
```

## Results

Each cell shows the two runs in order (42 / 8259). Values are median
input throughput in decimal MB/s, rounded to the nearest unit.
Higher is faster. The simd-json columns include input restoration unless
marked in-place.

### Full document parsing

Rason uses its owned tree in the first column and its indexed document
in the second. simd-json uses its owned tree here. The borrowed variant
appears below.

| Input | Rason | Document | serde_json | Go | simdjson | sonic-rs | simd-json |
|---|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 547 / 563 | 894 / 898 | 324 / 331 | 89 / 91 | 1,782 / 1,778 | 1,586 / 1,615 | 584 / 596 |
| serde-citm_catalog | 1,261 / 1,267 | 1,889 / 1,902 | 834 / 838 | 182 / 182 | 6,635 / 6,640 | 4,116 / 4,118 | 1,153 / 1,182 |
| serde-twitter | 1,143 / 1,125 | 2,311 / 2,321 | 550 / 547 | 136 / 132 | 6,555 / 6,502 | 3,463 / 3,417 | 861 / 853 |
| sonic-canada | 537 / 547 | 867 / 876 | 362 / 366 | 86 / 86 | 1,774 / 1,773 | 1,515 / 1,529 | 566 / 577 |
| sonic-citm_catalog | 558 / 572 | 1,165 / 1,193 | 300 / 307 | 53 / 56 | 2,522 / 2,601 | 1,907 / 1,949 | 363 / 377 |
| sonic-twitter | 950 / 967 | 2,157 / 2,201 | 454 / 461 | 105 / 110 | 5,262 / 5,382 | 3,295 / 3,365 | 651 / 666 |
| cpp-twitter | 1,141 / 1,162 | 2,326 / 2,355 | 555 / 563 | 136 / 138 | 6,568 / 6,641 | 3,452 / 3,531 | 864 / 875 |

### Git Tree with owned strings

| Input | Rason | serde_json | Go | simdjson | sonic-rs | simd-json | In-place |
|---|---:|---:|---:|---:|---:|---:|---:|
| original | 3,189 / 3,159 | 1,053 / 1,050 | 539 / 525 | 2,685 / 2,613 | 1,570 / 1,556 | 1,642 / 1,631 | 1,684 / 1,662 |
| compact | 2,925 / 2,907 | 939 / 937 | 457 / 461 | 1,883 / 1,885 | 1,453 / 1,452 | 1,379 / 1,378 | 1,405 / 1,401 |
| shuffled | 2,091 / 2,060 | 734 / 718 | 378 / 355 | 1,560 / 1,502 | 1,165 / 1,128 | 1,120 / 1,093 | 1,125 / 1,112 |
| escaped | 2,171 / 2,121 | 844 / 815 | 359 / 345 | 1,833 / 1,780 | 1,332 / 1,298 | 1,352 / 1,313 | 1,381 / 1,343 |
| extended | 2,351 / 2,305 | 925 / 914 | 426 / 414 | 2,030 / 2,014 | 1,373 / 1,354 | 1,206 / 1,177 | 1,220 / 1,199 |

### Git Tree with borrowed strings

| Input | Rason | serde_json | simdjson | sonic-rs | simd-json | In-place |
|---|---:|---:|---:|---:|---:|---:|
| original | 3,541 / 3,462 | 1,488 / 1,450 | 5,425 / 5,337 | 2,443 / 2,389 | 2,149 / 2,117 | 2,200 / 2,162 |
| compact | 3,214 / 3,150 | 1,357 / 1,336 | 4,037 / 4,010 | 2,435 / 2,440 | 1,808 / 1,795 | 1,849 / 1,837 |
| shuffled | 2,176 / 2,150 | 1,101 / 1,067 | 4,273 / 4,142 | 2,052 / 2,004 | 1,793 / 1,782 | 1,830 / 1,810 |
| escaped | 2,078 / 2,037 | 1,019 / 992 | 3,768 / 3,657 | 1,991 / 1,985 | 1,732 / 1,699 | 1,784 / 1,726 |
| extended | 2,244 / 2,223 | 1,237 / 1,222 | 3,222 / 3,212 | 1,921 / 1,891 | 1,508 / 1,481 | 1,539 / 1,502 |

### simd-json DOM controls

| Input | simd-json | In-place | simd-json view | View in-place |
|---|---:|---:|---:|---:|
| serde-canada | 584 / 596 | 597 / 605 | 579 / 592 | 586 / 592 |
| serde-citm_catalog | 1,153 / 1,182 | 1,198 / 1,203 | 1,443 / 1,443 | 1,469 / 1,455 |
| serde-twitter | 861 / 853 | 872 / 859 | 1,398 / 1,379 | 1,419 / 1,409 |
| sonic-canada | 566 / 577 | 576 / 580 | 565 / 567 | 571 / 571 |
| sonic-citm_catalog | 363 / 377 | 365 / 381 | 459 / 470 | 460 / 474 |
| sonic-twitter | 651 / 666 | 659 / 670 | 1,070 / 1,091 | 1,086 / 1,106 |
| cpp-twitter | 864 / 875 | 875 / 890 | 1,389 / 1,419 | 1,428 / 1,447 |
