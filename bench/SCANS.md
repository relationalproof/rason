# How much faster can Rason parse the same document?

We compared Rason before (`c5a67ce`) and after (`199a2b8`) changing the
number and whitespace scanners. The [benchmark harness](scans.py) was
added in `f0b0ceb`. Both revisions expose the same public APIs.

## Results

**No upstream file reached 10×.** Indexed Canada gained 2.12–2.20×,
CITM gained 1.27–1.87× and Twitter stayed near parity. Serde Twitter
was 2% slower in the second run. Building the owned tree had smaller
gains and more variability, especially on Canada.

Each column shows the old median time per document divided by the new
median, with one column per seed. A ratio above 1 means higher throughput.

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| serde-canada | 2.19× | 2.20× | 1.44× | 1.14× |
| serde-citm_catalog | 1.87× | 1.79× | 1.33× | 1.36× |
| serde-twitter | 1.00× | 0.98× | 1.02× | 1.03× |
| sonic-canada | 2.12× | 2.13× | 1.21× | 1.45× |
| sonic-citm_catalog | 1.27× | 1.27× | 1.10× | 1.13× |
| sonic-twitter | 1.09× | 1.03× | 1.01× | 1.02× |
| cpp-twitter | 0.99× | 0.99× | 1.01× | 1.02× |

### Synthetic controls

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| padded-16384 | 1.08× | 1.10× | 1.08× | 1.10× |
| records | 1.16× | 1.16× | 1.04× | 1.04× |
| numbers | 1.75× | 1.73× | 1.62× | 1.61× |
| nested | 1.10× | 1.10× | 1.00× | 1.01× |
| digits | 1.02× | 1.10× | 1.08× | 1.07× |
| fraction-16 | 2.89× | 3.10× | 2.24× | 2.20× |
| fraction-64 | 9.99× | 9.92× | 5.63× | 5.58× |
| fraction-256 | 26.90× | 26.82× | 14.88× | 14.87× |
| fraction-1024 | 48.18× | 48.01× | 22.31× | 22.18× |
| fraction-4096 | 50.41× | 51.03× | 30.77× | 29.22× |
| mixed-padding | 11.50× | 11.79× | 11.78× | 11.57× |
| deep-tabs | 3.22× | 3.13× | 2.58× | 2.59× |

The 256-, 1,024- and 4,096-digit fractions and the mixed padding input
exceeded 10× in **all 24 paired rounds per API**. None of the 336
paired rounds on upstream files did. The 64-digit indexed case crossed
10× in only 7 of 24 pairs. Even 64 levels of tab indentation delivered
about 3× for the indexed parser, well below the mixed padding case.

The largest ratios describe long runs inside a small number of tokens.
For example, the 4,096-digit input has only 64 numbers. Shorter tokens,
many strings, and allocating containers leave less work for these
optimizations to remove.

## Six-library follow-up

