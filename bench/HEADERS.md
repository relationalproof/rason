# Reusing the syntax around repeated keys

The [typed Git Tree workload](GITHUB.md#inputs-and-method) decodes 929
entries. In the original response a member often starts with a newline,
six spaces, a quoted key and a colon. The alpha decoder cached the key
name. It still scanned the indentation and checked the quotes and colon
separately for every occurrence.

The [direct decoder](../src/parser/direct.rt) now remembers the entire
byte range from the start of the whitespace through the colon, alongside
the borrowed name. It compares this range in one step. A hit skips exactly
those bytes. The parser still consumes whitespace after the colon and
checks the value.

**What if the keys move?** The decoder first tries the slot at the same
position. If the next byte is a quote and there are at least two more
bytes, it can use the low four bits of their XOR to look up one alternate
slot. Both paths require the same exact comparison. Two names such as
`item` and `item_id` suggest the same slot, but cannot substitute for one
another. On a miss the regular parser reads the key and colon. Escaped
keys are decoded normally and never populate a slot.

The eight slots are shared by nested objects. They hold references into
the current input and are discarded after each call. Relative to the alpha,
the cache holds eight extra slice references and a 16-byte hint table.
See [what the proofs and tests cover](../CONFORMANCE.md#proof-boundary).

## Method

The [runner](github.py) compares three Rason builds with typed serde_json
and Go. Each Rason build uses the same derives and unsigned decoder.

| Driver | Revision | Key handling |
|---|---|---|
| before | `v0.1.0-alpha.1` (`0f8854b`) | Unescaped name by position |
| control | `4a8208a` | Entire prefix by position |
| rason | `3abd629` | Entire prefix with alternate slot on a miss |

The latter two builds also try an immediate comma before scanning whitespace
after a value and change which functions are inlined. Comparing the final
build to the control isolates the change that introduced the hints, including
any compiler effects.

We used the [same host and toolchains](README.md#measured-environment)
as before. Each run pins every driver to logical CPU 8 and rotates the
order for 20 rounds, targeting 50 ms per sample. Other workloads were
active on the host. The two seeds change the shuffled order only.
The timer includes construction and disposal of a fresh result for each
parse. I/O, warmup, calibration and output checks are outside the timer.

## Reproduce

Follow the [build prerequisites](README.md#reproduce), then run from the
repository root with an unused sibling worktree name.
The runner includes the 42 additional corruption checks.

```sh
./test.sh
bench/build.sh
git worktree add --detach ../rason-baseline v0.1.0-alpha.1
(cd ../rason-baseline && ./build.sh build //bench:rason_bench)
cp ../rason-baseline/bazel-bin/bench/rason_bench build/gh-alpha
git -C ../rason-baseline switch --detach 4a8208a
(cd ../rason-baseline && ./build.sh build //bench:rason_bench)
cp ../rason-baseline/bazel-bin/bench/rason_bench build/gh-span
git worktree remove ../rason-baseline
for seed in 42 8259; do
    python3 bench/github.py --cpu 8 --rounds 20 --ms 50 --seed "$seed" \
        --before build/gh-alpha --control build/gh-span --out "build/hints-$seed.json"
done
```

Check the input hashes and sample arithmetic in the [first](results/hints-42.json)
and [second](results/hints-8259.json) runs. Use `build` in place of
`bench/results` for a fresh run.

```sh
python3 bench/report.py bench/results/hints-{42,8259}.json
python3 bench/report.py --reference control bench/results/hints-{42,8259}.json
python3 bench/report.py --reference before bench/results/hints-{42,8259}.json
```

## Results

The throughput columns show decimal input MB/s for seed 42. Each pair of
ratios compares Rason with the indicated reference in the two runs, seed 42
first. Go appears only in the owned group.

| Input | Rason | serde_json | Go | vs alpha | vs serde_json |
|---|---:|---:|---:|---:|---:|
| `owned/original` | 3,142.5 | 1,006.2 | 523.7 | 1.27× / 1.25× | 3.12× / 3.04× |
| `owned/compact` | 2,791.6 | 886.2 | 431.9 | 1.09× / 1.11× | 3.15× / 3.16× |
| `owned/shuffled` | 2,045.3 | 705.1 | 365.0 | 1.15× / 1.16× | 2.90× / 2.90× |
| `owned/escaped` | 2,123.6 | 811.8 | 341.7 | 1.04× / 1.04× | 2.62× / 2.59× |
| `owned/extended` | 2,324.9 | 907.1 | 412.6 | 1.10× / 1.10× | 2.56× / 2.56× |
| `borrowed/original` | 3,513.6 | 1,458.6 | – | 1.30× / 1.29× | 2.41× / 2.40× |
| `borrowed/compact` | 3,211.6 | 1,355.8 | – | 1.12× / 1.12× | 2.37× / 2.46× |
| `borrowed/shuffled` | 2,189.5 | 1,108.4 | – | 1.17× / 1.18× | 1.98× / 2.00× |
| `borrowed/escaped` | 2,241.9 | 1,036.1 | – | 1.03× / 1.04× | 2.16× / 2.17× |
| `borrowed/extended` | 2,303.7 | 1,258.3 | – | 1.01× / 1.00× | 1.83× / 1.82× |

For the original 278,910 bytes, seed 42 took about 89 µs per document
in owned Rason, 277 µs in owned serde_json and 533 µs in Go. Borrowing
took 79 µs in Rason and 191 µs in serde_json. Across both runs, owned
throughput increased 25–27% over the alpha and borrowed throughput
increased 29–30%. In a separate Linux perf spot check on the original
input, the share of user cycle samples in `long_space` fell from about
13% to 5–6%. This profile guided the change and is outside the timed runs.

Trying an alternate slot helped most on shuffled data. Throughput rose
18–21% relative to the position-only control. On the original input the
same comparison varied from 0.98× to 1.01×. With borrowed strings and
unknown nested fields the final build was within 2% of the alpha.

None of the 400 paired measurements reached 10× against the matching
typed serde_json decoder. The largest ratio of medians was 3.16× for
compact input with owned strings. The cache is specific to direct
object decoding. These figures do not measure writing or dynamic trees.
