# SIMD validation of UTF-8 in JSON strings

Rason `93af316` processed arrays of long multilingual strings at
**3.03–3.57× the indexed throughput of Rason `a97ef73`**. Building an
owned tree on those same ten inputs reached 2.81–3.48×. Each string
contains about 1 or 8 KiB of accented Latin, Chinese, Korean, emoji or
mixed text. The [runner](scans.py) at `b31a8e9` measures complete
document parsing. No median in this revision comparison reached 10×.

## Shared inputs

On the three Twitter files, indexed throughput rose 6–8% and owned
throughput rose 1–2%. The indexed Serde CITM result improved by 6–7%.
The compact sonic-rs CITM result stayed flat. The two owned sonic-rs
Canada measurements moved in opposite directions, so we cannot draw
a conclusion about that case. The Git Tree here uses generic parsing.

Each ratio divides the earlier median time per document by the new
median. Higher is better. The columns give the API and run seed.

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| serde-canada | 1.00× | 0.98× | 0.97× | 1.01× |
| serde-citm_catalog | 1.07× | 1.06× | 1.00× | 1.03× |
| serde-twitter | 1.07× | 1.06× | 1.02× | 1.01× |
| sonic-canada | 1.00× | 0.99× | 0.89× | 1.12× |
| sonic-citm_catalog | 1.00× | 1.00× | 1.01× | 0.99× |
| sonic-twitter | 1.08× | 1.07× | 1.01× | 1.01× |
| cpp-twitter | 1.06× | 1.06× | 1.02× | 1.02× |
| github | 1.05× | 1.04× | 0.98× | 0.97× |

## Generated controls

The mixed prose control (`text`) reached 2.04–2.06× on the indexed
path and 1.79–1.80× on the owned path. It had lost about 5% in the
[earlier ASCII experiment](STRINGS.md). The main regression here was
on 4 and 8 KiB pure ASCII strings. Indexed throughput fell 13–17%
and owned throughput fell 8–9%. The ASCII prefix loop is unchanged
in source and these runs bypass the new validator. We have not
isolated the cause of that slowdown. The shorter ASCII controls were
within 4% of the previous revision.

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| records | 1.07× | 1.05× | 1.02× | 1.01× |
| text | 2.06× | 2.04× | 1.80× | 1.79× |
| escapes | 0.98× | 0.98× | 0.99× | 0.98× |
| ascii-4 | 1.00× | 1.00× | 0.99× | 1.00× |
| ascii-12 | 1.00× | 1.01× | 1.01× | 1.01× |
| ascii-32 | 1.04× | 1.00× | 0.99× | 1.02× |
| ascii-128 | 1.01× | 1.01× | 1.00× | 1.01× |
| ascii-4096 | 0.87× | 0.86× | 0.91× | 0.92× |
| utf8-28 | 1.01× | 1.03× | 1.07× | 0.97× |
| utf8-896 | 3.30× | 3.16× | 2.58× | 2.84× |
| utf8-7168 | 3.39× | 3.21× | 3.22× | 3.15× |
| latin-1020 | 3.32× | 3.36× | 2.86× | 2.81× |
| latin-8190 | 3.03× | 3.03× | 3.29× | 3.32× |
| cjk-1008 | 3.41× | 3.35× | 2.88× | 2.85× |
| cjk-8184 | 3.40× | 3.48× | 3.18× | 3.14× |
| hangul-1012 | 3.40× | 3.57× | 3.03× | 3.03× |
| hangul-8188 | 3.33× | 3.40× | 3.48× | 3.44× |
| emoji-1024 | 3.35× | 3.31× | 2.94× | 2.89× |
| emoji-8192 | 3.49× | 3.51× | 3.23× | 3.21× |
| mixed-1023 | 3.19× | 3.26× | 2.82× | 2.83× |
| mixed-8184 | 3.46× | 3.50× | 3.17× | 3.19× |
| ascii-8192 | 0.83× | 0.83× | 0.91× | 0.92× |

## How it works

The [string scanner](../src/parser.rt) first looks for a delimiter,
a control character or a non-ASCII byte. When a run needs UTF-8
validation, the [reader](../src/utf8.rt) uses the standard library for
runs shorter than 64 bytes. Longer runs get a block check.

1. For each group of 32 bytes, a signed comparison finds continuation
   bytes (0x80 through 0xBF). Three masks mark leading bytes that require
   at least one, two or three continuations. Shift them left by one, two
   and three places respectively and add the results to the carry.
2. Compare the low 32 bits with the actual continuation mask. The upper
   bits describe pending continuations in the next group. An overlapping
   lead would already have failed at the lane that required a continuation.
   The [inductive proof](../proofs/Utf8Steps.antt) establishes this even
   though the implementation uses addition.
