"""Reconstruct FP32 timing slots and select schedules from training only."""
from statistics import median
from floatgen import CHOICES, WIDTHS
from panel_score import BANDS, require


def decode(data, grid, mode):
    train, repeat = mode == "train", mode == "repeat"
    require(data["mode"] == mode and data["frequency"] > 0)
    if not train:
        lib = data["library"]
        require(lib["threads"] == 1 and lib["layer"] == "sequential" and lib["abi"] == "LP64")
    sizes = grid["train" if train else "test"][::(-1 if repeat else 1)]
    require(len(set(sizes)) == (18 if train else 24) and set(grid["train"]).isdisjoint(grid["test"]))
    require(len(data["results"]) == len(sizes)*10)
    out = {}
    methods, slots = (8,8) if train else (5,10)
    for ix, row in enumerate(data["results"]):
        i, r = divmod(ix, 10)
        j, t = divmod(r, 2)
        n, w, skew = sizes[(i*5)%len(sizes)], WIDTHS[(i+j)%5], (i+j+t+repeat)%2
        phases = [[28,32,52],[0,44,0]] if repeat else [[0,0,0],[4,12,28]]
        require(row["n"] == n and row["w"] == w and row["phase"] == phases[skew])
        require(row["seed"] == 910403+20000*w+n+3100000*repeat)
        require((row["status"] == -1 and not row["changed"]) if train else row["status"] in (0,1))
        errors = row["errors"]
        require(len(errors) == methods and all(0 <= x < 1e-5 for x in errors))
        require(len(set(errors))==1 if train else errors[0]==errors[1] and errors[4]==0)
        reps, order, ticks = row["reps"], row["order"], row["ticks"]
        require(1 <= reps <= 8192 and reps & (reps-1) == 0)
        require(sorted(order) == list(range(2*methods)) and len(ticks)==2*methods*slots and
                all(type(x) is int and x>0 for x in ticks))
        rounds = []
        for r, code in enumerate(order):
            elapsed = [0]*methods
            seq = [(code+i)%methods for i in range(methods)]
            if code >= methods:
                seq.reverse()
            if not train:
                seq += seq[::-1]
            for pos, m in enumerate(seq):
                elapsed[m] += ticks[r*slots+pos]
            rounds.append(elapsed)
        out[n,w,skew] = (row, rounds)
    return out


def pick(profile, n, w, skew):
    for i, (lo, hi) in enumerate(BANDS):
        if lo <= n < hi:
            return profile["choices"][str(w)][i][skew]
    return "direct"


def fit(data, grid, key):
    raw = decode(data, grid, "train")
    choices, details = {}, {}
    for w in WIDTHS:
        choices[str(w)], details[str(w)] = [], []
        for lo, hi in BANDS:
            sizes = [n for n in grid["train"] if lo <= n < hi]
            require(len(sizes)==6)
            pair, scores = [], []
            for skew in (0,1):
                best, top, record = "direct", 1, {}
                for m, name in enumerate(CHOICES[1:], 1):
                    values = [median(x[0]/x[m] for x in raw[n,w,skew][1]) for n in sizes]
                    value, wins = median(values), sum(x>1 for x in values)
                    record[name] = [value,wins]
                    if value >= 1.03 and wins >= 5 and value > top:
                        best, top = name, value
                pair.append(best)
                scores.append(record)
            choices[str(w)].append(pair)
            details[str(w)].append(scores)
    return dict(cpu=data["cpu"], key=key, choices=choices, training=details)
