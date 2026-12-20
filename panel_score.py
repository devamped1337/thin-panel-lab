"""Validate raw ticks, fit the training profile and score held-out panels."""
import math
from statistics import median
from itertools import permutations
from panelgen import CHOICES, WIDTHS

ORDERS = list(permutations(range(3)))
BANDS = [(64, 256), (256, 768), (768, 1536)]


def require(condition):
    if not condition:
        raise ValueError("Invalid calibration or evaluation data")


def pick(profile, n, w):
    for i, (low, high) in enumerate(BANDS):
        if low <= n < high:
            return profile["choices"][str(w)][i]
    return "fixed"


def decode(data, grid, mode):
    train = mode == "train"
    require(data["mode"] == mode and data["frequency"] > 0)
    if not train:
        lib = data["library"]
        require(lib["threads"] == 1 and lib["layer"] == "sequential" and lib["abi"] == "LP64")
    sizes = grid[mode]
    require(len(set(sizes)) == (18 if train else 24) and set(grid["train"]).isdisjoint(grid["test"]))
    require(len(data["results"]) == len(sizes)*10)
    out = {}
    for ix, row in enumerate(data["results"]):
        i, rem = divmod(ix, 10)
        j, t = divmod(rem, 2)
        n, w, skew = sizes[(i*5)%len(sizes)], WIDTHS[(i+j)%5], (i+j+t)%2
        require(row["n"] == n and row["w"] == w and row["seed"] == 703901+20000*w+n)
        require(row["phase"] == ([8,24,56] if skew else [0,0,0]))
        require((row["status"] == -1 and not row["changed"] and row["err"] == 0) if train else
                (row["status"] in (0,1) and 0 <= row["err"] < 1e-11))
        reps, order, ticks = row["reps"], row["order"], row["ticks"]
        require(1 <= reps <= 8192 and reps & (reps-1) == 0)
        require(sorted(order) == list(range(12)) and len(ticks) == 72 and
                all(type(x) is int and x > 0 for x in ticks))
        rounds = []
        for r, code in enumerate(order):
            elapsed = [0]*(6 if train else 3)
            for pos, tick in enumerate(ticks[r*6:r*6+6]):
                method = ((code+(pos if code<6 else 5-pos))%6 if train else
                          ORDERS[code%6][min(pos,5-pos)])
                elapsed[method] += tick
            rounds.append(elapsed)
        out[n,w,skew] = (row, rounds)
    return out


def fit(data, grid, key):
    raw = decode(data, grid, "train")
    choices, details = {}, {}
    for w in WIDTHS:
        choices[str(w)], details[str(w)] = [], []
        for lo, hi in BANDS:
            sizes = [n for n in grid["train"] if lo <= n < hi]
            require(len(sizes) == 6)
            best, top = "fixed", 1
            candidates = {}
            for index, name in enumerate(CHOICES[1:], 1):
                scores = []
                for n in sizes:
                    pair = [median(x[0]/x[index] for x in raw[n,w,p][1]) for p in (0,1)]
                    scores.append(math.sqrt(math.prod(pair)))
                value, wins = median(scores), sum(x>1 for x in scores)
                candidates[name] = [value, wins]
                if value >= 1.02 and wins >= 4 and value > top:
                    best, top = name, value
            choices[str(w)].append(best)
            details[str(w)].append(candidates)
    return dict(cpu=data["cpu"], key=key, choices=choices, training=details)


def stats(values):
    if not values:
        return None
    return dict(count=len(values), wins=sum(x>1 for x in values), ties=values.count(1),
                losses=sum(x<1 for x in values), median=median(values))


def scores(test, grid, profile):
    require(test["cpu"] == profile["cpu"])
    raw = decode(test, grid, "test")
    for w in WIDTHS:
        for n in grid["test"]:
            name = pick(profile, n, w)
            layouts = []
            for p in (0,1):
                row, times = raw[n,w,p]
                require(row["changed"] == (name != "fixed"))
                layouts.append([median(x[a]/x[b] for x in times) for a,b in [(0,1),(2,1),(2,0)]])
            tuned, jit, prior = [math.sqrt(a*b) for a,b in zip(*layouts)]
            eligible = all(raw[n,w,p][0]["status"] == 0 for p in (0,1))
            yield dict(w=w,n=n,choice=name,vsFixed=tuned if name!="fixed" else 1,
                       control=tuned if name=="fixed" else None,
                       vsJit=jit if eligible else None, fixedVsJit=prior if eligible else None,
                       aligned=layouts[0][0],offset=layouts[1][0])


def evaluate(test, grid, profile):
    rows = list(scores(test, grid, profile))
    def summarize(part):
        return dict(vsFixed=stats([r["vsFixed"] for r in part]),
                    changed=stats([r["vsFixed"] for r in part if r["choice"]!="fixed"]),
                    vsJit=stats([r["vsJit"] for r in part if r["vsJit"] is not None]),
                    fixedVsJit=stats([r["fixedVsJit"] for r in part if r["fixedVsJit"] is not None]),
                    controlGap=stats([max(r["control"],1/r["control"]) for r in part if r["control"]]))
    return {"all":summarize(rows), **{str(w):summarize([r for r in rows if r["w"]==w]) for w in WIDTHS}}
