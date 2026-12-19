# Inlining the whitespace scanner

We kept the existing implementation. Forcing the compiler to inline
`long_space` raised indexed throughput by **9–13%** on the two indented
Twitter files. It also cost **7–8%** on a compact array of single digits
in both runs. On tab-indented and mixed-indentation records, the first
run showed gains of 9–11% and the second showed losses of 23%.

The [object reader profile](COORDINATES.md#twitter-and-citm) attributed
14–21% of sampled cycles to `long_space` on the Serde Twitter and CITM
files. The experiment added one `#[inline(always)]` annotation to that
function in [parser.rt](../src/parser.rt). This affects every caller,
including array parsing and the owned tree. The digit input never needs
a long whitespace scan, so its slowdown points to effects on the compiled
code even where the extra instructions do not execute.

## Measurements

The [first](results/inline-42.json) and [reverse](results/inline-8259.json)
runs used the [container suite](STRUCTURE.md#container-shape-and-whitespace)
on logical CPU 8 of the [same host](README.md#measured-environment).
The baseline executable matches the [coordinate comparison](results/coordinates-42.json).
Both builds used Rattle `3237c1496`, normal proofs, O3 and whole-program
optimization. Each cell divides the baseline median time per document
by the experimental median. Values above one indicate higher throughput.
The two APIs and 25 inputs each had six alternating rounds per run,
targeting 20 ms per sample.

The [load guard](load_guard.py) retried 171 invocations in the first
run and 101 in the second. It required at most 16 active CPUs and at
least 75% child CPU share, with a retry timeout of 1,800 seconds.
Each run retained 600 samples. The shared host still introduced
substantial variation. For example, on sonic-rs CITM the index improved
8–18% by the ratio of medians, while the median of the 12 paired ratios
was only 1.03×. The owned tree lost 3–8% on that file.

| Input | Document 42 | Document 8259 | Value 42 | Value 8259 |
|---|---:|---:|---:|---:|
| serde-canada | 0.97× | 1.03× | 1.02× | 1.09× |
| serde-citm_catalog | 1.04× | 1.00× | 0.89× | 0.98× |
| serde-twitter | 1.13× | 1.09× | 1.04× | 0.98× |
| sonic-canada | 0.99× | 0.99× | 1.00× | 1.16× |
| sonic-citm_catalog | 1.18× | 1.08× | 0.92× | 0.97× |
| sonic-twitter | 0.99× | 1.02× | 1.07× | 1.11× |
| cpp-twitter | 1.12× | 1.13× | 1.00× | 0.99× |
| github | 1.03× | 1.01× | 1.00× | 1.17× |
| small | 1.05× | 1.01× | 0.99× | 0.94× |
| padded-16384 | 1.00× | 1.00× | 0.94× | 0.92× |
| records | 0.99× | 1.07× | 1.05× | 1.05× |
| numbers | 1.00× | 1.00× | 1.06× | 1.02× |
| text | 1.00× | 0.99× | 1.04× | 1.01× |
| escapes | 1.00× | 0.99× | 1.04× | 1.01× |
| nested | 1.05× | 1.05× | 0.95× | 1.00× |
| bazel-lock | 1.05× | 1.05× | 0.99× | 1.00× |
| digits | 0.92× | 0.93× | 0.94× | 0.99× |
| layout-compact | 1.00× | 1.03× | 0.95× | 0.99× |
| layout-spaces | 1.02× | 1.01× | 1.04× | 1.06× |
| layout-tabs | 1.09× | 0.77× | 1.00× | 1.03× |
| layout-mixed | 1.11× | 0.77× | 1.03× | 1.02× |
| flat-scalars | 0.94× | 1.03× | 1.00× | 0.98× |
| empty-containers | 1.01× | 1.00× | 1.06× | 0.96× |
| deep | 1.00× | 1.00× | 0.95× | 0.94× |
| mixed-padding | 1.01× | 1.01× | 1.02× | 1.03× |

## User-space counters

In a separate run on logical CPU 5, Linux `perf stat` counted the entire
process, including input, one warmup and 200 indexed parses. The digit
case executed 1.5% more instructions with almost the same branch count.
The annotated build executed 5.0% fewer instructions on Serde Twitter
and 7.0% fewer on Serde CITM. The counts alone do not explain the timing
differences.

| Input | Instructions before | After | Branches before | After |
|---|---:|---:|---:|---:|
| Serde Twitter | 858,112,932 | 814,794,611 | 175,117,179 | 163,477,267 |
| Serde CITM | 1,919,505,821 | 1,784,223,775 | 417,987,578 | 385,260,278 |
| Digits | 899,331,595 | 912,504,578 | 251,215,248 | 251,215,255 |

## Reproduce

Use the [usual build layout](../README.md#build). Start at the repository
root. The sibling worktree keeps the experimental annotation separate
from the baseline. The baseline and candidate use the same driver sources.
Choose a CPU available on your machine.

```sh
git worktree add --detach ../rason-inline 7c1a884
cd ../rason-inline
mkdir -p build
./build.sh build //bench:rason_bench
cp bazel-bin/bench/rason_bench build/before-inline
sed -i '/    fn long_space/i\    #[inline(always)]' src/parser.rt
./build.sh build //bench:rason_bench
python3 bench/scans.py --structure --before build/before-inline --cpu 8 --max-busy 16 --busy-timeout 1800 --cycles 3 --ms 20 --seed 42 --out build/inline-42.json
python3 bench/scans.py --structure --before build/before-inline --cpu 8 --max-busy 16 --busy-timeout 1800 --cycles 3 --ms 20 --seed 8259 --reverse --out build/inline-8259.json
python3 bench/report.py build/inline-42.json build/inline-8259.json
```

For the counters, continue in the experiment worktree.

```sh
PYTHONPATH=bench python3 - <<'PYTHON'
from pathlib import Path
from scans import structure_inputs
Path("build/digits.json").write_bytes(dict(structure_inputs(42))["digits"])
PYTHON
for input in build/common/serde-twitter.json build/common/serde-citm_catalog.json build/digits.json; do
  for driver in build/before-inline bazel-bin/bench/rason_bench; do
    perf stat -x, -e instructions:u,branches:u -- taskset -c 5 "$driver" document 200 < "$input" >/dev/null
  done
done
```

To audit the archived samples, run this command in the original checkout.

```sh
python3 bench/report.py bench/results/inline-42.json bench/results/inline-8259.json
```
