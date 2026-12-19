# Rason

A JSON library for [Rattle](https://github.com/anthropics/rattle) on x86-64 Linux.

Build the Rattle compiler from source at revision
`3237c1496bb7566637d2bacf51c67d8c984d4e56` using the
[bootstrap instructions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source).
The default checkout layout is `Projects/rattle` and `Projects/rationalproof/rason`.
For a different layout, adjust the relative path in MODULE.bazel and build.sh.
Use Bazelisk on PATH, set BAZEL, or put Bazel 9.3.1 alongside the compiler.

```sh
./build.sh
./build.sh test //:rason_test --test_output=errors
```

## Format a document

```sh
./build.sh build //cli:rason_cli
echo '{"b":true,"a":[1e400,null]}' | bazel-bin/cli/rason_cli --pretty
```

The CLI reads one document through EOF. It prints compact JSON by default
and adds a final newline in both modes. Exit codes are 0 for success, 1
for a rejected document and 2 for usage or I/O errors.

## Conformance tests

Run `./test.sh` with Python 3 and Git. The first run fetches
[JSONTestSuite](https://github.com/nst/JSONTestSuite/tree/1ef36fa01286573e846ac449e8683f8833c5b26a/test_parsing)
under the ignored build directory. The tests read only the pinned JSON
fixtures from Git. Rason accepts all 95 required positives and rejects
all 188 negatives. Of 35 implementation-defined cases, it accepts 10
extreme numbers and rejects 25 inputs outside its Unicode and depth limits
or with a leading BOM. Python checks both output formats independently,
keeping numbers as tokens. The tests also check stable compact re-encoding.
