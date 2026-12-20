# What Rason checks

[RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html) defines the JSON
grammar. Sections [9](https://www.rfc-editor.org/rfc/rfc8259.html#section-9)
and [10](https://www.rfc-editor.org/rfc/rfc8259.html#section-10) distinguish
parsing and generation. A parser can impose documented limits and accept
extensions. A generator must produce grammatical JSON. Rason targets a strict
input profile with the following choices.

| Area | Behavior |
|---|---|
| Document, §§2–3 | Exactly one value, including top-level scalars. Only space, tab, LF and CR count as whitespace. No comments, trailing commas or byte order mark. |
| Objects, §4 | Decode key escapes before comparison. Last value wins for duplicate names. Keys are sorted by the B-tree on output. No Unicode normalization. |
| Arrays, §5 | Preserve order and allow mixed types. The reader and writer allow up to 127 nested containers, including the root. |
| Numbers, §6 | Keep the entire validated token. Accept `-0`, `1E400` and large IDs. Reject leading zeros, missing fraction or exponent digits, NaN and infinities. Downstream floating-point consumers can still round or overflow. |
| Strings, §§7–8 | Require UTF-8 and Unicode scalar values. Combine paired surrogate escapes and reject unpaired ones. Escape quotes, backslashes and U+0000 through U+001F on output. |
| Output, §10 | Generate a UTF-8 document with no BOM or final newline in the library. The CLI adds LF. Compact formatting is deterministic but makes no canonicalization guarantee. |

[RFC 8259 §8.2](https://www.rfc-editor.org/rfc/rfc8259.html#section-8.2)
describes lone surrogate escapes that its grammar permits. Rason excludes
those from its string model. [Section 4](https://www.rfc-editor.org/rfc/rfc8259.html#section-4)
recommends unique names. When names repeat, round trips preserve the final
mapping and lose earlier values. Rason makes no claim of compliance with the
stricter [I-JSON profile](https://www.rfc-editor.org/rfc/rfc7493.html).

The [read-only document](src/parser/document.rt) follows the same input
profile. It retains every object member in source order. Lookup and
conversion to `Value` select the last occurrence of each decoded key.
[Derived decoders](API.md#derive-a-record-decoder-and-writer) reject
duplicate known keys and skip unknown fields after validating their
values. Custom `Fields` implementations choose their own duplicate policy.

## Proof boundary

A normal Bazel build checks the Rattle safety obligations. The following
functional contracts go further.

- [Number](src/number.rt) has a ghost invariant requiring acceptance by the
  [AnTT automaton](specs/Lib.antt). `Number::from_str` is total. A successful
  result stores the exact input and a rejected input fails the automaton.
  The [loop invariant](proofs/Invariants.antt) relates both the consumed prefix
  and the unread suffix to the full run. [Inductive lemmas](proofs/Lib.antt)
  establish how a new byte changes the run and that rejection is irreversible.
  [SIMD digit scans](proofs/Digits.antt) count consecutive ASCII digits
  and preserve the state of the automaton in the integer, fraction and
  exponent loops. The leading-zero state cannot take this shortcut.
  The integer reader proves that the consumed prefix reaches either
  the zero or nonzero integer state. The remaining bytes resume in
  that state. The scanner can return before a comma or closing bracket
  or brace after a complete integer or fraction. The enclosing parser
  checks whether that delimiter belongs there. The contracts establish
  acceptance of the returned prefix and full consumption of a valid
  standalone number. Tests also check the exact stopping offset when
  a valid prefix has a suffix.
  Every non-ASCII byte forces rejection. The [UTF-8 proof](proofs/Lib.antt)
  uses this to discharge the precondition of `from_utf8_unchecked` in the
  private `spelling` helper for an accepted numeric prefix. Untrusted strings
  retain their own UTF-8 checks.
- The total `Number::as_f64` and its shared helper in [number.rt](src/number.rt)
  return `Some(x)` exactly when Rattle core's `float_of binary64` on the
  spelling gives `x` and `x` is finite. Returning zero for all finite inputs
  fails the `number-finite-returns` obligation. The [typed tests](src/typed_tests.rt)
  check formatting and both readers with one bit pattern per finite exponent.
  These tests also cover overflow, negative zero and non-finite writes.
- The direct [fixed-point reader](src/number/fixed.rt) has a separate
  proof boundary. A successful prefix is nonempty, in bounds and accepted
  by the number automaton. Its [loop invariants](proofs/Invariants.antt)
  establish the exact unsigned coefficient and fractional digit count
  of the retained prefix.
  The [lookahead proof](proofs/Boundary.antt) identifies the first byte
  outside `'-'..='9'` across 32 lanes, or proves that none was found.
  A boundary within the first window caps the input to the extended
  reader. Its [prefix proof](proofs/Lib.antt) transfers validity from
  that slice to the original input. If no boundary is found, the reader
  checks the retained prefix and scans for the first non-digit.
  The [same proof](proofs/Boundary.antt) also checks that setting
  the ASCII case bit recognizes exactly the two exponent markers.
  The lookahead range includes punctuation.
  Only validated digits advance the coefficient. A successful tail
  reaching the boundary can return early because the caller has
  already excluded exponent markers there.
  The [SIMD proof](proofs/Tail.antt) checks each width `w` from 1 to 8
  against the actual validation and weight tables. Adding 80 modulo 256
  puts ASCII digits at the bottom of the signed byte range. The active
  lanes accept values up to −119 and the remaining lanes accept all
  bytes, with zero weight. Every valid prefix
  passes. A successful reduction consumes exactly `w` decimal digits,
  regardless of later bytes in the load. The scalar coefficient after
  these digits equals `v * 10^w + result` for any starting value `v`.
  The [three additions](bench/REDUCTION.md) used to sum the eight
  products are [proved equivalent](proofs/Tail.antt) to a left fold
  with unsigned 32-bit wrapping addition. This holds before checking
  the validation mask, even for lanes that overflow when added.
  The [first block](proofs/Eight.antt) specializes this reduction to
  width eight. With a full lookahead and one to three whole digits
  starting with a nonzero digit, the [compact reader](bench/PAIRED.md)
  handles up to 17 fractional places. The [range test](bench/RANGE.md)
  proves that subtracting the first eligible boundary with machine-word
  wraparound and comparing with 16 accepts exactly the original interval.
  It uses the caller's bound of four on the point offset, including the
  optional sign. The [composition proof](proofs/Tail.antt)
  joins a full group to a variable-width group and establishes
  the exact coefficient, fractional count and final state. The
  [combined check](bench/MASKS.md) ORs two masks before testing for
  errors. An induction over equal-length masks proves that a clear
  result implies both groups passed. For [one through nine places](bench/WIDTHS.md)
  the compact reader leaves one digit after zero to eight SIMD lanes.
  A short SIMD prefix is provably below `10^11`. At 17 places the
  reader leaves one digit after both groups and checks the prefix
  against `10^18` at runtime. In both cases the caller proves there
  is room to append a digit before the [scalar step](proofs/Lib.antt)
  validates that byte. The proof tracks the resulting coefficient, state
  and fractional count. In the general path, each SIMD
  accumulation needs eight readable bytes and a coefficient below
  `10^11`. Any remaining digits use the scalar loop.

  With a full lookahead and nonzero leading digit, the
  [integer reader](bench/INTGROUPS.md) can append two groups after
  the first three digits. If the lookahead ends exactly at the
  current cursor after those initial steps, the parser returns the
  integer immediately. The [integer proof](proofs/Tail.antt)
  checks that each successful reduction leaves the state at Integer,
  preserves a zero fractional count and appends the exact digits.
  A failed group leaves the cursor at its first byte. A coefficient
  below `10^3` stays below `10^11` after eight digits and below
  `10^19` after eight more. The [point transition](proofs/Lib.antt)
  connects the integer prefix to the fractional scan.
  For integer tokens, the accumulator checks multiplication and addition
  when a twentieth digit could overflow `u64`. Overflow defers to the
  general reader. Up to `2^53` inclusive, the integer conversion is exact.
  Above that threshold the [normalization proof](proofs/Fixed.antt)
  places the leading bit at position 63. The rounded significand is in
  `[2^52, 2^53]`, within half a step of the normalized integer and
  even on a tie. The upper bound allows a carry into the next binade.
  [Integer tests](bench/INTEGERS.md) compare both signs through the
  unsigned boundary, including 198 signed midpoint neighbors.

  The reader divides two exactly representable integers for one to
  eight fractional digits with a coefficient at most `2^53`. At nine
  places the [division path](bench/NINE.md) requires a coefficient
  strictly below `10^15`. Larger coefficients use reciprocals. The
  [arithmetic proofs](proofs/Fixed.antt) check the actual binary64
  encoding and rational value of each divisor and bound the coefficient
  limit by `2^53`. On this [division path](bench/DIVISION.md), the
  numerator converts exactly and the quotient equals a single binary64
  rounding of `coefficient / 10^places`. The arithmetic lemma also
  permits a zero numerator. The implementation handles zero before
  division and applies the sign separately.
  The reciprocal path checks all 20 reciprocal rows and the normalization
  shift. For a nonzero fractional scale, the exact
  scaled magnitude lies strictly between the high product word `h` and
  `h + 2`. When a nonzero coefficient needs at most four normalization
  shifts, the [extended reader](bench/WINDOWS.md) can include all
  discarded fractional digits in the open interval from `h` to `h + 18`.
  The proofs check the exact shift, the bound of 16 on the additional
  normalized coefficient, the upper product bound in natural numbers,
  and the absence of interior midpoints when the interval check
  succeeds. The reciprocal bounds also leave room to add half a
  spacing before inspecting the remainder.

  When the two-unit interval contains a midpoint, the
  [midpoint proof](proofs/Fixed.antt) identifies it as `h + 1`.
  The [exact comparison](bench/MIDPOINTS.md) uses the normalized
  coefficient and a checked power of ten. Its contract establishes
  which adjacent significand to choose on either side of the midpoint
  and even parity at equality. The wider interval can still require
  comparing both retained endpoints. If their rounded results differ,
  the full converter restarts at the original cursor with `number_at`
  and `finite`.
  On the 32-byte lookahead path the reader budgets 20 bytes for
  the point and 19 coefficient digits. A sign and a leading zero
  before a point each add one byte. A 20-digit integer can still
  take the integer path. The [scale tests](bench/SCALE.md) exercise
  both signs around the boundary.

  With [19 digits before the point](bench/WHOLE.md), the reader
  validates three leading digits and two eight-digit groups, then
  requires a nonempty fraction. The [group proofs](proofs/Eight.antt)
  and [grammar proofs](proofs/Lib.antt) connect these digits to the
  integer coefficient and the transition into the fraction state.
  In this range binary64 spacing is 128 to 2048. Every midpoint
  is a multiple of 64. Only a whole part divisible by 64 requires
  checking the validated fraction for a nonzero digit. The
  [representative proofs](proofs/Fixed.antt) show that for every
  multiple of 64, the integer sent to the rounding helper is below
  it exactly when the whole part is below it, and equal exactly when
  the whole part equals it and the fraction contains only zeros.

  For longer fractions, the reader reuses the verified
  [SIMD digit scanner](proofs/Digits.antt). A [proof by induction](proofs/FractionRun.antt)
  covers all complete windows. The [scalar loop proof](proofs/Lib.antt)
  extends the same invariant through the last partial window. Appending
  `k` digits to a retained coefficient `a` yields a coefficient
  in `[a × 10^k, (a + 1) × 10^k)`, increases the fractional scale by
  `k` places and leaves the number automaton in its fraction state.
  The suffix ends at the slice boundary or a non-digit. The reader
  defers exponents. For extended decimals with a point inside the
  retained prefix, the integer reader can consume up to two complete
  eight-digit groups. The [group proofs](proofs/Eight.antt) preserve
  the coefficient and integer grammar state at each stopping point.
  The final bit assembly, rounding of the endpoints, sign application,
  path selection and cursor update are tested. The optimized reader
  has no end-to-end equivalence proof against `float_of`. [Bitwise checks](bench/check_floats.py)
  cover 351,150 signed fixed-point inputs and 24,564 signed values at
  and around binary64 ties, with expected bits computed using integers.
  The stress run adds 1.5 million signed decimals near midpoints and
  checks both readers and the timing reference against the integer oracle
  on all 1,081,344 components in the two precision sweeps and 589,824
  components in the [sign-order sweeps](bench/COMPACT.md). It also checks
  240 signed neighbors of exact midpoints at 2048 fractional places,
  including subnormal inputs. With `--peers --stress`, all seven
  drivers are checked against integer rounding on 201,224 components
  in the [long fraction sweeps](bench/SUFFIXES.md) and 147,456 in the
  [integer sweeps](bench/INTEGERS.md). A further 196,608 components
  cover [integer and decimal ordering](bench/MASKS.md) with the same
  seven drivers. All seven also check 172,032 components in the
  [trailing-zero controls](bench/WIDTHS.md) with identical decoded
  outputs across permutations. Another 606,208 signed decimal
  components cover 19 and 20 digits in the two scale sweeps.
  The [midpoint controls](bench/MIDPOINTS.md#controls) add 20,480
  components per seed checked against the integer oracle. All five
  documents per seed have the same decoded bits.
  With 19 whole digits, both readers check 1,170 signed midpoint
  neighbors and 47,616 signed remainders with three fractional
  suffixes. Another 1,848 signed decimals straddle the upper
  normalization boundaries for retained coefficients. The stress run
  checks 177,060 more components with all-zero, early and late
  nonzero fractions.
  The two Rason paths also check
  393,216 fractional components around the exact integer limit. The
  [native tests](src/typed_tests.rt) mix positive and negative zeros
  across both SIMD boundaries and try every byte before a negative
  number after a comma.
- The [indexed](src/parser/document.rt) and [direct](src/parser/direct.rt)
  readers share the total `number_at` helper in [number.rt](src/number.rt).
  On success, the returned cursor is strictly greater than the
  starting offset and within the input. The borrowed token is the exact
  intervening byte sequence and satisfies the number automaton. Only
  array elements can extend a run across commas. The loop that joins
  tokens, its handoff to the container grammar and the resulting node
  offsets are covered by tests.
- The direct `u64` scanner in [number.rt](src/number.rt) is total. On success
  it consumes a nonempty in-bounds prefix accepted by the number automaton
  and returns its exact decimal value. The loop invariant tracks both
  automaton state and accumulated value. Delimiter handling, rejection of
  non-integer spellings and completeness of the conversion are tested.
- [String helpers](src/strings.rt) share an [escape table](specs/Strings.antt).
  Contracts cover the required escape set, decoding short escapes, the inverse
  for emitted short codes, and the code point and bounds of a surrogate pair.
- [String scanning](proofs/StringScan.antt) proves that the 32-byte SIMD
  mask computes the shared escape predicate lane by lane. `string_stop`
  returns the first flagged index or none. The signed comparison in
  `ascii_count` also stops at any byte above 127. The `ascii_prefix` loop
  proves it returns an exact, in-bounds prefix containing only unescaped
  ASCII, discharging the UTF-8 conversion precondition.
  Tests substitute all 256 byte values at each lane of a second block.
- The [UTF-8 reader](src/utf8.rt) has a total `run` function. Given an
  in-bounds prefix of plain ASCII (possibly empty), it returns the
  [first offset](proofs/StringRun.antt) of a quote, backslash or control
  byte, or the input length. It returns the exact bytes up to that offset
  as a string if they satisfy the standard library's `IsUtf8` predicate.
  It reports invalid UTF-8 at the same offset on failure.
- The [SIMD masks](proofs/Utf8Masks.antt) check 32 bytes at a time against
  the [byte rules](specs/Utf8.antt). An [induction](proofs/Utf8Steps.antt)
  tracks pending continuations across blocks. The [loop invariant](proofs/Invariants.antt)
  applies to every possible ending at or after the cursor. The
  [prefix proof](proofs/Utf8.antt) establishes that the consumed bytes
  form complete UTF-8 without JSON delimiters or control bytes. It also
  justifies reusing a verified ASCII prefix and joining the resulting
  prefix to a suffix checked by the standard library.
- [Native tests](src/utf8/tests.rt) compare 201 prefixes, 16,384 byte
  substitutions and 32,768 lead and second-byte pairs to a scalar
  delimiter scan and the standard UTF-8 validator. Another 384 cases
  place malformed bytes before and after delimiters. The CLI checks
  288 valid and 768 invalid documents across all 32 alignments, 144
  documents with escapes at character boundaries or inside scalars,
  and 448 documents mixing ASCII and multibyte runs in keys and values.
- [Whitespace recognition](src/parser.rt) is total and checks exactly four
  byte values. The SIMD mask uses the same predicate at every lane and
  returns the first non-whitespace index or none. The [indentation
  proof](proofs/Whitespace.antt) also covers a narrower 32-byte check.
  When it finds a non-space byte at offset `i`, the first `i` bytes
  are all spaces. The parser takes this shortcut only if the next byte
  is above 32. Otherwise it runs the full whitespace scan. A separate
  64-byte comparison covers long padding. Tests substitute all 256
  byte values in each lane of the indentation probe and in a second
  block of mixed whitespace.
- The [direct typed parser](src/parser/direct.rt) caches up to eight member
  prefixes per document by field position. A prefix spans the whitespace
  before a key, the quoted unescaped key, optional whitespace and the colon.
  [Byte equality](proofs/Lib.antt) and the `header_end` contract establish
  that a hit advances exactly the cached length, stays within bounds and
  matches the entire byte sequence. A miss on a compact key may consult
  a second slot via a two-byte hint. Both slots use the same full check.
  Cache population, hint collisions, the association with the decoded name
  and fallback on a miss are covered by tests. The parser still
  checks whitespace after the colon and decodes every value on every hit.
- The [array visitor](src/parser/direct.rt) and `Vec<T>` decoder use the
  same loop. Each child receives a fresh completion flag. The parser
  requires it before advancing to the next element. The separator check
  also serves indexed containers and syntax validation. [Tests](src/direct_tests.rt)
  cover nested visitors, skipped values, missing delimiters, ignored
  conversion failures and the depth boundary. The callback protocol
  has no separate functional proof.
- [Direct byte decoding](src/parser/byte_array.rt) has a total SIMD kernel.
  [Its proof](proofs/ByteArray.antt) covers each lane of any successful
  block, including wrapping subtraction. Output lane `i` is below 10,
  input byte `2*i` is 48 plus that value, and byte `2*i+1` is 44.
  This implication covers successful blocks. Fallback and the enclosing
  array grammar have differential tests.
- [The structural model](specs/Structure.antt) defines a serializer and
  a right-to-left stack parser over JSON tokens. [Structural induction](proofs/RoundTrip.antt)
  proves `parse (serialize t) ≡ Some t` for every finite model tree.
  It covers grouping, delimiters, payloads and order, including ordered
  field lists. Strings are already decoded and numbers are token payloads.
  The model has no depth limit or duplicate-key elimination.

These statements are relative to the written AnTT definitions. Matching
those definitions to the RFC is a review task. Connecting the model to the
Rattle UTF-8 lexer, recursive parser, B-tree and writer remains open. Runtime
round trips, typed conversions and parser completeness rely on tests. The
[Rattle trust model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md)
also applies, including resource limits.

## Reproduce the checks

Run `./test.sh` from this repository.

1. [Native Rattle tests](src/tests.rt) exercise construction, reading, writing,
   duplicates, error paths, short writes and both sides of the depth limit.
   They check long whitespace runs, byte literals 0 through 999 and every
   byte substitution at a digit and comma in a second SIMD block.
   Another 8,192 substitutions check the exact prefix length after
   zero, a nonzero integer, a fraction or an exponent. Each of 256
   bytes precedes a run of 1, 15, 16, 17, 31, 32, 33 or 64 digits.
   [Document tests](src/document_tests.rt) cover preorder offsets, duplicate
   keys, empty siblings, escapes, bounds and nesting. Mixed arrays check
   exact number spellings and subtree ends after a numeric run. Both the indexed
   reader and validator check the depth limit with alternating arrays
   and objects.
   [Typed tests](src/typed_tests.rt) cover a custom record and schema errors.
   [Direct decoding](src/direct_tests.rt) checks field order, repeated keys,
   escape handling, key prefixes, missing values, overflow and depth limits.
   [Record derives](src/record_tests.rt) cover nested generic structs,
   escaped aliases, defaults, duplicate detection and serialization.
   Bazel runs the tests and builds the library and CLI with proofs enabled.
2. [Generated cases](tests/properties.py) compare 1,260 distinct number strings
   to an independent regular expression. Another 616 documents check number
   boundaries at EOF and inside arrays through 4,096 digits. Four layouts
   of a nested tree and 784 truncations or delimiter mutations check
   container transitions against Python. Another 233 valid and 1,473
   malformed inputs cover numeric array transitions and commas in root
   or object context. Other cases exercise ASCII
   controls, UTF-8 boundaries, 500 seeded documents and 500 NUL insertions.
3. [Corpus checks](tests/corpus.py) use the pinned
   [JSONTestSuite](https://github.com/nst/JSONTestSuite/tree/1ef36fa01286573e846ac449e8683f8833c5b26a/test_parsing).
   All 95 `y_` cases must parse and all 188 `n_` cases must fail. The 35 `i_`
   cases test local policy separately. Crashes, timeouts and I/O errors cannot
   count as syntax rejections.
4. For round-trip cases, [the test driver](tests/interop.py) decodes
   the input and both writer formats with Python. It compares trees
   while retaining numeric spelling, rejects duplicate output keys and checks
   that reparsing either output gives identical compact bytes. Every compact
   invocation also runs the document parser and materializes its tree. Exit
   status, output bytes and error text must match the owned path, including
   syntax error offsets for rejected inputs. The same invocation also
   checks that `--validate` matches the status and diagnostic exactly and
   emits no bytes. This exercises the same discard logic as `Input::skip` on
   all generated and corpus cases.

For a differential check against an older CLI, run
`python3 tests/compare_containers.py --before /path/to/rason_cli` after
`./test.sh`. The [comparison](tests/compare_containers.py) covers the four
layouts and their mutations, plus gaps before and after tokens near SIMD
boundaries. It compares exit status, output bytes and diagnostics for
each of the three parser modes.

The separate [Git Tree benchmark](bench/github.py) checks all 720 orders
of six entry fields and all 120 orders without the optional size against
the same expected output in Rason, Rust and Go. It also compares 246
unsigned values at binary and decimal boundaries and 4,096 deterministic
random values using exact decimal comparisons. A repeated header spans 42
bytes with mixed whitespace. The test replaces each byte of its second
occurrence with NUL in turn and requires Rason and Rust to reject all 42
mutations in both ownership modes.

To iterate on contracts, run `./build.sh run //:rason.dev`. Use `./test.sh`
for a verdict and executable checks. As a negative control, temporarily
adding `Dot` to `accepts` in the scanner causes the build to reject the
`number-accepts` return obligation before tests run. Adding an extra
one to the unsigned accumulator also fails the `loop-i-preserved` goal.
Checking only the length of a cached prefix fails the byte equality
obligation in `header_end`.
