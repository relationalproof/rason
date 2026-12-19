# Indexing consecutive numbers in JSON arrays

Compared with `0ba3788`, Rason `bbd31e7` improved indexed throughput by
**11%** on a flat array of decimals and **28–30%** on a flat array of
single digits. On two Canada files the ratios ranged from 0.94× to
1.02×. Indexing Serde Twitter lost 3–9%. There was no consistent gain
across the seven upstream files.

## What the reader does

The [index reader](../src/parser/document.rt) already knows when it is
reading an array element. After seeing a number in that context it keeps
a local cursor and emits number nodes until the next byte pair stops
looking like a comma followed by another number. Every token still passes
through the [number scanner](../src/number.rt). A minus sign starts a
candidate and the scanner must reject it if a digit does not follow.

Whitespace, mixed members and closing delimiters return to the usual
separator check. That check still rejects missing commas and trailing
commas. At the root and in object values the reader consumes one number.
This prevents an input such as `{"a":1,2}` from slipping through. The
same loop serves the borrowed index, validation and skipping an unknown
field during typed decoding. The node layout and capacity limit are
unchanged.

The total `number_at` helper proves the returned spelling is a valid
number and exactly matches the consumed bytes. Its next offset advances
and stays within bounds. The [conformance guide](../CONFORMANCE.md#proof-boundary)
describes the limits of this proof. Native tests check subtree ends and
skipped fields. The generated cases include 233 valid inputs and 1,473
invalid inputs around numeric runs. The two CLI comparisons matched the
baseline on all 26,226 outcomes, including 21,243 syntax error offsets.

## Comparing revisions

The [runner](scans.py) times parsing and dropping the complete document
from in-memory bytes. Before timing, Python checks the earlier output
against the input while preserving number spellings. Both revisions must
produce byte-identical output. `Document` builds a read-only index and
borrows unescaped strings. `Value` builds an owned tree and uses a
separate parser. Both retain exact number spellings.

We used logical CPU 8 on the [shared Ryzen AI MAX+ 395](README.md#measured-environment),
Rattle `3237c1496`, normal proofs, O3 and whole-program optimization.
The earlier executable matches the one from the
[number scanner benchmark](results/numbers-42.json). Each run alternated
eight rounds per input and API, targeting 20 ms per driver sample. The
second run reversed the starting order. The [load guard](load_guard.py)
retries a sample above 16 busy CPUs or below 75% child CPU share. We
allowed up to 1,800 seconds for each sample to clear these checks. The
default is 300 seconds. Clock speed and competing work on this shared
host still affect the results. The runs retained 1,120 samples each and
retried 102 and 28 invocations respectively.

Each cell divides the earlier median time per document by the new median
on the same input. The column numbers identify the seeds. A ratio above
1 indicates greater throughput.

### Row width and mixed members

The [array inputs](scans.py) keep all 16,384 decimal spellings in the
same order within each seed. The first seven layouts group the tokens
into rows of different widths. The last row can be short. The remaining
layouts use a flat array with bare commas, spaces on both sides of each
comma or a null after each number.

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| rows-1 | 1.02× | 1.02× | 1.01× | 0.99× |
| rows-2 | 1.03× | 1.06× | 1.00× | 1.01× |
| rows-3 | 1.05× | 1.05× | 1.00× | 0.99× |
| rows-4 | 1.07× | 1.07× | 0.99× | 1.02× |
| rows-8 | 1.11× | 1.09× | 0.99× | 1.00× |
| rows-32 | 1.11× | 1.10× | 1.00× | 1.00× |
| rows-1024 | 1.10× | 1.10× | 0.86× | 0.99× |
| flat-decimals | 1.11× | 1.11× | 0.99× | 1.00× |
| spaced-decimals | 1.04× | 1.03× | 0.99× | 0.99× |
| alternating | 0.98× | 0.96× | 1.02× | 1.01× |

The two-column case gained 3–6%. At 32 and 1,024 numbers per row,
the gain reached 10–11%. Spaces between numbers reduced the gain to
3–4%. Alternating numbers and nulls lost 2–4%. In the owned parser,
the first run lost 14% on 1,024-column rows. That loss shrank to 1%
in the second run. The owned parser does not use the new loop.

### Shared inputs

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| serde-canada | 0.94× | 1.00× | 1.05× | 0.99× |
| serde-citm_catalog | 0.99× | 0.94× | 1.03× | 1.02× |
| serde-twitter | 0.97× | 0.91× | 1.01× | 1.01× |
| sonic-canada | 1.02× | 1.01× | 0.93× | 1.10× |
| sonic-citm_catalog | 0.98× | 1.00× | 0.97× | 0.99× |
| sonic-twitter | 1.02× | 1.02× | 0.99× | 1.00× |
| cpp-twitter | 0.99× | 0.98× | 1.02× | 1.01× |
| github | 1.00× | 1.00× | 1.06× | 1.05× |

The first seven rows use the [shared files](PEERS.md#shared-datasets).
The last row measures generic parsing of a Git Tree. The median of
the 16 paired ratios for each Canada file was 1.01×. The variation
in those pairings was larger than the observed gains. Serde CITM lost
1–6% and the C++ Twitter file lost 1–2%.

### Other controls

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| small | 1.12× | 1.11× | 1.14× | 0.98× |
| padded-16384 | 1.02× | 1.01× | 0.97× | 1.02× |
| records | 1.06× | 1.06× | 0.97× | 0.99× |
| numbers | 1.03× | 1.03× | 0.96× | 0.98× |
| text | 1.00× | 0.99× | 1.01× | 0.99× |
| escapes | 1.01× | 1.01× | 0.99× | 0.99× |
| nested | 1.15× | 1.05× | 1.06× | 1.08× |
| bazel-lock | 1.01× | 0.98× | 1.00× | 1.01× |
| digits | 1.28× | 1.30× | 1.01× | 0.98× |

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| layout-compact | 1.00× | 1.01× | 1.02× | 1.02× |
| layout-spaces | 1.01× | 1.02× | 0.97× | 0.99× |
| layout-tabs | 1.20× | 1.19× | 0.98× | 0.99× |
| layout-mixed | 1.21× | 1.20× | 0.98× | 0.98× |
| flat-scalars | 1.16× | 1.14× | 0.96× | 1.00× |
| empty-containers | 1.10× | 1.07× | 1.02× | 1.00× |
| deep | 0.97× | 0.97× | 0.99× | 1.01× |
| mixed-padding | 0.99× | 0.99× | 1.00× | 0.98× |

These controls come from the [container experiment](STRUCTURE.md).
Some inputs, including empty containers, have no numeric runs. The
measurements capture the complete binary, including changes in code
layout. The deep input lost 3% in both runs.

## Reproduce

Start at the repository root after [building Rattle](../README.md#build).
The sibling worktree preserves the relative Bazel dependency. Select an
available logical CPU and allow the runner to fetch missing fixtures.

```sh
git worktree add --detach ../rason-0ba3788 0ba3788
(cd ../rason-0ba3788 && ./build.sh build //bench:rason_bench //cli:rason_cli)
mkdir -p build
cp ../rason-0ba3788/bazel-bin/bench/rason_bench build/before-arrays
./test.sh
python3 tests/compare_numbers.py --before ../rason-0ba3788/bazel-bin/cli/rason_cli
python3 tests/compare_containers.py --before ../rason-0ba3788/bazel-bin/cli/rason_cli
./build.sh build //bench:rason_bench
python3 -m unittest discover -s bench
python3 bench/scans.py --arrays --cycles 4 --ms 20 --before build/before-arrays --cpu 8 --max-busy 16 --busy-timeout 1800 --seed 42 --out build/arrays-42.json
python3 bench/scans.py --arrays --cycles 4 --ms 20 --before build/before-arrays --cpu 8 --max-busy 16 --busy-timeout 1800 --seed 8259 --reverse --out build/arrays-8259.json
python3 bench/report.py build/arrays-42.json build/arrays-8259.json
```

Audit the archived [first](results/arrays-42.json) and [second](results/arrays-8259.json)
runs and print throughput without rebuilding either driver.

```sh
python3 bench/report.py bench/results/arrays-42.json bench/results/arrays-8259.json
python3 bench/report.py --throughput bench/results/arrays-42.json bench/results/arrays-8259.json
```

## Instructions and branches

A separate Linux `perf stat` run counted user-space instructions and
branches on logical CPU 5. Each cell is the total for one process
running a warmup and 200 indexed parses, including startup and input
handling. All counters ran for 100% of the requested time. These are
instruction counts. Throughput also depends on instruction cost, memory
traffic, clock speed and scheduling.

| Input | Instructions before | Instructions after | Change | Branches before | Branches after | Change |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 4,538,794,892 | 4,025,533,304 | -11.3% | 1,071,819,909 | 1,004,908,157 | -6.2% |
| sonic-canada | 4,538,736,329 | 4,025,476,082 | -11.3% | 1,071,808,593 | 1,004,896,997 | -6.2% |
| serde-citm_catalog | 1,958,412,339 | 1,919,505,604 | -2.0% | 419,035,393 | 417,987,513 | -0.3% |
| serde-twitter | 866,043,977 | 858,112,608 | -0.9% | 174,748,153 | 175,117,092 | +0.2% |
| rows-2 | 683,070,605 | 607,330,193 | -11.1% | 162,439,223 | 152,560,085 | -6.1% |
| rows-32 | 537,964,368 | 397,389,082 | -26.1% | 131,565,468 | 103,162,064 | -21.6% |
| alternating | 807,943,263 | 811,235,815 | +0.4% | 191,108,799 | 207,574,945 | +8.6% |
| spaced-decimals | 702,813,398 | 679,763,936 | -3.3% | 172,314,717 | 178,901,492 | +3.8% |

The two Canada fixtures and the two-column control executed about 11%
fewer instructions. With 32 numbers per row, the reduction reached 26%.
Alternating numbers and nulls cost 8.6% more branches. Each number in
that case begins a run but the next element always needs normal dispatch.

After building both revisions, reproduce the counts with the following
commands. Change CPU 5 if necessary.

```sh
mkdir -p build/acount
PYTHONPATH=bench python3 - <<'PY'
from pathlib import Path
from scans import array_inputs

for name, data in array_inputs(42):
    if name in {"serde-canada", "sonic-canada", "serde-citm_catalog", "serde-twitter",
                "rows-2", "rows-32", "alternating", "spaced-decimals"}:
        Path(f"build/acount/{name}.json").write_bytes(data)
PY
for input in build/acount/*.json; do
  for driver in build/before-arrays bazel-bin/bench/rason_bench; do
    echo "$input $driver"
    perf stat -x, -e instructions:u,branches:u -- taskset -c 5 "$driver" document 200 <"$input" >/dev/null
  done
done
```

## Six-library comparison

**Does Rason reach 10× the throughput of serde_json?** On Serde Canada
the indexed reader reached 9.72× in the first run and 10.83× in the second.
Each ratio divides the two drivers' median throughputs in one run.
We also paired samples from the same round as the ten drivers rotated.
Twelve of 20 pairs reached 10×. The median across all 20 was 10.14×.

Both drivers slowed down in the second run. Rason Document went from
3,144.0 to 3,079.3 MB/s (−2%) and serde_json went from 323.4 to
284.4 MB/s (−12%). The larger drop for serde_json explains the higher
ratio. On sonic-rs Canada the two ratios were 8.18× and 8.72×. Across
all seven documents, 13 of 140 pairs reached 10×. These measurements
do not establish a consistent tenfold advantage.

Across all seven full documents the owned tree reached **1.76–2.31×**
and the read-only index reached **4.93–10.83×** the throughput of
serde_json. These ranges use the two within-run ratios for each file.

In both runs Rason Document led on the two Canada files and simdjson
led on the five CITM and Twitter files. For the typed Git Tree workload,
Rason led on all five layouts with owned strings and simdjson led on
all five with borrowed strings.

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

The [first](results/arrays-peers-42.json) and
[second](results/arrays-peers-8259.json) runs use the same Rason executable
as the revision experiment. The other four executables match the
[previous comparison](results/numbers-peers-42.json). The starting
order was reversed for the second run. Each run rotated through all
drivers once per input, with 10 samples per full document driver, 7 per
owned typed driver and 6 per borrowed typed driver. The target was 30 ms
per sample with the same CPU and load guard. All decoders matched 840
field orders and 4,342 unsigned values. All non-Go typed drivers rejected
62 invalid inputs in each ownership mode.
We retained 1,125 samples per run. The load guard triggered 26 retries
in the first run and 61 in the second.

| Input | Rason | Rason Document | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|
| serde-canada | 518–573 | 3,079–3,144 | 284–323 | 1,737–1,761 | 1,547–1,568 | 557–570 | 87–91 |
| serde-citm_catalog | 1,766–1,842 | 3,990–4,060 | 769–824 | 6,477–6,561 | 4,019–4,053 | 1,128–1,131 | 172–178 |
| serde-twitter | 1,226–1,273 | 2,925–2,979 | 537–551 | 6,462–6,531 | 3,357–3,396 | 831–860 | 126–136 |
| sonic-canada | 563–792 | 2,790–2,931 | 320–358 | 1,717–1,752 | 1,432–1,494 | 534–558 | 86–87 |
| sonic-citm_catalog | 641–652 | 1,921–1,941 | 298–303 | 2,508–2,535 | 1,895–1,919 | 364–369 | 54–55 |
| sonic-twitter | 994–1,022 | 3,345–3,426 | 436–450 | 5,172–5,245 | 3,160–3,246 | 620–652 | 99–107 |
| cpp-twitter | 1,226–1,256 | 2,865–2,946 | 534–546 | 6,405–6,434 | 3,344–3,374 | 834–848 | 126–132 |
| owned/original | 3,159–3,318 | — | 989–996 | 2,345–2,578 | 1,402–1,485 | 1,434–1,577 | 473–504 |
| owned/compact | 3,009–3,046 | — | 883–905 | 1,795–1,797 | 1,369–1,376 | 1,312–1,329 | 419–422 |
| owned/shuffled | 2,035–2,041 | — | 683–698 | 1,462–1,486 | 1,089–1,091 | 1,031–1,058 | 344–348 |
| owned/escaped | 2,202–2,219 | — | 808–810 | 1,772–1,785 | 1,281–1,284 | 1,315–1,326 | 335–336 |
| owned/extended | 2,401–2,415 | — | 893–906 | 1,988–1,991 | 1,337–1,345 | 1,178–1,188 | 401–405 |
| borrowed/original | 3,848–3,860 | — | 1,432–1,446 | 5,274–5,295 | 2,455–2,457 | 2,078–2,088 | — |
| borrowed/compact | 3,403–3,540 | — | 1,234–1,319 | 3,762–3,896 | 2,333–2,463 | 1,750–1,770 | — |
| borrowed/shuffled | 2,155–2,178 | — | 1,046–1,055 | 4,092–4,144 | 2,013–2,025 | 1,720–1,750 | — |
| borrowed/escaped | 2,300–2,384 | — | 980–981 | 3,420–3,501 | 1,799–1,841 | 1,675–1,687 | — |
| borrowed/extended | 2,701–2,723 | — | 1,200–1,202 | 3,133–3,146 | 1,864–1,920 | 1,463–1,467 | — |

After [building the peer drivers](PEERS.md#reproduce), reproduce both
runs with the following commands.

```sh
python3 bench/peers.py --cpu 8 --max-busy 16 --busy-timeout 1800 --cycles 1 --ms 30 --seed 42 --out build/arrays-peers-42.json
python3 bench/peers.py --cpu 8 --max-busy 16 --busy-timeout 1800 --cycles 1 --ms 30 --seed 8259 --reverse --out build/arrays-peers-8259.json
python3 bench/report.py --throughput build/arrays-peers-42.json build/arrays-peers-8259.json
```

To audit the published samples or compare the two Rason representations
with serde_json, run

```sh
python3 bench/report.py --throughput bench/results/arrays-peers-42.json bench/results/arrays-peers-8259.json
python3 bench/report.py --group dom bench/results/arrays-peers-42.json bench/results/arrays-peers-8259.json
python3 bench/report.py --group dom --engine document bench/results/arrays-peers-42.json bench/results/arrays-peers-8259.json
```
