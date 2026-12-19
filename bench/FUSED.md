# Finding JSON string boundaries during UTF-8 validation

Rason `ef9194c` reuses ASCII it has already checked and looks for
delimiters inside the UTF-8 block loop. The baseline is `a72252a`,
the revision that published the [previous comparison](UTF8.md). Both
drivers are Rason. These numbers measure the impact of changing the
reader, with the same parser API and input on both sides.

## Moving one character

The [runner](scans.py) moves a single `水` from the start (`early`) to
the end (`late`) of each otherwise ASCII string. The count of characters
and the byte length stay fixed. Each cell divides the earlier median
time per document by the new median for the same input. The column
numbers are seeds. A ratio above 1 means higher throughput.

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| early-128 | 0.99× | 0.96× | 0.93× | 0.95× |
| late-128 | 1.35× | 1.37× | 1.27× | 1.25× |
| early-1024 | 0.94× | 0.95× | 0.99× | 0.98× |
| late-1024 | 3.39× | 3.37× | 2.12× | 2.15× |
| early-8192 | 1.09× | 1.06× | 1.05× | 1.06× |
| late-8192 | 5.46× | 5.24× | 3.23× | 3.21× |

With the multibyte character at the end of an 8 KiB string, the
indexed parser reached **5.24–5.46×** the previous throughput. The
owned tree reached **3.21–3.23×**. Moving that character to the front
reduced the indexed gain to 6–9%. At 1 KiB the early case lost 5–6%.
Reusing an ASCII prefix accounts for the largest gains here. No
median reached 10×.

## Shared files

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| serde-canada | 1.03× | 1.00× | 0.90× | 0.99× |
| serde-citm_catalog | 0.93× | 0.92× | 0.96× | 1.00× |
| serde-twitter | 0.98× | 0.97× | 1.00× | 1.00× |
| sonic-canada | 1.00× | 0.99× | 1.00× | 0.98× |
| sonic-citm_catalog | 1.00× | 1.01× | 1.01× | 1.01× |
| sonic-twitter | 1.01× | 0.94× | 1.01× | 1.00× |
| cpp-twitter | 0.98× | 0.97× | 1.00× | 1.00× |
| github | 0.94× | 0.95× | 1.00× | 0.99× |

