# Parsing arrays, objects and indentation

Rason `12174bd` improved indexed throughput by **4–30%** across the
[seven shared documents](PEERS.md#shared-datasets) compared with
`5bf631b`. The largest gain was on the Serde CITM catalog. Arrays of
empty containers and deep nesting lost 4–7%. The owned tree saw smaller
changes. The [six-library comparison](#six-library-comparison) uses
the same new executable.

## Shared documents

Each cell divides the baseline median time per document by the new median
for the same input and API. Values above 1 indicate higher throughput.
The column numbers are seeds. `Document` builds a preorder index and
borrows unescaped strings. `Value` builds an owned tree. Both retain
number spellings. The Git Tree row measures generic parsing.

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| serde-canada | 1.06× | 1.07× | 0.99× | 0.96× |
| serde-citm_catalog | 1.30× | 1.30× | 1.10× | 1.06× |
| serde-twitter | 1.12× | 1.14× | 1.01× | 1.03× |
| sonic-canada | 1.04× | 1.04× | 1.01× | 0.99× |
| sonic-citm_catalog | 1.07× | 1.04× | 1.00× | 1.00× |
| sonic-twitter | 1.04× | 1.05× | 1.00× | 0.99× |
| cpp-twitter | 1.13× | 1.12× | 1.02× | 1.03× |
| github | 1.19× | 1.19× | 1.06× | 1.05× |

Indexed parsing gained 12–14% on the Serde and C++ Twitter fixtures and
4–5% on the sonic-rs Twitter fixture. The owned tree gained 6–10% on
Serde CITM and lost 1–4% on Serde Canada.

## Container shape and whitespace

The [runner](scans.py) encodes the same 2,000 records in four layouts,
varying only whitespace. Each record contains scalars, an object, a
nonempty array and an empty array. The remaining cases isolate scalar
children, 16,384 empty containers, 126 alternating levels of arrays
and objects, and 256 KiB of mixed whitespace before a number.

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| layout-compact | 1.11× | 1.10× | 1.00× | 1.00× |
| layout-spaces | 1.28× | 0.98× | 1.00× | 1.02× |
| layout-tabs | 1.12× | 0.98× | 0.96× | 0.96× |
| layout-mixed | 1.16× | 0.99× | 0.95× | 0.97× |
| flat-scalars | 1.11× | 1.13× | 1.01× | 1.00× |
| empty-containers | 0.96× | 0.95× | 0.99× | 0.98× |
| deep | 0.94× | 0.93× | 0.99× | 1.00× |
| mixed-padding | 1.02× | 1.01× | 1.05× | 1.01× |

Indexed parsing gained 10–11% on compact records and 11–13% on the flat
array. The indented results changed direction between runs. For example,
the space-indented version measured 1.28× and 0.98×. These runs cannot
establish a general gain for indented JSON. The owned parser lost 4% on
tabs and 3–5% on mixed indentation.

## Other controls

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| small | 1.05× | 1.04× | 1.01× | 0.99× |
| padded-16384 | 1.03× | 1.03× | 1.02× | 1.02× |
| records | 1.05× | 1.08× | 0.99× | 1.00× |
| numbers | 1.00× | 1.00× | 0.99× | 1.01× |
| text | 1.00× | 1.03× | 0.99× | 0.99× |
| escapes | 1.15× | 1.15× | 1.15× | 1.14× |
| nested | 1.13× | 1.09× | 1.04× | 1.07× |
| bazel-lock | 1.09× | 1.12× | 1.06× | 1.06× |
| digits | 1.08× | 1.08× | 1.02× | 1.00× |

## Implementation and checks

The [container loop](../src/parser/document.rt) handles scalar children
directly. Only arrays and objects recurse. Both use one grammar, with a
separate entry point per container kind so the compiler can remove key
handling from the array loop and specialize the closing delimiter.
The loop skips whitespace once per boundary and reads the separator
once. An immediate closer is valid on entry. A comma requires another
array element or object member. Indexing and skipping unknown fields
share this grammar through the `Sink` interface.

After consuming one whitespace byte, the [reader](../src/parser.rt) can
check a 32-byte block for indentation. The [AnTT proof](../proofs/Whitespace.antt)
establishes that the prefix up to the first non-space contains only
spaces. The reader skips this prefix only if the following byte exceeds
32. Mixed whitespace, full blocks of spaces and short tails use the
general scanner. The [proof boundary](../CONFORMANCE.md#proof-boundary)
describes which properties have functional proofs.

Native tests cover all 256 byte values at each of 32 positions after a
newline, subtree boundaries and the depth limit. Across the three CLI
modes, the container cases matched the previous revision in 6,900
comparisons, including 5,376 syntax error offsets. Together with the
two string suites, all 25,780 comparisons matched, including 18,926
syntax error offsets.

## Method

Each iteration parses and drops an entire in-memory document. Before
timing, the runner checks the baseline output against the input with
Python while preserving numeric tokens, then checks that both revisions
produce byte-identical output. The baseline executable hash matches the
new driver from the [combined string scan](results/fused-42.json).

Both runs used logical CPU 8 on the [shared Ryzen AI MAX+ 395 host](README.md#measured-environment),
Rattle `3237c1496`, proofs enabled, O3 and whole-program optimization.
Each driver ran 12 samples per input and API, targeting 30 ms each.
The order alternated and seed 8259 reversed the starting order. The
[load guard](load_guard.py) retries invocations above 16 busy CPUs or
below 75% child CPU share. We retained 1,200 samples per run and retried
51 and 29 invocations respectively. Scheduling, clock speeds and other
work on the host can still affect results.

## Reproduce

Start at the repository root after [building Rattle](../README.md#build).
The sibling worktree preserves the relative Bazel dependency. Select an
available logical CPU and allow the runner to fetch missing fixtures.

```sh
git worktree add --detach ../rason-5bf631b 5bf631b
(cd ../rason-5bf631b && ./build.sh build //bench:rason_bench //cli:rason_cli)
mkdir -p build
cp ../rason-5bf631b/bazel-bin/bench/rason_bench build/before-structure
./test.sh
python3 tests/compare_strings.py --before ../rason-5bf631b/bazel-bin/cli/rason_cli
python3 tests/compare_strings.py --long --before ../rason-5bf631b/bazel-bin/cli/rason_cli
python3 tests/compare_containers.py --before ../rason-5bf631b/bazel-bin/cli/rason_cli
./build.sh build //bench:rason_bench
python3 -m unittest discover -s bench
python3 bench/scans.py --structure --before build/before-structure --cpu 8 --max-busy 16 --seed 42 --out build/structure-42.json
python3 bench/scans.py --structure --before build/before-structure --cpu 8 --max-busy 16 --seed 8259 --reverse --out build/structure-8259.json
python3 bench/report.py build/structure-42.json build/structure-8259.json
```

Audit the archived [first](results/structure-42.json) and [second](results/structure-8259.json)
runs and print throughput without rebuilding either driver.

```sh
python3 bench/report.py bench/results/structure-42.json bench/results/structure-8259.json
python3 bench/report.py --throughput bench/results/structure-42.json bench/results/structure-8259.json
```

## Six-library comparison

Across seven full documents and two runs, Rason's owned tree reached
**1.17–2.32×** the throughput of serde_json. The indexed document reached
**4.93–7.46×**. These are ratios of medians within each run. None of the
140 indexed sample pairs reached 10×.

The table shows the range of the two run medians in decimal input MB/s,
rounded to whole numbers. A single number means both medians round to the
same value. Each run uses one complete rotation of driver order, giving
10 timings per full-document driver, 7 per owned Git Tree driver and 6 per
borrowed Git Tree driver. The [first](results/structure-peers-42.json) and
[second](results/structure-peers-8259.json) runs reverse the starting order and
use the same Rason binary as the revision experiment above. The other four
driver executable hashes match the [previous comparison](results/utf8-peers-42.json).

In the first seven rows, Rason and simd-json each build an owned tree.
Rason Document builds an index, borrows unescaped strings and retains
numeric tokens. simdjson reuses parser storage and converts Canada
coordinates to doubles. An application needing numeric coordinates would
still have to convert Rason's tokens. On Canada, serde_json uses
`float_roundtrip` to match the reference. The simd-json column includes
restoring mutable input. The raw results also cover borrowed DOMs and
in-place parsing with input restoration outside the timer.

The remaining rows decode a Git Tree into structs with owned or borrowed
strings. The shuffled layout depends on the seed. Compare within a row.
See [driver details](PEERS.md#what-the-drivers-do) and
[correctness checks](PEERS.md#correctness-checks) for the input, storage
and rejection policies.

| Input | Rason | Rason Document | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 409–416 | 2,022–2,049 | 283–291 | 1,742–1,743 | 1,489–1,532 | 544–547 | 88 |
| serde-citm_catalog | 1,627–1,839 | 3,983–4,121 | 751–836 | 6,316–6,622 | 3,897–4,057 | 1,067–1,159 | 166–177 |
| serde-twitter | 1,264–1,265 | 3,025–3,036 | 547–549 | 6,457–6,490 | 3,380–3,400 | 847–854 | 129–131 |
| sonic-canada | 337–719 | 1,839–1,943 | 288–359 | 1,645–1,779 | 1,363–1,521 | 507–564 | 81–88 |
| sonic-citm_catalog | 621–649 | 1,906–1,941 | 294–300 | 2,507–2,545 | 1,895–1,931 | 351–367 | 51–56 |
| sonic-twitter | 982–1,018 | 3,207–3,320 | 430–449 | 5,239–5,266 | 3,123–3,216 | 630–640 | 102–104 |
| cpp-twitter | 1,160–1,249 | 2,883–3,035 | 505–539 | 6,438–6,507 | 3,297–3,349 | 833–849 | 113–126 |
| owned/original | 3,260–3,301 | — | 1,005–1,020 | 2,623–2,642 | 1,531–1,564 | 1,616–1,617 | 499–515 |
| owned/compact | 3,017–3,090 | — | 900–902 | 1,803–1,820 | 1,406–1,410 | 1,297–1,340 | 413–437 |
| owned/shuffled | 2,073–2,134 | — | 703–713 | 1,497–1,526 | 1,086–1,102 | 1,060–1,083 | 358 |
| owned/escaped | 2,167–2,197 | — | 768–819 | 1,763–1,775 | 1,280–1,302 | 1,311 | 331–333 |
| owned/extended | 2,298–2,490 | — | 879–917 | 1,982–2,030 | 1,286–1,363 | 1,186–1,207 | 389–418 |
| borrowed/original | 3,852–3,972 | — | 1,436–1,475 | 5,320–5,421 | 2,570–2,626 | 2,113–2,142 | — |
| borrowed/compact | 3,439–3,579 | — | 1,285–1,325 | 3,589–3,905 | 2,493–2,619 | 1,760–1,795 | — |
| borrowed/shuffled | 2,226–2,256 | — | 1,073–1,091 | 4,165–4,249 | 2,132–2,156 | 1,754–1,783 | — |
| borrowed/escaped | 2,415–2,451 | — | 1,005–1,012 | 3,642–3,696 | 1,877–1,916 | 1,714–1,741 | — |
| borrowed/extended | 2,368–2,455 | — | 1,177–1,190 | 3,077–3,157 | 1,781–1,796 | 1,448–1,458 | — |

- On both Canada files, the indexed reader processed more bytes per second
  than simdjson in both runs. Numeric conversion would add work for Rason.
  The owned tree varied substantially on sonic-canada, from 337 to 719 MB/s.
  Its ranking against simd-json changed between runs.
- simdjson led both CITM and all three Twitter files. On Serde Twitter,
  throughput was 6,457–6,490 MB/s for simdjson and 3,025–3,036 MB/s for
  Rason Document.
- On all five typed Git Tree layouts, Rason led when decoding to owned
  strings. simdjson led when borrowing strings.

The two runs retained 1,125 samples each and retried 67 and 32 invocations
under the same load guard. Before timing, the decoders agreed on 840
field orders and 4,342 unsigned integer values. All non-Go drivers rejected
62 invalid inputs in each ownership mode.

After [building the peer drivers](PEERS.md#reproduce), reproduce both
runs with the following commands.

```sh
python3 bench/peers.py --cpu 8 --max-busy 16 --cycles 1 --ms 30 --seed 42 --out build/structure-peers-42.json
python3 bench/peers.py --cpu 8 --max-busy 16 --cycles 1 --ms 30 --seed 8259 --reverse --out build/structure-peers-8259.json
python3 bench/report.py --throughput build/structure-peers-42.json build/structure-peers-8259.json
```

To audit the published samples or compare the two Rason representations
with serde_json, run

```sh
python3 bench/report.py --throughput bench/results/structure-peers-42.json bench/results/structure-peers-8259.json
python3 bench/report.py --group dom bench/results/structure-peers-42.json bench/results/structure-peers-8259.json
python3 bench/report.py --group dom --engine document bench/results/structure-peers-42.json bench/results/structure-peers-8259.json
```
