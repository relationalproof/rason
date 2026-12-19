"""Check the pinned nst/JSONTestSuite data without executing its scripts."""

from collections import Counter
import io
import subprocess
import tarfile

from interop import ROOT, round_trip, run

REVISION = "1ef36fa01286573e846ac449e8683f8833c5b26a"
REPO = "https://github.com/nst/JSONTestSuite.git"
CACHE = ROOT / "build/JSONTestSuite"


def corpus():
    if not CACHE.exists():
        CACHE.parent.mkdir(exist_ok=True)
        subprocess.run(["git", "clone", "--sparse", "--filter=blob:none",
                        "--depth=1", REPO, CACHE], check=True)
        subprocess.run(["git", "-C", CACHE, "sparse-checkout", "set", "test_parsing"], check=True)
    git = ["git", "-C", CACHE]
    if subprocess.run(git + ["cat-file", "-e", REVISION], stderr=subprocess.DEVNULL).returncode:
        subprocess.run(git + ["fetch", "--depth=1", "origin", REVISION], check=True)
    data = subprocess.check_output(git + ["archive", REVISION, "test_parsing"])
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for item in archive:
            if item.isfile() and item.name.endswith(".json"):
                yield item.name.split("/")[-1], archive.extractfile(item).read()


def main():
    counts = Counter()
    for name, data in corpus():
        group = name[:2]
        # The i_ cases are policy checks. All ten numeric extremes are valid
        # tokens. The others violate our depth, UTF-8, surrogate or BOM policy.
        accepted = group == "y_" or name.startswith("i_number_")
        try:
            if accepted:
                round_trip(data)
            else:
                run(data, reject=True)
        except Exception as error:
            raise AssertionError(f"{name}: {error}") from error
        counts[group, accepted] += 1
    expected = {("y_", True): 95, ("n_", False): 188, ("i_", True): 10, ("i_", False): 25}
    if counts != expected:
        raise AssertionError(f"unexpected fixture counts {counts}")
    print(f"JSONTestSuite {REVISION}: 95 y_ accepted, 188 n_ rejected")
    print("Rason policy: 10 i_ accepted, 25 i_ rejected")


if __name__ == "__main__":
    main()
