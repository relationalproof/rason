"""Bitwise reference for the first GeoJSON polygon in the Canada fixtures."""

import hashlib
import json
import math
import struct

# Extra numbers outside the target, multiple rings, signed zero and the
# smallest subnormal. Report sign changes separately from the timed files.
PROBE = (b'{"num":76,"features":[{"geometry":{"coordinates":'
         b'[[[-0.0,0.1],[1e-10,5e-324]],[[1,2]]]}}]}')


def reference(data):
    root = json.loads(data, parse_int=float)
    rings = root["features"][0]["geometry"]["coordinates"]
    output = bytearray()
    for ring in rings:
        for point in ring:
            if not isinstance(point, list) or len(point) != 2:
                raise ValueError("expected a two-component position")
            for x in point:
                if type(x) is not float or not math.isfinite(x):
                    raise ValueError("expected a finite coordinate")
                output.extend(struct.pack("<d", x))
    if not output:
        raise ValueError("empty polygon")
    return bytes(output)


def metadata(output):
    return {"components": len(output) // 8, "binary64_sha256": hashlib.sha256(output).hexdigest()}


def probe(output):
    expected = reference(PROBE)
    if output == expected:
        return "preserved"
    if output == bytes(8) + expected[8:]:
        return "positive"
    raise ValueError("coordinate probe changed more than the zero sign")