The [seven shared files](PEERS.md#shared-datasets) showed no consistent
speedup for indexed parsing. Serde CITM lost 7–8%, and the Serde and C++
Twitter fixtures lost 2–3%. The sonic-rs Twitter results moved in opposite
directions. Generic Git Tree parsing lost 5–6% on the indexed path.
The owned tree stayed within 1% on the three Twitter inputs. Owned
Serde Canada varied considerably, with a 10% drop in one run and a
1% drop in the other. The [six-library results](UTF8.md#six-library-comparison)
belong to the baseline binary.

## Other controls

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| records | 0.97× | 0.96× | 0.97× | 0.97× |
| text | 0.93× | 0.94× | 0.99× | 1.07× |
| escapes | 0.99× | 1.01× | 0.98× | 1.02× |
| ascii-4 | 0.99× | 0.99× | 1.02× | 1.02× |
| ascii-12 | 1.01× | 1.00× | 1.01× | 1.02× |
| ascii-32 | 0.98× | 1.00× | 0.99× | 0.98× |
| ascii-128 | 1.00× | 1.01× | 0.99× | 0.98× |
| ascii-4096 | 1.14× | 1.12× | 1.03× | 1.05× |
| utf8-28 | 1.04× | 1.02× | 0.99× | 1.00× |
| utf8-896 | 1.07× | 1.03× | 1.00× | 1.01× |
| utf8-7168 | 1.07× | 1.07× | 1.13× | 1.06× |
| latin-1020 | 0.98× | 0.98× | 1.01× | 1.00× |
| latin-8190 | 1.18× | 1.19× | 1.02× | 1.02× |
| cjk-1008 | 1.04× | 0.97× | 0.99× | 0.98× |
| cjk-8184 | 1.05× | 1.03× | 1.05× | 1.04× |
| hangul-1012 | 1.09× | 1.00× | 0.99× | 1.00× |
| hangul-8188 | 1.16× | 1.05× | 1.04× | 1.04× |
| emoji-1024 | 1.04× | 1.02× | 1.01× | 1.01× |
| emoji-8192 | 1.10× | 1.06× | 1.06× | 1.06× |
| mixed-1023 | 0.99× | 1.00× | 1.01× | 1.01× |
| mixed-8184 | 1.07× | 1.12× | 1.05× | 1.05× |
| ascii-8192 | 1.23× | 1.24× | 1.00× | 1.05× |

The five multilingual arrays near 8 KiB gained 3–19% on the indexed
path and 2–6% on the owned path. The corresponding 1 KiB results were
mixed. Indexed pure ASCII at 4 and 8 KiB improved by 12–24%, while the
shorter ASCII inputs were within 2%. Pure ASCII typically bypasses the
validator. The change in that loop's throughput may depend on generated
code layout. Indexed mixed prose (`text`) lost 6–7% in both runs.

## What changed

The [previous reader](UTF8.md) located a whole run of unescaped bytes
before invoking the UTF-8 validator. The new [parser](../src/parser.rt)
still borrows plain ASCII directly. When a string switches to multibyte
text after at least 32 bytes of verified ASCII, the validator starts
at that boundary. For a shorter prefix the parser first checks whether
the delimiter fits in one vector. Short runs can use the standard library
directly.

The [long-run reader](../src/utf8.rt) checks for JSON delimiters and
validates UTF-8 in the same loop over 32-byte blocks. It can stop with a
partially consumed code point. It finishes any pending continuations,
then locates the delimiter in the remainder and validates the suffix.
The first and last blocks can be examined more than once. A failed
probe falls back to a delimiter scan and standard UTF-8 validation.
This preserves the original diagnostic position even on malformed input.

The [byte masks](../proofs/Utf8Masks.antt) and [induction](../proofs/Utf8Steps.antt)
connect each block to the standard validator. Because the end of a string
is unknown during the scan, the [loop invariant](../proofs/Invariants.antt)
now holds for every possible ending at or beyond the cursor. This lets
the [prefix proof](../proofs/Utf8.antt) establish that a completed prefix is
valid UTF-8 in isolation. The [boundary proof](../proofs/StringRun.antt)
shows that `run` stops at the first quote, backslash, control byte or
end of input. These guarantees cover the reader under its stated
preconditions. See the [proof boundary](../CONFORMANCE.md#proof-boundary)
for the rest of the parser.

The [native tests](../src/utf8/tests.rt) compare offsets and returned
strings with a scalar search and the standard library. The
[CLI comparison](../tests/compare_strings.py) matched the baseline on
10,240 inputs including 6,638 syntax errors with identical offsets.
The optional `--long` comparison adds 2,880 mixed documents through all
three CLI modes. All 8,640 results agreed, including 6,912 rejections.

## Method

- Each iteration parses and drops the full document from in-memory bytes.
  The indexed `Document` borrows unescaped strings and the owned `Value`
  copies them. The [runner](scans.py) uses Python to check the baseline
  result against the input, retaining number spellings, and checks
  byte-for-byte equality of both outputs before timing.
- The [previous suite](UTF8.md#method) supplies the first 30 inputs.
  The six new controls use arrays of 128, 1,024 or 8,192 byte strings.
  Quotes and punctuation sit outside the 256 KiB of string contents.
  Repeated strings and warm caches make these synthetic cases particularly
  sensitive to the scanning loop. The paired strings have the same
  contents across seeds.
- Both runs use logical CPU 8 on the [shared Ryzen AI MAX+ 395 host](README.md#measured-environment),
  Rattle `3237c1496`, proofs enabled, O3 and whole-program optimization.
  Each driver ran 12 samples per input and API, targeting 30 ms each.
  The order alternated, with seed 8259 starting in reverse. The [load
  guard](load_guard.py) retries invocations above 16 busy CPUs or below
  75% child CPU share. Other jobs, scheduling and clock speeds can still
  affect timings.
  We retained 1,728 samples per run and retried 257 and 91 invocations
  respectively. The baseline executable hash matches the Rason binary
  in the [previous experiment](results/utf8-42.json).

### Profile of a late multibyte character

On the indexed `late-8192` case, the baseline's UTF-8 block validator
accounted for roughly 73% of sampled user cycles. The new `utf8::run`
accounted for about 9%. Most of the work moved to the enclosing string
reader, which includes the ASCII loop. These symbol shares depend on
inlining. Throughput comes from the separate paired benchmark.

After building the drivers, inspect the same workload with Linux `perf`.

```sh
PYTHONPATH=bench python3 -c 'import scans,sys; sys.stdout.buffer.write(dict(scans.fused_inputs(42))["late-8192"])' >build/late.json
for driver in build/before-fused bazel-bin/bench/rason_bench; do
  perf record -o build/fused.perf -e cycles:u -F 2999 -- taskset -c 3 "$driver" document 36000 <build/late.json
  perf report -i build/fused.perf --stdio --no-children --percent-limit 2 --sort symbol
done
```

## Reproduce

Start at the repository root after [building Rattle](../README.md#build).
The sibling worktree preserves the relative Bazel dependency. Select an
available logical CPU and allow the runner to fetch missing fixtures.

```sh
git worktree add --detach ../rason-a72252a a72252a
(cd ../rason-a72252a && ./build.sh build //bench:rason_bench //cli:rason_cli)
mkdir -p build
cp ../rason-a72252a/bazel-bin/bench/rason_bench build/before-fused
./test.sh
python3 tests/compare_strings.py --before ../rason-a72252a/bazel-bin/cli/rason_cli
python3 tests/compare_strings.py --long --before ../rason-a72252a/bazel-bin/cli/rason_cli
./build.sh build //bench:rason_bench
python3 -m unittest discover -s bench
python3 bench/scans.py --fused --before build/before-fused --cpu 8 --max-busy 16 --seed 42 --out build/fused-42.json
python3 bench/scans.py --fused --before build/before-fused --cpu 8 --max-busy 16 --seed 8259 --reverse --out build/fused-8259.json
python3 bench/report.py build/fused-42.json build/fused-8259.json
```

Audit the archived [first](results/fused-42.json) and [second](results/fused-8259.json)
runs and print throughput without rebuilding either driver.

```sh
python3 bench/report.py bench/results/fused-42.json bench/results/fused-8259.json
python3 bench/report.py --throughput bench/results/fused-42.json bench/results/fused-8259.json
```
