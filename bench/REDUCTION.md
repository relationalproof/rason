# Summing eight decimal products

The [direct polygon reader](POLYGON.md#full-extraction) extracts a flat
vector of binary64 coordinates. On the two Canada files, changing one
SIMD reduction removed **1.78–1.85% of retired instructions** from the
complete direct read versus [the previous revision](WIDTHS.md).
All comparisons below include validation and check every output bit.

These are Linux user-space counters on a shared host. The elapsed-time
runs exceeded the 120-second retry limit with `--max-busy 16`. Keep
these results separate from the earlier MB/s measurements. A cycle
ratio on this workload cannot establish a general JSON parsing speedup.

## What changed

The [fixed-point reader](../src/number/fixed.rt) multiplies eight bytes
of decoded digits by position weights. Only the first one to eight
lanes contribute. The previous `reduce_sum` lowered to a tree followed
by a zeroing instruction and another packed addition of zero. In
`shift8`, the reader adds opposite halves and then opposite quarters.
Only the low two subtotals matter. Moving the second into the first
lane lets the compiler emit a shift, packed addition and scalar extract
at the end of the tree. Inspect the actual target with
`objdump -d --no-show-raw-insn build/shift8` after `vpmulld`.
Other compilers or CPUs can lower the same code differently.

The [AnTT proof](../proofs/Tail.antt) reduces both expressions to the
same sum modulo 2³² for **all eight-lane inputs**, including overflow.
This matters because multiplication and reduction can happen before
the validation mask is checked. The existing digit proof then uses
the same wrapping fold as before. Native tests put each of 32 bits in
each of eight positions and exercise all 256 subsets of lanes replaced
by the largest unsigned 32-bit value. The proof concerns arithmetic.
The generated instructions and timings remain empirical.

## Alternatives

All screens use six alternating pairs per seed against `finishrow`
(`a5bbb38`). The `retake` files instead compare that revision with
`biased` (`a9eae60`). The `previous` files compare the three finalists
with `biased`. Each run uses the same data and iteration count for both
executables. File prefixes in [results](results/) identify each trial.

* `capped` and `gated` tried consuming eight places before handling a
  possible ninth. On shuffled eight- and nine-place spellings, branch
  misses grew more than twentyfold. Cycles rose 16.7–29.1% across
  the four runs (ratios of per-driver medians).
* `tree8` finished in scalar registers. `fold8` swapped two SIMD lanes
  and `quad8` used four lanes. The last two produced identical binaries.
  Their measurements repeat the same implementation.
* `raw8` multiplied ASCII byte values directly and subtracted the
  weighted contribution of the zero characters after reduction.
  This required eight more constants and a wrapping subtraction.
* `shift8` kept three vector additions and made only the low lane
  observable. It retains the [uniform last digit](WIDTHS.md#what-changed-in-the-reader)
  for short decimals and uses the original validation and weights.

The tables below use the median of **within-pair** changes
(`new / old - 1`), pooling both seeds. Within a suite, take the median
of those fixture medians so each fixture has equal weight. Negative
values mean less work. The standard counter audit reports the ratio
of separate medians instead. Use `--by-order` for per-seed paired
cycles. The two identical binaries illustrate the noise in cycle
measurements even with an unchanged instruction count.

| Screen | Tails instructions | Tails cycles | Compact instructions | Compact cycles | Widths instructions | Widths cycles |
|---|---:|---:|---:|---:|---:|---:|
| capped | -0.20% | -0.22% | -0.48% | +0.14% | +0.00% | -0.10% |
| gated | +0.08% | +0.59% | -0.46% | +0.76% | +2.24% | +0.41% |
| tree8 | -0.98% | -1.71% | -1.50% | -2.42% | -0.96% | -1.95% |
| fold8 | -0.56% | -1.35% | -0.56% | -0.90% | -0.72% | -0.91% |
| quad8 | -0.56% | -1.44% | -0.56% | -0.08% | -0.72% | -1.21% |
| raw8 | -0.56% | -1.35% | -0.56% | -1.41% | -0.96% | -1.38% |
| shift8 | -1.12% | -1.40% | -1.12% | -2.94% | -1.44% | -2.51% |

## Longer comparisons

With 20 pairs per seed, `tree8` did best on the integer length sweep
(-2.34% cycles) and slightly better on changing widths (-2.25%).
We chose `shift8` for both Canada instruction counts and its broader
improvement on short decimal inputs. Its binary SHA-256 was
`455e43a3c653d8eca9978e3816ca51412f30c0bb31aa04db5fa99d6c34bf278c`,
including after adding the native tests.

The first measurements used seeds 42 and 8259. The confirmation
runs switched to 1337 and 65537 and four other logical CPUs. Canada
files stay fixed across seeds. Some suites reuse fixtures, so counts
should only be compared within rows. The last column counts fixtures
where the median cycle change was negative under **each** order.

| shift8 vs finishrow | Fixtures | Instructions | Cycles | Fewer cycles | Both orders |
|---|---:|---:|---:|---:|---:|
| Tails (repeat) | 25 | -1.12% | -1.80% | 25 | 23 |
| Compact (sweep) | 24 | -1.12% | -2.92% | 24 | 23 |
| Integer lengths (large) | 9 | -1.72% | -1.02% | 8 | 7 |
| Mixed widths (distribution) | 21 | -1.44% | -2.13% | 21 | 20 |
| Tails (confirm) | 25 | -1.12% | -1.90% | 25 | 25 |
| Mixed widths (confirmwidths) | 21 | -1.44% | -2.08% | 21 | 21 |

For selected inputs, each row pools 40 pairs with 20 in each order.
A win means fewer cycles in that individual pair.

| Run and input | Instructions | Cycles | Previous first | New first | Wins |
|---|---:|---:|---:|---:|---:|
| repeat serde-canada | -1.85% | -0.89% | -1.81% | -0.89% | 27 |
| confirm serde-canada | -1.85% | -3.22% | -3.64% | -2.29% | 34 |
| repeat sonic-canada | -1.78% | -3.08% | -2.73% | -3.48% | 31 |
| confirm sonic-canada | -1.78% | -2.69% | -2.17% | -3.33% | 31 |
| repeat fixed | -1.01% | -1.31% | -1.31% | -1.42% | 26 |
| confirm fixed | -1.01% | -0.85% | -0.25% | -1.96% | 27 |
| distribution shuffled 8/9 | -1.00% | -2.30% | -2.39% | -2.26% | 30 |
| confirmwidths shuffled 8/9 | -1.00% | -2.65% | -1.23% | -3.21% | 32 |

The 20-digit control cost 1.59% more cycles. In the shorter six-pair
blend screen the alternating and shuffled 18-digit controls cost
0.22% and 0.83% more. The previous short-decimal tradeoff persists.
The fixed control used 3.9% more instructions versus `biased` on both
seeds despite the improvement versus `finishrow`.

## Seven readers

All drivers extract the same coordinates. Each occupied every position
once per run, with 30 iterations per position. Each cell divides the
driver's median user cycles by Direct's median on the same input and
CPU. Direct is 1.00×. Values above one favor Direct. Each Canada
row shows CPU 12 / CPU 13. The last row
spans 21 generated width controls on each CPU.

| Input | Index | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| serde-canada | 2.48× / 2.57× | 3.22× / 3.28× | 2.05× / 2.09× | 2.17× / 2.19× | 2.16× / 2.22× | 12.54× / 12.92× |
| sonic-canada | 2.37× / 2.44× | 2.37× / 2.44× | 1.92× / 1.97× | 2.09× / 2.15× | 2.01× / 2.07× | 11.82× / 12.14× |
| Widths range | 2.23–3.19× | 2.14–3.42× | 1.88–2.73× | 1.79–4.31× | 1.64–2.54× | 9.18–12.96× |

Direct used the fewest median cycles in these runs. No file or width
control approached a 10× cycle ratio against serde_json. The separate
[negative zero probe](POLYGON.md#correctness) returned positive zero
for sonic-rs and negative zero for the other six drivers. The measured
inputs passed all seven bitwise checks.

## Reproduce

Use the [peer build prerequisites](PEERS.md#reproduce) and run these
Bash commands at the root of this checkout. The [corpus loader](common.py)
fetches pinned input files as needed. This machine ran Linux on a
shared Ryzen AI MAX+ 395. Builds used Rattle `3237c1496`, O3,
whole-program optimization and normal proof checking. Keep the harness
from this checkout when comparing older executables.

```bash
set -e
mkdir -p build
bench/build-peers.sh
./build.sh build //bench:rason_bench
./test.sh
python3 -m unittest discover -s bench
python3 bench/check_floats.py --stress --peers

save_reader() {
  git worktree add --detach "../reduce-$1" "$2"
  (cd "../reduce-$1" && ./build.sh build //bench:rason_bench)
  cp "../reduce-$1/bazel-bin/bench/rason_bench" "build/$1"
}

save_reader biased a9eae60
save_reader finishrow a5bbb38
save_reader capped b8b3262
save_reader gated b66cd37
save_reader tree8 7ec79c4
save_reader fold8 2486220
save_reader quad8 8687028
save_reader shift8 064e900
save_reader raw8 db109f3
cmp build/shift8 bazel-bin/bench/rason_bench
cmp build/fold8 build/quad8
```

The two comparisons above held for the original build. Code generation
can change with the compiler and target. Pick available logical CPUs.
The original runs used both seeds concurrently and overlapped suites.
The examples run sequentially.

### Counter runs

```bash
# File prefix, suite, baseline, candidate, pairs, iterations, first CPU, file suffix
compare_readers() {
  for seed in "${seeds[@]}"; do
    cpu=$7
    if [ "$seed" = "${seeds[1]}" ]; then cpu=$((cpu + 1)); fi
    python3 bench/counters.py "--$2" --before "build/$3" --candidate "build/$4" \
      --pairs "$5" --iterations "$6" --cpu "$cpu" --seed "$seed" >"build/$1-$8-$seed.csv"
  done
}
seeds=(42 8259)
compare_readers retake tails biased finishrow 6 60 6 tails
compare_readers retake compact biased finishrow 6 100 8 compact
for tag in capped gated tree8 fold8 quad8 shift8 raw8; do
  compare_readers "$tag" tails finishrow "$tag" 6 60 6 tails
  compare_readers "$tag" compact finishrow "$tag" 6 100 8 compact
  compare_readers "$tag" widths finishrow "$tag" 6 100 10 widths
done
for tag in tree8 fold8 shift8; do
  compare_readers "$tag" tails biased "$tag" 6 60 20 previous
  compare_readers "$tag" blends finishrow "$tag" 6 100 22 blends
  compare_readers "$tag" tails finishrow "$tag" 20 80 2 repeat
  compare_readers "$tag" compact finishrow "$tag" 20 100 4 sweep
  compare_readers "$tag" integers finishrow "$tag" 20 100 14 large
  compare_readers "$tag" widths finishrow "$tag" 20 100 16 distribution
done
seeds=(1337 65537)
compare_readers shift8 tails finishrow shift8 20 80 28 confirm
compare_readers shift8 widths finishrow shift8 20 100 30 confirmwidths
# Use the selected Rason executable for both Direct and Index.
cmp build/shift8 bazel-bin/bench/rason_bench
for seed in 42 8259; do
  cpu=12
  if [ "$seed" = 8259 ]; then cpu=13; fi
  python3 bench/counters.py --rotate --iterations 30 --cpu "$cpu" --seed "$seed" >"build/shift8-canada-$seed.csv"
  python3 bench/counters.py --rotate --widths --iterations 30 --cpu "$cpu" --seed "$seed" >"build/shift8-widthpeers-$seed.csv"
done
```

## Audit the saved results

The archive contains 90 CSV files with 40,494 observations.
These commands check fixture and output digests, driver order and
binary consistency within each CSV. They require the pinned inputs.
The last command shows the paired cycle changes by execution order.

```bash
set -e
for file in bench/results/{retake,capped,gated,tree8,fold8,quad8,shift8,raw8}-*.csv; do
  stem=${file%.csv}
  seed=${stem##*-}
  stem=${stem%-*}
  suite=${stem##*-}
  case "$suite" in
    previous) args=(--tails --pairs 6) ;;
    repeat|confirm) args=(--tails --pairs 20) ;;
    sweep) args=(--compact --pairs 20) ;;
    large) args=(--integers --pairs 20) ;;
    canada) args=(--rotate) ;;
    distribution|confirmwidths) args=(--widths --pairs 20) ;;
    widthpeers) args=(--widths --rotate) ;;
    *) args=("--$suite" --pairs 6) ;;
  esac
  python3 bench/counters.py "${args[@]}" --seed "$seed" --audit "$file"
done
python3 bench/counters.py --tails --pairs 20 --by-order --seed 42 \
  --audit bench/results/shift8-repeat-42.csv
```

The following example reproduces the fixture medians in the longer
comparisons table after the CSV audit. It pools individual pairs
across the two seeds and then gives each fixture equal weight.

```python
from collections import defaultdict
import csv
from pathlib import Path
from statistics import median

for suite in ("repeat", "sweep", "large", "distribution", "confirm", "confirmwidths"):
    groups = defaultdict(lambda: defaultdict(list))
    seeds = (1337, 65537) if suite.startswith("confirm") else (42, 8259)
    for seed in seeds:
        with Path(f"bench/results/shift8-{suite}-{seed}.csv").open() as f:
            rows = csv.DictReader(f)
            for first in rows:
                second = next(rows)
                assert (first["fixture"], first["pair"]) == (second["fixture"], second["pair"])
                pair = {row["driver"]: row for row in (first, second)}
                group = groups[first["fixture"]]
                for key in ("instructions_u", "cycles_u"):
                    delta = int(pair["rason"][key]) / int(pair["before"][key]) - 1
                    group[key].append(delta)
                    if key == "cycles_u":
                        group[first["driver"]].append(delta)
    assert all(len(g["before"]) == len(g["rason"]) == 20 for g in groups.values())
    instructions = [median(g["instructions_u"]) for g in groups.values()]
    cycles = [median(g["cycles_u"]) for g in groups.values()]
    both = sum(max(median(g["before"]), median(g["rason"])) < 0 for g in groups.values())
    print(suite, len(groups), f"{median(instructions):+.2%}", f"{median(cycles):+.2%}",
          sum(x < 0 for x in cycles), both)
```
