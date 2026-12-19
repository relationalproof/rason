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
operations including number recognition, unsigned integer values and SIMD
string scanning and UTF-8 validation. A separate structural model proves a
token-level round trip.
End-to-end parsing and writing are covered by tests.

## Benchmarks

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

The [six-library comparison](bench/UTF8.md#six-library-comparison) at
`93af316` covers Canada, CITM Catalog and Twitter from four upstream
benchmark suites, plus a typed Git Tree response with 929 entries.
The table shows the range of two run medians in input MB/s on one logical
CPU of a Ryzen AI MAX+ 395. The second run reversed the initial driver order.

| Input | Rason | Rason Document | serde_json | simdjson | sonic-rs | simd-json | Go |
|---|---:|---:|---:|---:|---:|---:|---:|
| Canada | 599–661 | 1,869–1,894 | 291–321 | 1,568–1,572 | 1,512–1,537 | 562–569 | 82–89 |
| CITM | 1,686–1,745 | 3,373–3,453 | 818–835 | 6,532–6,661 | 3,894–4,042 | 1,131–1,144 | 177–178 |
| Twitter | 1,233–1,246 | 2,735–2,764 | 550–555 | 6,560–6,620 | 3,422–3,435 | 854–863 | 135–137 |
| Git Tree, owned | 3,351–3,364 | — | 1,016–1,035 | 2,624–2,648 | 1,534–1,561 | 1,610–1,612 | 498–532 |
| Git Tree, borrowed | 3,779–3,786 | — | 1,399–1,432 | 5,255–5,290 | 2,331–2,347 | 2,079–2,091 | — |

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
