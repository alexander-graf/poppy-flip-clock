#!/usr/bin/env python3
"""Spielt tausende Szenen durch: Teile bleiben in ihren Grenzen, jede Szene endet."""
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from poppy import Radio  # noqa: E402

r, t, gesehen = Radio(zufall=random.Random(1)), 0.0, set()
for _ in range(5000):
    vorher, start = dict(r.teile), t
    r.szene(t)
    while r.takt(t):
        t += .05
        assert 510 <= r.teile["nadel"] <= 1065, r.teile
        assert all(0 <= r.teile[k] <= 1 for k in ("schieber", "band", "wecken", "schalter")), r.teile
        assert t - start < 15, "Szene endet nicht"
    assert r.teile != vorher
    gesehen |= {k for k in vorher if vorher[k] != r.teile[k]}
assert len(gesehen) == 5, gesehen
print("OK")
