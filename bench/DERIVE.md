# Measuring generated Git Tree decoders

The [Git Tree driver](src/github.rt) went from 143 lines to 40. The
[derive macros](../src/parser/direct/record.rt) generate a match on
decoded field names, a slot per field and a check for missing fields.
The object loop handles delimiters, cached key comparisons and full
string decoding on a miss. An exploratory version that unrolled key
probes in declaration order slowed the driver down. We kept the shared
loop. The writer uses the same names and runs outside the timer.

## Isolating the changes

[The workload](GITHUB.md#inputs-and-method) covers all 929 entries and
both ownership modes. The [runner](github.py) interleaves these builds
with the same serde_json and Go drivers on [the same host](README.md#measured-environment).

| Driver | Revision | Schema | Direct u64 |
|---|---|---|---|
| before | `63abaa9` | Handwritten | Scan and parse |
| control | `72c92a2` | Generated | Scan and parse |
| rason | `dab1590` | Generated | One scan for valid integers |

The [unsigned scanner](../src/number.rt) computes the value while
recognizing its digits. Its [proof](../CONFORMANCE.md) covers successful
prefixes and their exact values. There are 829 sizes per response.

The runner checks complete decoded outputs, all 840 field orders with
and without size, boundary values and rejection cases before timing.
The historical drivers also serialize every timed fixture for comparison.
Each mode uses 20 rounds per seed with a 50 ms target per sample.
Rotating the order gives every driver the same number of appearances in
each position. Only the shuffled input varies with seed. Each sample
parses the same in-memory document repeatedly on logical CPU 8.

## Reproduce

Follow the [prerequisites](README.md#reproduce). Run from the repository
root with unused sibling worktree names. The original run used the
benchmark scripts at `87988e4`.

```sh
./test.sh
bench/build.sh
for rev in 63abaa9 72c92a2; do
    dir="../rason-$rev"
    git worktree add --detach "$dir" "$rev"
    (cd "$dir" && ./build.sh build //bench:rason_bench)
    cp "$dir/bazel-bin/bench/rason_bench" "build/gh-$rev"
    git worktree remove "$dir"
done
for seed in 42 8259; do
    python3 bench/github.py --cpu 8 --rounds 20 --ms 50 --seed "$seed" \
        --before build/gh-63abaa9 --control build/gh-72c92a2 \
        --out "build/derive-$seed.json"
done
```

Audit the [first](results/derive-42.json) and [second](results/derive-8259.json)
runs. Each file records the input and executable hashes, iteration counts
and raw times. The report reconstructs the inputs and checks the sample
arithmetic. Replace `bench/results` with `build` to check new runs.

```sh
python3 bench/report.py bench/results/derive-{42,8259}.json
python3 bench/report.py --engine control --reference before bench/results/derive-{42,8259}.json
python3 bench/report.py --reference control bench/results/derive-{42,8259}.json
python3 bench/report.py --reference before bench/results/derive-{42,8259}.json
```

## Results

The first three columns give median throughput in decimal MB/s for seed
42. Each pair of ratios shows seed 42 then seed 8259. The numerator is
the new Rason throughput in both comparisons.

| Input | Rason | serde_json | Go | vs serde_json | vs hand |
|---|---:|---:|---:|---:|---:|
| `owned/original` | 2,577.2 | 1,052.0 | 557.8 | 2.450× / 2.457× | 0.998× / 1.001× |
| `owned/compact` | 2,684.5 | 932.1 | 464.6 | 2.880× / 2.886× | 1.006× / 1.009× |
| `owned/shuffled` | 1,831.0 | 726.3 | 378.2 | 2.521× / 2.527× | 1.040× / 1.046× |
| `owned/escaped` | 2,132.4 | 842.4 | 362.8 | 2.531× / 2.544× | 1.001× / 1.009× |
| `owned/extended` | 2,226.6 | 922.8 | 430.6 | 2.413× / 2.400× | 1.058× / 1.058× |
| `borrowed/original` | 2,736.2 | 1,487.4 | – | 1.840× / 1.840× | 1.004× / 1.005× |
| `borrowed/compact` | 2,867.6 | 1,342.1 | – | 2.137× / 2.122× | 1.021× / 1.023× |
| `borrowed/shuffled` | 1,871.2 | 1,097.5 | – | 1.705× / 1.691× | 1.049× / 1.047× |
| `borrowed/escaped` | 2,034.9 | 929.7 | – | 2.189× / 2.091× | 0.999× / 1.005× |
| `borrowed/extended` | 2,111.6 | 1,213.8 | – | 1.740× / 1.721× | 0.991× / 0.969× |

On the original 278,910 bytes the generated control lost about 4–5%
against the handwritten decoder. Switching that control to the new
integer path gained about 5%, leaving the combined change within 0.6%
of handwritten throughput. In seed 42 the owned decoders took 108 µs
in Rason, 265 µs in serde_json and 500 µs in Go. The borrowing decoders
took 102 µs in Rason and 188 µs in serde_json.

Shuffled keys improved by 4–5% over the handwritten build in both modes.
Adding unknown fields improved owned throughput by about 6% but reduced
borrowed throughput by 1–3%. These are measurements of complete binaries.
Compiler inlining and code layout can also affect the differences.

Across ten cases and 40 paired rounds per case, zero pairs reached 10×
over typed serde_json. The highest ratio of medians was 2.89× for compact
JSON with owned strings. This benchmark measures decoding into structs.
It says nothing about the speed of generated serialization.
