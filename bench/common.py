"""Pin upstream benchmark bytes. Repeated names need not denote the same JSON."""

import hashlib
import json
from urllib.request import urlopen

from run import ROOT

UPSTREAM = {
    "serde": "serde-rs/json-benchmark/17b13dd2d7a5e5fdd5594e847077932f955b5e2b/data",
    "sonic": "cloudwego/sonic-rs/c143c0e7138ae0fe1d4e1ecb928d0d42c108880d/benchmarks/benches/testdata",
    "cpp": "simdjson/simdjson-data/4197c425e857f0ec38e89822fdd0bd9ea21f4daf/jsonexamples",
}
# simd-json has the same three files as Serde. simdjson-data shares Canada
# and CITM with Serde but has different integer IDs in Twitter.
FILES = {
    "serde-canada": "f83b3b354030d5dd58740c68ac4fecef64cb730a0d12a90362a7f23077f50d78",
    "serde-citm_catalog": "a73e7a883f6ea8de113dff59702975e60119b4b58d451d518a929f31c92e2059",
    "serde-twitter": "a08b769f32b95f426cbc3abafcec65c1a19d3eb544d4ddf320eae142c99efc5d",
    "sonic-canada": "bd4f364718711da4bca3c40ee737ef7f0eef3d3f9303067269581be73d65546d",
    "sonic-citm_catalog": "831f4a8f271d6650d49b87c3af6b6adaaea122e563dd85fa03dc62b03c3ab7ef",
    "sonic-twitter": "584c28f40d3e00dd6aed43b80cec9f8df9e5c2c9967320f9c41c881fd02c4392",
    "cpp-twitter": "30721e496a8d73cfc50658923c34eb2c0fbe15ee6835005e43ee624d8dedf200",
}


def corpus():
    cache = ROOT / "build/common"
    cache.mkdir(parents=True, exist_ok=True)
    for label, digest in FILES.items():
        source, name = label.split("-", 1)
        url = f"https://raw.githubusercontent.com/{UPSTREAM[source]}/{name}.json"
        path = cache / (label + ".json")
        if path.exists():
            data = path.read_bytes()
        else:
            with urlopen(url, timeout=45) as response:
                data = response.read(3_000_000)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"fixture mismatch for {label} from {url}")
        if not path.exists():
            path.write_bytes(data)
        yield label, data


def coordinates(data):
    # Compare finite binary64 coordinates. Keep integers exact and tag
    # numbers to distinguish them from Python booleans.
    return json.loads(data, parse_float=lambda x: ("number", float(x)),
                      parse_int=lambda x: ("number", int(x)))
