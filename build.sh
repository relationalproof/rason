#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
toolchain=../../rattle/rattle
bazel=${BAZEL:-bazel}
if [[ -z ${BAZEL:-} && -x "$toolchain/build/bazel" ]]; then
    bazel="$toolchain/build/bazel"
fi
if [[ ! -x "$toolchain/build/rattle" ]]; then
    echo "Build $toolchain/build/rattle first. See $toolchain/README.md." >&2
    exit 1
fi
if (( $# == 0 )); then set -- build //:rason; fi
exec "$bazel" "$@"
