"""Offline replay with the standard library. No selector or benchmark imports."""
from collections import defaultdict
from itertools import permutations
import json
from math import log
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT / (name + ".json")).read_text())


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def shape(c):
    return c["n"], c["bits"]


def replay():
    pool = "D11 D14 D21 D24 G1 G4".split()
    train = read("stage13-train")["cases"]
    hold = read("stage13-hold")["cases"]
    table = defaultdict(list)
    for c in train:
        table[shape(c)].append(c["ns"])
    require(len(table) == 6 and all(len(v) == 2 for v in table.values()), "training")
    require(len(hold) == 14 and len(set(map(shape, hold))) == 7, "holdout")
    require(len(set(map(shape, hold)) - table.keys()) == 6, "overlap")
    require(len({c["seed"] for c in train + hold}) == 26, "seeds")
    for c in train + hold:
        require(set(c["ns"]) == set(pool + ["old","F1","F4"]), c["seed"])
        for row in c["ns"].values():
            require(len(row) == 5 and min(row) > 0, row)
    doc = (ROOT / "STAGE13.md").read_text(encoding="utf8")
    def columns(line):
        return [s.strip() for s in line.strip("|").split("|")]
    printed = [columns(s) for s in doc.splitlines() if s.startswith("| ") and s[2].isdigit()]
    require(len(printed) == 18, "report rows")
    setups = []
    for uses in (1,3):
        def cost(v):
            return sum(v) if uses == 3 else v[0] + v[1] + v[4]
        ranks, vs_f, vs_old = [], [], []
        for c, line in zip(hold, printed[4:]):
            n, b = shape(c)
            _, key = min((log(n/i)**2 + log(b/j)**2, (i,j)) for i,j in table)
            # With two later calls and uses in {1,3}, no extrapolation is needed.
            pick = min(pool, key=lambda m: sum(cost(r[m]) for r in table[key]))
            ns = c["ns"]
            t = {k: cost(v) for k,v in ns.items()}
            ranks.append(t[pick] / min(t[m] for m in pool))
            vs_f.append(min(t["F1"],t["F4"]) / t[pick])
            vs_old.append(t["old"] / t[pick])
            require(line[:3] == list(map(str,(n,b,c["seed"]))), line)
            j = uses // 2
            require((line[3+j],line[7+j]) == (pick,f"{vs_f[-1]:.2f}"), (line,pick,vs_f[-1]))
            require(line[5:7] == [f"{ns[m][0]/1e6:.2f}" for m in ("old","D14")], line)
            if uses == 1:
                setups.append(ns["old"][0] / ns["D14"][0])
        print("uses, best, wins vs FLINT / old, worst regret",uses,ranks.count(1),
              sum(x>1 for x in vs_f),sum(x>1 for x in vs_old),round(max(ranks),3))
    print("setup median, wins",round(median(setups),3),sum(x>1 for x in setups))
    wins = 0
    audit = []
    for c in read("stage13-audit"):
        for w in ("1","4"):
            f,d = [[r[m+w] for r in c["ns"]] for m in "FD"]
            ratios = [a/b for a,b in zip(f,d)]
            k = sum(v>1 for v in ratios)
            wins += k
            audit.append([str(c["n"]),f"{c['bits']:,}",w,f"{median(f)/1e6:.2f}",
                          f"{median(d)/1e6:.2f}",f"{median(ratios):.3f}×",f"{k}/4"])
    require(audit == printed[:4], audit)
    print("prepared wins",wins)
    live = [r["ns"] for r in read("stage13-live")]
    require(len(live) == 8, "live")
    print("live old/auto, F/auto and wins")
    for names in (["old"],["F1","F4"]):
        ratios = [min(r[k] for k in names)/r["auto"] for r in live]
        print(round(median(ratios),3), [int(v>1) for v in ratios])


def challenge():
    groups = defaultdict(list)
    seeds = set()
    for file in ("stage14-results","stage14-repeat"):
        for c in read(file)["cases"]:
            seeds.add(c["seed"])
            rounds = c["rounds"]
            orders = ["".join(k for k in row if len(k)==1) for row in rounds]
            require(all(set(column)==set("DFPG") for column in zip(*orders)), orders)
            require(sorted(pair for s in orders for pair in zip(s,s[1:])) ==
                    sorted(permutations("DFPG",2)), orders)
            groups[(*shape(c),c["kind"])].extend(rounds)
    require(len(seeds)==8 and len(groups)==4, "grid")
    print("n bits kind | ms D F P G | paired F P G Pmax over D (D wins)")
    for key, rows in groups.items():
        require(len(rows)==8, key)
        def stat(m):
            v = [r[m]/r["D"] for r in rows]
            return f"{median(v):.3f}({sum(x>1 for x in v)})"
        print(*key,*(f"{median(r[m] for r in rows)/1e6:.2f}" for m in "DFPG"),
              *(stat(m) for m in ("F","P","G","Pmax")))


if __name__ == "__main__":
    replay()
    challenge()
