#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
./build.sh test //:rason_test --test_output=errors
./build.sh build //:rason //cli:rason_cli
python3 tests/properties.py
python3 tests/corpus.py
