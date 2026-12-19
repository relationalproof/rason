# Full document parsing

The [owned parser](../src/parser.rt) builds a sorted object map, owns each
string and preserves the spelling of each number. Its SIMD scanner locates
the next quote, backslash or control byte in 32-byte blocks. It checks UTF-8
across each complete run, so a vector boundary can split a character.

The [document parser](../src/parser/document.rt) reads the entire document
into a preorder array. Container entries store the index after the last
descendant. This avoids per-container allocations. Most keys and strings
are input slices. Strings with escapes are decoded eagerly into a pool.
Numbers are validated, borrowed tokens. This representation needs a live
input and linear searches for object fields. It retains duplicate keys.

Both modes start from the same bytes, validate syntax and reject trailing
data. The benchmark checks the entire decoded output before timing. For
`Document` that check materializes an owned tree with `to_value()`.
The timed operation ends with destruction of the indexed tree and excludes
the conversion. Applications requiring an owned tree should use the
`Value` column. The Rust reference is `serde_json::from_slice::<Value>`
for both columns. These comparisons measure API choices and representations.
They do not isolate a programming language effect.

## Inputs

- [GitHub Git Trees API](https://api.github.com/repos/simdjson/simdjson/git/trees/25783549e0da9d2a0e63ea8dc8d872b86a546726?recursive=1)
  for the pinned simdjson revision. The downloader reproduces the original
  two-space format across HTTP clients.
- [Twitter](https://github.com/simdjson/simdjson/blob/25783549e0da9d2a0e63ea8dc8d872b86a546726/jsonexamples/twitter.json)
  and [CITM catalog](https://github.com/simdjson/simdjson/blob/25783549e0da9d2a0e63ea8dc8d872b86a546726/jsonexamples/citm_catalog.json)
  from the same revision. Only the Twitter case uses Go's `Decoder.UseNumber`
  with an EOF check. Default Go decoding lost precision on large IDs. All
  other Go cases use `json.Unmarshal` into `any`.
- Eight existing [tree fixtures](run.py), including the repository's Bazel
  lockfile. No fixed-size padding or specialized byte-array decoding.
- A controlled depth sweep with 1,500 chains per outer array. Each leaf
  contains one random digit. Each link is either a one-item array or a
  one-field object named `child`. The suffix in `object-32` counts links
  below the outer array. Increasing depth also increases document size.
  These synthetic inputs amplify the cost of creating and dropping many
  small containers. General API responses have different shapes.

The two seeds change generated content where randomized. The three pinned
downloads and the lockfile remain identical across both runs. [The driver](documents.py)
caches downloads under `build/documents` after SHA-256 checks. The first
run and audit on a fresh checkout require network access.

## Reproduction

Use the [benchmark toolchain and host setup](README.md#reproduce).
The Rattle code and drivers were measured at `5419434`. The optional
`before` driver was built from `19e6ef0`. The commands below assume the
standard checkout layout and a new sibling worktree for the older version.

```sh
./test.sh
bench/build.sh
git worktree add --detach ../rason-before 19e6ef0
(cd ../rason-before && ./build.sh build //bench:rason_bench)
cp ../rason-before/bazel-bin/bench/rason_bench build/before-dom
git worktree remove ../rason-before
for seed in 42 8259; do
    python3 bench/documents.py --cpu 8 --rounds 10 --ms 75 --seed "$seed" \
        --before build/before-dom --out "build/docs-$seed.json"
done
```

To measure only current implementations omit `--before` and the worktree
steps. The two archived reports include the earlier executable. Audit them
from the repository root with these commands.

```sh
python3 bench/report.py bench/results/docs-{42,8259}.json
python3 bench/report.py --engine document bench/results/docs-{42,8259}.json
python3 bench/report.py --reference before bench/results/docs-{42,8259}.json
```

Each of the five drivers runs first twice per ten-round run. The timer
targets 75 ms per sample on logical CPU 8. Each ratio divides the reference
median time per document by the corresponding Rason median. Round counts
use paired samples from both runs. All timings include input validation
and exclude subprocess startup, I/O, output comparison and warm-up.

## Measurements

Throughput is in decimal MB/s for seed 42. The ratio columns compare with
serde_json and show seed 42 followed by seed 8259. The last column counts
indexed results reaching 10×. Raw samples for [42](results/docs-42.json)
and [8259](results/docs-8259.json) include both the earlier and current
owned parsers.

| Input | Before | Value | Document | serde_json | Go | Value × | Document × | Document ≥10× |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `github` | 965.5 | 1,377.0 | 2,656.2 | 636.5 | 201.6 | 2.16 / 2.18 | 4.17 / 4.33 | 0/20 |
| `twitter` | 794.6 | 1,116.6 | 2,116.3 | 499.2 | 128.8 | 2.24 / 2.05 | 4.24 / 4.25 | 0/20 |
| `citm_catalog` | 1,088.4 | 1,266.2 | 1,901.5 | 873.5 | 185.9 | 1.45 / 1.42 | 2.18 / 2.17 | 0/20 |
| `small` | 354.8 | 373.5 | 673.0 | 282.0 | 46.5 | 1.32 / 1.34 | 2.39 / 2.43 | 0/20 |
| `records` | 360.0 | 389.0 | 820.3 | 191.1 | 52.2 | 2.04 / 2.02 | 4.29 / 4.31 | 0/20 |
| `numbers` | 456.7 | 446.9 | 509.9 | 503.0 | 87.0 | 0.89 / 0.88 | 1.01 / 1.02 | 0/20 |
| `text` | 1,573.2 | 3,975.7 | 5,212.0 | 2,005.9 | 661.8 | 1.98 / 2.06 | 2.60 / 2.37 | 0/20 |
| `escapes` | 867.2 | 1,099.2 | 1,049.6 | 851.1 | 267.8 | 1.29 / 1.24 | 1.23 / 1.29 | 0/20 |
| `nested` | 760.0 | 800.8 | 1,451.2 | 322.1 | 84.4 | 2.49 / 2.54 | 4.51 / 4.59 | 0/20 |
| `bazel-lock` | 1,262.7 | 2,783.3 | 4,305.6 | 1,061.7 | 310.2 | 2.62 / 2.32 | 4.06 / 3.62 | 0/20 |
| `digits` | 164.0 | 160.0 | 292.6 | 166.9 | 17.8 | 0.96 / 1.01 | 1.75 / 1.81 | 0/20 |
| `array-1` | 182.8 | 180.4 | 401.6 | 77.4 | 21.4 | 2.33 / 2.30 | 5.19 / 5.16 | 0/20 |
| `array-8` | 156.8 | 152.5 | 528.3 | 46.2 | 18.3 | 3.30 / 3.24 | 11.44 / 11.18 | 20/20 |
| `array-32` | 164.5 | 142.3 | 529.0 | 41.7 | 14.5 | 3.41 / 3.33 | 12.70 / 12.21 | 20/20 |
| `array-64` | 163.1 | 137.3 | 479.8 | 42.0 | 12.7 | 3.27 / 3.37 | 11.43 / 11.34 | 20/20 |
| `object-1` | 318.5 | 340.3 | 763.4 | 122.2 | 30.7 | 2.79 / 2.80 | 6.25 / 6.13 | 0/20 |
| `object-8` | 291.6 | 313.5 | 921.5 | 98.2 | 32.9 | 3.19 / 3.30 | 9.38 / 9.63 | 4/20 |
| `object-32` | 240.4 | 273.1 | 1,048.9 | 70.9 | 24.4 | 3.85 / 3.62 | 14.79 / 13.82 | 20/20 |
| `object-64` | 128.3 | 148.5 | 916.5 | 67.7 | 18.1 | 2.19 / 2.28 | 13.54 / 13.74 | 20/20 |

The indexed parser passed 10× in every paired round at array depths
8, 32 and 64 and object depths 32 and 64. All three downloaded documents
stayed under 5× by ratio of medians. The owned path improved on GitHub,
Twitter and long text. It lost 13–14% versus the earlier executable on
the depth-32 array input. Treat these numbers as measurements of the
specific revisions above. Code layout and run-to-run variability can
also affect the observed differences.

## Array allocation follow-up

A shorter repeat with the same two owned binaries did not reproduce the
depth-32 regression consistently. In an eight-round run with seed 8259 the
current parser reached 174 MB/s and the earlier version 169 MB/s.
The original measurements above are retained in full.

Two experimental growth policies were also tried on that run. Reserving one
element on each nonempty array reached 190 MB/s on the depth-32 case, but
reduced the ordinary nested fixture from 852 to 790 MB/s. Allocating an
exact singleton after reading the first element yielded 175 and 812 MB/s
respectively. Both alternatives reduced nested throughput in a separate
four-round run with seed 42 as well. Rason retains the standard vector
growth policy. These exploratory checks are separate from the archived
five-driver runs.
