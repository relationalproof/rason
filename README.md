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
string scanning. A separate structural model proves a token-level round trip.
End-to-end parsing and writing are covered by tests.

## Benchmarks

The [Git Tree benchmark](bench/HEADERS.md) decodes 929 entries into typed
records. Each implementation reads the same fields. The runner checks the
serialized results before timing. The table shows median input throughput
in decimal MB/s across 20 rounds with seed 42 on one logical CPU of a
Ryzen AI MAX+ 395.

| Input and string storage | Rason | serde_json | Go encoding/json |
|---|---:|---:|---:|
| Original, owned | 3,143 | 1,006 | 524 |
| Original, borrowed | 3,514 | 1,459 | — |
| Compact, owned | 2,792 | 886 | 432 |
| Shuffled keys, owned | 2,045 | 705 | 365 |

On the original response in this run, Rason reached 3.12× the throughput
of serde_json with owned strings and 2.41× with borrowing. Go was measured
only with owned strings. These results cover typed decoding on this machine.
See the [full document comparison](bench/DOCUMENTS.md) for dynamic trees and the
[parse and write benchmarks](bench/README.md) for the specialized inputs
that exceeded 10×, the raw samples and reproduction commands.
