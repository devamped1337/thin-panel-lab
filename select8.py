"""Select one plan per size solely from the four training seeds."""
from statistics import median
import json
import sys
from pathlib import Path

from generate8 import SIZES, PLANS, name

data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
methods = [name(p) for p in PLANS]
if data["methods"] != methods or data["unit"] != "ms per product":
    raise ValueError("Unexpected timing schema")
selection = {}
for n in SIZES:
    rows = [r for r in data["results"] if r["n"] == n]
    if sorted(r["seed"] for r in rows) != [1327, 1428, 1529, 1630]:
        raise ValueError("Invalid training coverage")
    scores = [[] for _ in methods]
    for r in rows:
        if len(r["ms"]) != len(methods):
            raise ValueError("Incomplete training results")
        values = []
        for xs in r["ms"]:
            if len(xs) != len(methods) or not all(0 < x < float("inf") for x in xs):
                raise ValueError("Invalid timing sample")
            values.append(median(xs))
        centre = median(values)
        for ss, v in zip(scores, values):
            ss.append(v / centre)
    winner = min(range(len(methods)), key=lambda i: median(scores[i]))
    selection[n] = methods[winner]
print(json.dumps(selection, indent=2))