3. A second vector starts one byte later. This lets lane 31 check its
   successor too. The [byte rules](../specs/Utf8.antt) exclude invalid
   leads, overlong encodings, surrogate code points and values above
   U+10FFFF together with the continuation check.
4. Finish any pending continuations before checking the remaining suffix
   with the standard library. A failed check sends the full run through
   the standard validator. The [contract](../CONFORMANCE.md#proof-boundary)
   establishes UTF-8 validity and byte preservation for the borrowed string.

The [native differential tests](../src/utf8/tests.rt) check the reader
against the standard library. For valid long inputs they also require
the vector loop to leave at most 32 bytes. A separate [CLI comparison](../tests/compare_strings.py)
matched the previous parser on all 10,240 inputs, including the diagnostics
for 6,638 rejected documents.

## Method

- Both executables parse the same in-memory JSON bytes and drop the result
  each iteration. `Document` borrows unescaped strings and builds an index.
  `Value` copies the strings and owns the tree. The [runner](scans.py)
  checks the baseline output against the input with Python, preserving
  numeric spellings, and requires byte-identical JSON from both binaries.
- The [seven upstream files](PEERS.md#shared-datasets) and the untyped
  Git Tree use pinned bytes. The other controls include records, prose
  (`text`), escaped strings, seeded alphanumeric text and repeated phrases.
  The suffix on each string array gives bytes per string, excluding quotes.
  Each such array contains about 256 KiB of payload. The new multilingual
  controls repeat whole phrases up to 1 or 8 KiB. Their bytes are identical
  across seeds. Repetition and warm caches limit how these numbers generalize.
- Both runs use logical CPU 8 on the [shared AMD Ryzen AI MAX+ 395 host](README.md#measured-environment)
  with Rattle `3237c1496`, proofs enabled, O3 and whole-program optimization.
  The drivers alternate for 12 rounds per input and API, targeting 30 ms
  per sample. Seed 8259 reverses the initial order. The [load guard](load_guard.py)
  retries invocations above 16 busy CPUs or below 75% child CPU share.
  The guard cannot eliminate changes in clock speed or contention.
  The two runs retained 1,440 samples each and retried 81 and 29
  invocations respectively. The baseline executable hash matches the
  [previous string experiment](results/strings-42.json).

### Where the cycles went

On `cjk-1008`, the standard UTF-8 validator accounted for about 89% of
sampled user cycles on the old indexed parser. With the new reader it
accounted for 7%, the SIMD loop for 61% and the enclosing string reader
for 27%. These are symbol shares from a separate Linux `perf` run on CPU 3.
Inlining affects attribution. The reader still scans for the end of a
string before validating its bytes.

To inspect the same code paths after building both drivers, run

```sh
PYTHONPATH=bench python3 -c 'import scans,sys; sys.stdout.buffer.write(dict(scans.unicode_inputs(42))["cjk-1008"])' >build/utf8-cjk.json
for driver in build/before-utf8 bazel-bin/bench/rason_bench; do
  perf record -o build/utf8.perf -e cycles:u -F 2999 -- taskset -c 3 "$driver" document 24000 <build/utf8-cjk.json
  perf report -i build/utf8.perf --stdio --no-children --percent-limit 2 --sort symbol
done
```

## Reproduce

Start at the repository root after [building Rattle](../README.md#build).
The sibling worktree preserves the relative Bazel dependency. Select an
available logical CPU and allow the runner to fetch missing fixtures.

```sh
git worktree add --detach ../rason-a97ef73 a97ef73
(cd ../rason-a97ef73 && ./build.sh build //bench:rason_bench //cli:rason_cli)
mkdir -p build
cp ../rason-a97ef73/bazel-bin/bench/rason_bench build/before-utf8
./test.sh
python3 tests/compare_strings.py --before ../rason-a97ef73/bazel-bin/cli/rason_cli
./build.sh build //bench:rason_bench
python3 -m unittest discover -s bench
python3 bench/scans.py --utf8 --before build/before-utf8 --cpu 8 --max-busy 16 --seed 42 --out build/utf8-42.json
python3 bench/scans.py --utf8 --before build/before-utf8 --cpu 8 --max-busy 16 --seed 8259 --reverse --out build/utf8-8259.json
python3 bench/report.py build/utf8-42.json build/utf8-8259.json
```

Audit the archived [first](results/utf8-42.json) and [second](results/utf8-8259.json)
runs and print throughput without rebuilding either driver.

```sh
python3 bench/report.py bench/results/utf8-42.json bench/results/utf8-8259.json
python3 bench/report.py --throughput bench/results/utf8-42.json bench/results/utf8-8259.json
```
