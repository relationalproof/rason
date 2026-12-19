"""Fetch only pinned JSON fixtures. Cache verified bytes in the ignored build directory."""

import hashlib
from urllib.request import urlopen

from run import ROOT

REV = "25783549e0da9d2a0e63ea8dc8d872b86a546726"
EXAMPLES = f"https://raw.githubusercontent.com/simdjson/simdjson/{REV}/jsonexamples"
SOURCES = {
    "github": (f"https://api.github.com/repos/simdjson/simdjson/git/trees/{REV}?recursive=1",
               "dfdadfad3ddc25ca66d23e2e9f5aaee3dcd27468e3dd2883ac3965fda8515437"),
    "twitter": (f"{EXAMPLES}/twitter.json",
                "30721e496a8d73cfc50658923c34eb2c0fbe15ee6835005e43ee624d8dedf200"),
    "citm_catalog": (f"{EXAMPLES}/citm_catalog.json",
                     "a73e7a883f6ea8de113dff59702975e60119b4b58d451d518a929f31c92e2059"),
}


def documents():
    cache = ROOT / "build/documents"
    cache.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in SOURCES.items():
        path = cache / f"{name}.json"
        if path.exists():
            data = path.read_bytes()
        else:
            with urlopen(url, timeout=30) as response:
                data = response.read(2_000_000)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"fixture mismatch for {name} from {url}")
        if not path.exists():
            path.write_bytes(data)
        yield name, data
