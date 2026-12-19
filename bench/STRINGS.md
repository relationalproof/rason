# Scanning unescaped JSON strings

We compared the byte parsers in Rason `42cc989` and `c5205c7`. The
[benchmark harness](scans.py) at `e732904` can reproduce both the earlier
[number and whitespace run](SCANS.md) and this string experiment.

The [UTF-8 follow-up](UTF8.md) revisits the mixed prose regression
and adds ten multilingual workloads and a longer ASCII control.

## Results

**Indexed parsing improved on all three Twitter fixtures** by 6–25%,
depending on the file and run. The owned tree gained 3–5% there.
CITM was sensitive to the input layout. Indexed parsing gained 22–23%
on the compact sonic-rs file and lost 3–6% on the Serde file. The
[two files](PEERS.md#shared-datasets) decode to the same JSON values.
Canada showed no consistent gain.

Each cell divides the previous median time per document by the new
median for the same input and API. Ratios above 1 mean higher throughput.
The column numbers are the seeds. The two runs use the same upstream
bytes and reverse the initial driver order.

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| serde-canada | 0.97× | 1.01× | 1.04× | 0.96× |
| serde-citm_catalog | 0.97× | 0.94× | 1.01× | 1.01× |
| serde-twitter | 1.07× | 1.06× | 1.03× | 1.04× |
| sonic-canada | 0.97× | 1.01× | 0.97× | 1.00× |
| sonic-citm_catalog | 1.22× | 1.23× | 1.04× | 1.04× |
| sonic-twitter | 1.22× | 1.25× | 1.04× | 1.04× |
| cpp-twitter | 1.08× | 1.07× | 1.04× | 1.05× |
| github | 1.07× | 1.08× | 1.10× | 1.09× |

### Generated controls

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| records | 1.11× | 1.10× | 1.02× | 1.01× |
| text | 0.95× | 0.95× | 0.95× | 0.95× |
| escapes | 1.12× | 1.11× | 1.12× | 1.10× |
| ascii-4 | 1.18× | 1.17× | 1.14× | 1.10× |
| ascii-12 | 1.08× | 1.09× | 1.08× | 1.07× |
| ascii-32 | 1.21× | 1.23× | 1.24× | 1.26× |
| ascii-128 | 1.15× | 1.18× | 1.12× | 1.14× |
| ascii-4096 | 1.69× | 1.64× | 1.30× | 1.29× |
| utf8-28 | 0.98× | 0.98× | 0.99× | 1.02× |
| utf8-896 | 0.99× | 0.99× | 0.99× | 1.00× |
| utf8-7168 | 0.99× | 1.00× | 1.00× | 0.91× |

The biggest gains came from long ASCII payloads. The mixed prose control
(`text`) lost about 5% on both APIs in both runs. It has an ASCII prefix
followed by multibyte text. The extra ASCII probe cannot replace UTF-8
validation there. The Unicode controls stayed close to parity except
for one 9% drop on the longest owned input. Across both runs that case
had a median paired ratio of 1.00×. No string case reached 10×.

## Why check ASCII while looking for the closing quote?

A cycle profile of the old indexed parser on Serde Twitter attributed
about 29% to the string reader and 19% to UTF-8 validation. On arrays
of short ASCII strings the validator accounted for about 23%. These
are sampled shares of total cycles on this machine. Inlining affects
where the samples appear.

The [reader](../src/parser.rt) checks 32 bytes at a time. Interpreted as
signed bytes, the values below 32 include both ASCII control codes and
all bytes with the high bit set. The same mask also checks for quotes
and backslashes. The first matching lane ends the plain ASCII prefix.
The reader can borrow that prefix directly when it reaches a JSON
delimiter or control character. The enclosing parser handles the
delimiter, decodes escapes or rejects the control character.

Runs that begin with a high byte go straight to the existing UTF-8 path.
When a high byte occurs later, delimiter scanning resumes there and the
validator checks the complete run. This keeps multibyte sequences intact
across block boundaries. A short tail can also take this path. The indexed
reader now inlines its string handling at keys and values.

The [AnTT proof](../proofs/StringScan.antt) connects the signed comparison
to the byte predicate. A [loop invariant](../proofs/Invariants.antt) proves
the borrowed slice is an in-bounds prefix of the input containing only
plain ASCII. This discharges the UTF-8 precondition for the private
conversion. The [test suite](../CONFORMANCE.md#reproduce-the-checks)
checks all 8,192 single-byte substitutions in the second block and
704 valid and malformed UTF-8 documents at different alignments.

An additional [CLI comparison](../tests/compare_strings.py) rotated
between the owned parser, indexed parser and validator. All 10,240 cases
matched the previous version in exit status, stdout and stderr, including
6,638 syntax error offsets.

## Method

- Each driver parses an entire document from the same in-memory bytes
  and drops the result. `Document` stores an index and borrows unescaped
  strings. `Value` allocates its own strings. The Git Tree is parsed
  generically, without a schema. The runner verifies the input against
  the earlier output, preserving number spellings, and requires both
  drivers to emit byte-identical JSON before timing.
- The [seven shared fixtures](PEERS.md#shared-datasets) and the
  [Git Tree](documents.py) have pinned hashes. The generated arrays
  hold close to 256 KiB of string payload, excluding quotes, separators
  and brackets. The suffix in each ASCII or UTF-8 label counts bytes
  per string. ASCII uses seeded alphanumeric text. The Unicode arrays
  repeat `水🌍` starting at the first byte. The other controls use the
  existing [record, mixed prose and escape generators](run.py).
- Both runs use logical CPU 8 on the [shared test host](README.md#measured-environment)
  with Rattle `3237c1496`, proofs enabled, O3 and whole-program optimization.
  The benchmark alternates order in 12 rounds per input and API. Each
  timed sample targets 30 ms. The second seed reverses the starting order.
  The [load guard](load_guard.py) retries an invocation above 16 busy CPUs
  or below 75% child CPU share. Clock speeds and scheduling can still vary.
  We retained 912 samples per run and retried 58 and 19 invocations,
  respectively. The baseline executable hash matches the new parser in
  the [previous experiment](results/scans-42.json).

## Reproduce

Start at the repository root after [building Rattle](../README.md#build).
A sibling worktree keeps the relative Bazel dependency valid. Choose an
available CPU. The runner fetches missing fixtures on first use.

```sh
git worktree add --detach ../rason-42cc989 42cc989
(cd ../rason-42cc989 && ./build.sh build //bench:rason_bench //cli:rason_cli)
mkdir -p build
cp ../rason-42cc989/bazel-bin/bench/rason_bench build/before-strings
./test.sh
python3 tests/compare_strings.py --before ../rason-42cc989/bazel-bin/cli/rason_cli
./build.sh build //bench:rason_bench
python3 -m unittest discover -s bench
python3 bench/scans.py --strings --before build/before-strings --cpu 8 --max-busy 16 --seed 42 --out build/strings-42.json
python3 bench/scans.py --strings --before build/before-strings --cpu 8 --max-busy 16 --seed 8259 --reverse --out build/strings-8259.json
python3 bench/report.py build/strings-42.json build/strings-8259.json
```

To audit the recorded [first](results/strings-42.json) and
[second](results/strings-8259.json) runs without building the drivers, run

```sh
python3 bench/report.py bench/results/strings-42.json bench/results/strings-8259.json
python3 bench/report.py --throughput bench/results/strings-42.json bench/results/strings-8259.json
```
