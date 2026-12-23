# Rason

Rason is an experimental JSON parser and serializer written in
[Rattle](https://github.com/anthropics/rattle) for x86-64 Linux.
Decode straight into a struct, borrow strings from the input, or edit a
JSON tree while preserving number spellings such as `1e400` and `1.00`.

[Build](#build) · [Library guide](API.md) · [Conformance and proofs](CONFORMANCE.md) · [Benchmarks](#benchmarks)

## Decode and write a record

```rattle
use rason::direct::{Text, from_slice};

#[derive(Drop, rason::Decode, rason::Serialize)]
struct Event<T> {
    #[json_name("type")]
    kind: T,
    #[json_default(None)]
    size: Option<u64>,
}

fn main() {
    let event = from_slice::<Event<Text>>(br#"{"type":"push"}"#).unwrap();
    assert!(event.kind.as_str() == "push" && event.size.is_none());
    let json = rason::typed::to_string(&event).unwrap();
    assert!(json.as_str() == r#"{"size":null,"type":"push"}"#);
}
```

`Text` borrows the bytes of `"push"` directly. Escaped strings get their own
decoded storage. Use `Event<String>` when the result must outlive the input.
The decoder checks required fields, rejects duplicate known keys and validates
unknown values before skipping them. [The Git Tree example](bench/src/github.rt)
uses the same two derives for a nested API response.

| Task | Entry point | Result |
|---|---|---|
| Check one UTF-8 document | [`validate`](API.md#customize-field-handling) | No retained tree |
| Inspect a response | [`document::from_slice`](API.md#read-only-documents) | Indexed document in source order |
| Process array elements in order | [`direct::Input::array`](API.md#visit-an-array-without-a-temporary-vector) | Values appended to an application accumulator |
| Read a finite double | [`Number::as_f64` or `Document::as_f64`](API.md#finite-binary64-values) | `Option<f64>` |
| Modify arbitrary JSON | [`from_slice`](API.md#dynamic-values) | Owned `Value` with sorted object keys |
| Decode a known schema | [`direct::from_slice`](API.md#direct-typed-decoding) | Application types with owned or borrowed strings |
| Write JSON | [`to_writer`](API.md#functions) or [`typed::to_vec`](API.md#application-types) | UTF-8 output |

## Build

Use a common parent directory for both checkouts. If you already have a
bootstrapped Rattle checkout at the tested revision, reuse it.

```sh
git clone https://github.com/anthropics/rattle.git
git -C rattle checkout 3237c1496bb7566637d2bacf51c67d8c984d4e56
git clone https://github.com/relationalproof/rason.git relationalproof/rason
```

Follow the [Rattle bootstrap instructions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source)
to produce `rattle/rattle/build/rattle`. The first compiler build can take
several hours. Rason uses Bazel 9.3.1. Place it alongside the compiler,
set `BAZEL` to its executable path, or install Bazelisk as `bazel` on PATH.

```sh
cd relationalproof/rason
./build.sh build //:rason //cli:rason_cli
echo '{"b":true,"a":[1e400,null]}' | ./bazel-bin/cli/rason_cli --pretty
```

```json
{
  "a": [
    1e400,
    null
  ],
  "b": true
}
```

The CLI reads one document through EOF. It prints compact JSON by default
and adds a final newline in both modes. The optional `--document` flag
exercises the borrowed parser and converts its result to `Value` for writing.
It can be combined with `--pretty`. Use `--validate` alone to buffer and
check stdin without emitting a document. Exit codes are 0 for success, 1
for a rejected document and 2 for usage or I/O errors.

For a different checkout layout, adjust the relative paths in
[MODULE.bazel](MODULE.bazel) and [build.sh](build.sh).
See [the library guide](API.md#use-rason-from-bazel) to use Rason from another project.

## Conformance and proofs

Rason accepts one UTF-8 value with up to 127 nested containers. It rejects
trailing data, unpaired surrogate escapes and a leading byte order mark.
The [RFC 8259 profile](CONFORMANCE.md) documents these choices and the
duplicate-key policy for each representation.

```sh
./test.sh
```

The test script requires Git and Python 3.9+. It runs the native tests,
checks generated and corrupted documents and fetches a pinned copy of
[JSONTestSuite](https://github.com/nst/JSONTestSuite/tree/1ef36fa01286573e846ac449e8683f8833c5b26a/test_parsing).
Rason accepts all 95 required positives and rejects all 188 negatives.
Of the 35 implementation-defined cases, it accepts 10 and rejects 25.

The build checks [AnTT proofs](CONFORMANCE.md#proof-boundary) for selected
operations including number recognition, unsigned integer values,
`Number::as_f64`, direct rounding intervals, SIMD string scanning and UTF-8 validation. A separate structural model proves a
token-level round trip.
End-to-end parsing and writing are covered by tests.

## Benchmarks

### Direct polygon decoding

The [decimal scale benchmark](bench/SCALE.md) compares `892e651`
with `3b2aee7`. Direct used **42.6–43.9% fewer CPU cycles** on
generated positive decimals with 20 significant digits and random
point positions. With alternating signs, the reduction was 8.3–27.2%.
Canada showed no consistent throughput gain. When 19 digits preceded
the point and only one followed, sonic-rs used fewer cycles than Direct.

The [integer benchmark](bench/INTEGERS.md) compares Rason `d7a232c`
with `b4ab894`. On generated polygons whose integer magnitudes ranged
from `2^53 + 1` through `2^64 − 1`, Direct used **56–69% fewer CPU
cycles** to decode coordinates into a vector of doubles. Canada showed
no consistent improvement. These are hardware counts.

The [Canada throughput benchmark](bench/SUFFIXES.md) measured Rason
Direct at **2,243–2,563 MB/s** on two Canada files. For decoding
111,126 binary64 coordinates to a flat vector, this was **2.57–3.83×**
the throughput of serde_json and **1.29–1.47×** that of simdjson
On-Demand. Each file was measured twice with seven drivers in
rotating order on a shared Ryzen AI MAX+ 395.

#### Earlier throughput measurements

The [sign-order benchmarks](bench/COMPACT.md) measure Rason `b4162a2`
on a shared Ryzen AI MAX+ 395. The task is to decode a complete JSON
document with a known schema and collect 111,126 binary64 coordinates.
Rason Direct reached **2,237–2,533 MB/s** on two Canada files with the
same geometry and different decimal spellings.

| Driver | Rason Direct throughput relative to driver | Faster pairs |
|---|---:|---:|
| simdjson On-Demand | 1.26–1.42× | 55/56 |
| sonic-rs | 2.15–2.39× | 56/56 |
| simd-json | 2.20–2.51× | 56/56 |
| serde_json with `float_roundtrip` | 2.51–3.68× | 56/56 |
| Go `encoding/json` | 9.83–10.83× | 56/56 |

The ratios compare median throughputs within each file and run.
All seven drivers, including Rason Indexed, agreed on every output
byte on both files. No pair reached 10× against serde_json.

Compared with the [previous reader](bench/PROBE.md), the clearest
gains were on inputs with unpredictable signs. With randomly signed
integer parts and one to seven fractional digits, throughput rose
**24–35%**. The new reader won 110 of 112 pairs. For magnitudes below one with six fractional
digits, the shuffled signs case gained 39–42% over the previous reader. With the same magnitudes and alternating signs, the gain was
0–3%. Canada showed little consistent change between revisions for this task.

The [full document controls](bench/COMPACT.md#full-document-controls)
showed a 13–16% increase in indexing throughput on Canada. On heavy
mixed whitespace, indexing lost 6% and owned parsing lost 5%.

The earlier [short decimal](bench/SHORT.md) and [long decimal](bench/PROBE.md)
studies cover the SIMD reduction and the rounding interval for long
fractions. Their measurements apply to earlier revisions.

### Collecting floating-point coordinates through a DOM

The [Canada coordinate benchmark](bench/COORDINATES.md) builds a full DOM
and collects all 111,126 components into a vector of doubles. Rason ranked
third behind simdjson and sonic-rs in both runs on both files. All six
drivers matched the reference bit for bit. The table shows the range of
two run medians in input MB/s on a Ryzen AI MAX+ 395.

| Canada file | Rason Document + doubles | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|
| Serde | 954.7–967.9 | 286.0–292.8 | 1,483.9–1,533.8 | 1,226.3–1,247.2 | 525.1–531.4 | 79.2–80.5 |
| sonic-rs | 959.2–968.9 | 363.1–378.3 | 1,548.9–1,583.6 | 1,228.8–1,254.7 | 519.4–524.9 | 78.4–79.2 |

With conversion included, Rason reached **3.31–3.34×** the throughput of
serde_json on Serde Canada and **2.54–2.67×** on sonic-rs Canada.

### Building a document or decoding a Git Tree

The [numeric array benchmark](bench/ARRAYS.md) compares `bbd31e7` with
`0ba3788` on 35 inputs. Indexed parsing gained 11% on flat decimals
and 28–30% on single digits. Alternating numbers and nulls lost 2–4%.
The two Canada files ranged from a 6% loss to a 2% gain. Serde Twitter
lost 3–9%.

Across the seven shared documents, Rason's owned tree reached **1.76–2.31×**
and the read-only index reached **4.93–10.83×** the throughput of
serde_json. On Serde Canada the index reached 9.72× in the first run
and 10.83× in the second. The median across 20 pairs was 10.14×.
Across all seven documents, 13 of 140 pairs reached 10×.
Rason retains number spellings and defers conversion to doubles.
The two runs do not establish a consistent 10× speedup.

The [six-library comparison](bench/ARRAYS.md#six-library-comparison) at
`bbd31e7` covers Canada, CITM Catalog and Twitter from four upstream
benchmark suites, plus a typed Git Tree response with 929 entries.
The table shows the range of two run medians in input MB/s on one logical
CPU of a Ryzen AI MAX+ 395. The second run reversed the initial driver order.

| Input | Rason | Rason Document | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|
| Canada | 518–573 | 3,079–3,144 | 284–323 | 1,737–1,761 | 1,547–1,568 | 557–570 | 87–91 |
| CITM | 1,766–1,842 | 3,990–4,060 | 769–824 | 6,477–6,561 | 4,019–4,053 | 1,128–1,131 | 172–178 |
| Twitter | 1,226–1,273 | 2,925–2,979 | 537–551 | 6,462–6,531 | 3,357–3,396 | 831–860 | 126–136 |
| Git Tree, owned | 3,159–3,318 | — | 989–996 | 2,345–2,578 | 1,402–1,485 | 1,434–1,577 | 473–504 |
| Git Tree, borrowed | 3,848–3,860 | — | 1,432–1,446 | 5,274–5,295 | 2,455–2,457 | 2,078–2,088 | — |

The first three rows use the Serde corpus. Rason's first column and
simd-json build owned trees in those rows. Rason Document borrows
unescaped strings and retains number spellings. simdjson uses parser-owned
storage and converts coordinates to doubles. The Git Tree rows measure
decoding to structs, including all required fields.

The main simd-json timings include restoring mutable input. Canada uses
serde_json's `float_roundtrip` feature to match the reference coordinates.
The [correctness checks](bench/PEERS.md#correctness-checks) explain the
numeric and ownership differences. See the [benchmark guide](bench/README.md)
for writing, specialized arrays and earlier comparisons.

### Earlier parser experiments

The [number scanner benchmark](bench/NUMBERS.md) compares `836bf6b` with
`f31227d` on 34 inputs. Indexed parsing gained 49–53% on two Canada
files. The five CITM and Twitter files stayed within 3% of the previous
indexed throughput.

The [container benchmark](bench/STRUCTURE.md) compares `12174bd` with
`5bf631b` on 25 inputs. Indexed parsing gained 4–30% on seven shared
documents, including 30% on Serde CITM in both runs. Arrays of empty
containers lost 4–5% and deep nesting lost 6–7%.

The [combined string scan](bench/FUSED.md) at `ef9194c` reuses verified
ASCII prefixes. Compared with `a72252a`, indexed throughput reached
5.24–5.46× on 8 KiB strings with one multibyte character at the end and
1.06–1.09× with it at the start. Indexed parsing lost 7–8% on Serde CITM
and 2–3% on Serde Twitter. The report covers all 36 inputs and both APIs.

The earlier [UTF-8 benchmark](bench/UTF8.md) compares `93af316` with `a97ef73`
on 30 inputs. Indexed throughput rose 6–8% across three Twitter files
and reached 3.03–3.57× on arrays of long multilingual strings. Mixed
prose reached 2.04–2.06×. Pure ASCII strings of 4–8 KiB lost 13–17%
on the indexed path and 8–9% when building an owned tree.

The earlier [string scanner benchmark](bench/STRINGS.md) compares the ASCII
fast path against `42cc989` on 19 inputs. Indexed throughput improved
6–25% across the three Twitter files. Mixed prose lost about 5% on both
APIs. Indexed parsing of the Serde CITM file lost 3–6%.

The [number and whitespace benchmark](bench/SCANS.md) compares
two revisions on seven upstream documents and twelve synthetic inputs. It
separates indexed parsing from building an owned tree. Indexed Canada
improved 2.12–2.20×. None of the seven upstream inputs reached 10×.
Long decimal fractions and mixed padding exceeded 10× in stress tests.

## License

Rason is licensed under the [Apache License, Version 2.0](LICENSE).
