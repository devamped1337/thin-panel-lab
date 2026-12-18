"""Independently reconstruct the archived scores and compare with the CSV."""
import csv
import json
import math
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent


def case(row):
    ratios = {"outer": [], "inner": [], "control": []}
    ticks = iter(row["ticks"])
    for order in row["order"]:
        labels = "ABBA" if order in (0, 2) else "BAAB"
        times = {"A": 0, "B": 0}
        for label in labels:
            times[label] += next(ticks)
        group = ("outer", "inner", "control", "control")[order]
        ratios[group].append(times["B"] / times["A"])
    assert next(ticks, None) is None
    assert [len(v) for v in ratios.values()] == [6, 6, 4]
    ratios["ratio"] = ratios["outer"] + ratios["inner"]
    return {k: median(v) for k, v in ratios.items()}


def main():
    grid = json.loads((ROOT / "stage1-grid.json").read_text())
    with (ROOT / "stage2-scores.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    lookup = {(int(r["w"]), int(r["n"]), r["rotate"] == "true"): r for r in rows}
    assert len(lookup) == len(rows) == 944
    values = 0
    for width in (4, 12, 16, 32):
        seen = {}
        for file in ROOT.glob(f"stage2-raw-{width}-*-*.json"):
            log = json.loads(file.read_text())
            for r in log["results"]:
                assert r["w"] == width and r["status"] in (0, 1)
                key = (width, r["n"], r["rotate"])
                phase = tuple(r["phase"])
                assert phase in ((0, 0, 0), (8, 24, 56))
                assert (key, phase) not in seen
                assert lookup[key]["baseline"] == ("jit" if r["status"] == 0 else "dgemm")
                values += r["count"] * width * r["n"]
                seen[key, phase] = case(r)
        assert len(seen) == 472
        for rotate in (False, True):
            scores = []
            for n in grid["rotating" if rotate else "sizes"]:
                key = (width, n, rotate)
                a = seen[key, (0, 0, 0)]
                b = seen[key, (8, 24, 56)]
                res = {k: math.sqrt(a[k]*b[k]) for k in a}
                res.update(aligned=a["ratio"], offset=b["ratio"])
                for k, val in res.items():
                    assert math.isclose(val, float(lookup[key][k]), rel_tol=1e-14), (key, k)
                if lookup[key]["baseline"] == "jit":
                    scores.append(res["ratio"])
            if scores:
                print(width, "rotating" if rotate else "fixed", sum(x>1 for x in scores),
                      "of", len(scores), "median", round(median(scores), 6))
    assert values == 37186816
    print("All 944 CSV rows agree with the raw blocks.")


if __name__ == "__main__":
    main()