A single [follow-up run](results/scans-peers-42.json) used the same new
Rason binary as the paired runs. All four external binary hashes match
the [earlier suite](PEERS.md), including both Rust builds.
The table gives median input MB/s for complete document construction.
The first Rason column builds an owned tree, as does simd-json here.
The [driver descriptions](PEERS.md#what-the-drivers-do) explain the
ownership, scratch storage and conversion differences.

| Input | Rason | Rason Document | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 772 | 1,925 | 333 | 1,769 | 1,583 | 579 | 92 |
| serde-citm_catalog | 1,705 | 3,423 | 831 | 6,600 | 4,076 | 1,145 | 177 |
| serde-twitter | 1,157 | 2,287 | 552 | 6,494 | 3,417 | 852 | 131 |
| sonic-canada | 724 | 1,834 | 356 | 1,745 | 1,487 | 553 | 86 |
| sonic-citm_catalog | 614 | 1,457 | 297 | 2,525 | 1,909 | 364 | 52 |
| sonic-twitter | 945 | 2,215 | 446 | 5,182 | 3,212 | 636 | 99 |
| cpp-twitter | 1,134 | 2,216 | 522 | 6,451 | 3,342 | 837 | 128 |

The indexed document had the highest median on both Canada variants in
this run. Rason retains validated number spellings. simdjson converts
coordinates to doubles and reuses parser-owned storage. Applications that
need doubles would pay an additional conversion cost in Rason. simdjson
had the highest median on both CITM files and all three Twitter files.

This is a cross-check with one full rotation, 10 samples per DOM driver,
7 per owned Git Tree driver and 6 per borrowed Git Tree driver. It retained
1,125 timings with 66 retries. Follow the [peer build instructions](PEERS.md#reproduce)
and run these commands for all drivers and typed results.

```sh
python3 bench/peers.py --cpu 8 --max-busy 16 --cycles 1 --ms 30 --seed 42 --out build/scans-peers-42.json
python3 bench/report.py --throughput build/scans-peers-42.json
```

## What changed

A cycle profile of the old indexed parser put about 37% of the Serde CITM
work in `long_space`. It looked for blocks of 32 ASCII spaces, then scanned
shorter indents byte by byte. The new [scanner](../src/parser.rt) finds
the first non-whitespace byte anywhere in a 32-byte block, including runs
of mixed space, tab, CR and LF. Full blocks can be followed by a 64-byte
comparison for long ASCII padding.

For Canada, the profile put about 89% of cycles in the recursive parser
including inlined number recognition. That percentage includes other work.
The [number scanner](../src/number.rt) now counts up to 32 consecutive
digits at a time. Full blocks use a fixed stride so the address of the next
load need not wait for a bit count. Scalar transitions handle the sign,
leading zero, decimal point, exponent marker and short input tails.

The [AnTT proof](../proofs/Digits.antt) relates each SIMD jump to the
original number automaton. The [UTF-8 proof](../proofs/Lib.antt) shows that
every accepted numeric token contains only ASCII. This permits a borrowed
string view of the exact token without a second UTF-8 scan. JSON strings
keep their UTF-8 checks. See the [proof boundary](../CONFORMANCE.md#proof-boundary).

A follow-up profile attributed about 58% of indexed Canada cycles to
the number scanner and 20% of indexed CITM cycles to `long_space`.
On Twitter the scanner took only about 2.5% of cycles. Reading strings
and checking UTF-8 together accounted for about 46%. These are sampled
shares within each build. Compiler inlining changes which function gets
the samples. Use the paired timings above to compare performance.

## Inputs and timing

- The [seven upstream files](PEERS.md#shared-datasets) represent three
  workloads. The runner checks their SHA-256 digests. Seeds change only
  generated inputs.
- The fraction series splits the same 262,144 pseudorandom decimal digits
  into arrays of numbers starting with `0.`. Longer fractions mean fewer
  values and separators. The two revisions always receive identical bytes
  within a row. Neither converts the token to a floating-point value.
- Mixed padding puts 256 KiB of repeated CR, LF, tab and space before the
  sole number in an array. Deep tabs wraps a 4,096-integer array in 64
  arrays and uses tab indentation. These are synthetic workloads.
- `document` builds the complete indexed tree and borrows unescaped strings
  and numbers. `parse` builds an owned `Value` tree. Both include disposal.
  We warm up and repeat the same in-memory bytes. Rates can reflect cache
  bandwidth. Disk I/O, output checking and serialization are outside the
  timer. Before timing, we compare the old output to the input with Python
  preserving numeric spellings, then require byte-identical output from
  both drivers. Document output goes through `to_value`.
- Both runs use Rattle `3237c1496` with proofs, O3 and whole-program
  optimization on logical CPU 8 of the [shared test machine](README.md#measured-environment).
  Each case has 12 rounds of two drivers in alternating order, targeting
  30 ms per timed sample. The second run reverses the starting order.
  The [load guard](load_guard.py) retries invocations above 16 busy CPUs
  or below 75% child CPU share. The guard cannot remove all scheduling,
  thermal or clock frequency effects. Small differences can be noise.
  We retained 912 samples per run, with 56 and 14 retries respectively.
  A separate worktree build reproduced the baseline binary hash.

## Reproduce

Start at the repository root with the [Rattle toolchain](../README.md#build).
Keep the worktree beside this checkout so the local Bazel dependency resolves.
Select an available logical CPU. First use may download the upstream fixtures.

```sh
git worktree add --detach ../rason-c5a67ce c5a67ce
(cd ../rason-c5a67ce && ./build.sh build //bench:rason_bench)
mkdir -p build
cp ../rason-c5a67ce/bazel-bin/bench/rason_bench build/before
./test.sh
./build.sh build //bench:rason_bench
python3 -m unittest discover -s bench
python3 bench/scans.py --before build/before --cpu 8 --max-busy 16 --seed 42 --out build/scans-42.json
python3 bench/scans.py --before build/before --cpu 8 --max-busy 16 --seed 8259 --reverse --out build/scans-8259.json
python3 bench/report.py build/scans-42.json build/scans-8259.json
```

To audit the archived samples ([42](results/scans-42.json),
[8259](results/scans-8259.json)) without building any drivers, run

```sh
python3 bench/report.py bench/results/scans-42.json bench/results/scans-8259.json
python3 bench/report.py --throughput bench/results/scans-42.json bench/results/scans-8259.json
```
