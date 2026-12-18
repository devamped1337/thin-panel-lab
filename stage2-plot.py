"""Render every fixed-input JIT dimension score with a common y scale."""
import csv
from math import ceil, floor
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parent
with (root / "stage2-scores.csv").open(newline="") as f:
    data = [(int(r["w"]), int(r["n"]), 100*(float(r["ratio"])-1))
            for r in csv.DictReader(f) if r["rotate"] == "false" and r["baseline"] == "jit"]
assert len(data) == 800
low = min(-10, 10*floor((min(v for _, _, v in data)-1)/10))
high = max(10, 10*ceil((max(v for _, _, v in data)+1)/10))
lines = ['<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="736" viewBox="0 0 1120 736">',
         '<title>FP64 speed change by matrix size and panel width against Intel oneMKL JIT</title>',
         '<rect width="1120" height="736" fill="#fcfcfa"/>',
         '<g font-family="Arial, sans-serif" fill="#152c40">']
add = lines.append


def label(x, y, s, size=15, anchor="start", weight=400):
    add(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}">{s}</text>')


def line(x1, y1, x2, y2, color="#dce3e5", width=1):
    add(f'<path d="M{x1} {y1}L{x2} {y2}" fill="none" stroke="{color}" stroke-width="{width}"/>')


label(32, 40, "Speed change against Intel oneMKL JIT", 28, weight=700)
label(32, 69, "Each dot combines aligned and offset runs for one matrix size. Above zero favors the new kernel.", 17)
for i, w in enumerate((4, 12, 16, 32)):
    left, top = 76 + 547*(i%2), 137 + 294*(i//2)
    points = [(n, v) for wid, n, v in data if wid == w]
    def x(n):
        return round(left+456*n/1600, 1)
    def y(v):
        return round(top+210*(high-v)/(high-low), 1)
    label(left, top-20, f"{w} columns", 21, weight=700)
    mid = median(v for _, v in points)
    label(left+456, top-20, f"Median {mid:+.2f}%", 17, "end", 700)
    for n in range(0, 1601, 400):
        line(x(n), top, x(n), top+210)
        label(x(n), top+232, str(n), 14, "middle")
    for v in range(low, high+1, 10):
        line(left, y(v), left+456, y(v), "#486071" if not v else "#dce3e5", 1.6 if not v else 1)
        label(left-9, y(v)+5, f"{v}%", 14, "end")
    for n, v in points:
        color = "#00776f" if v>0 else "#bf4e1e" if v<0 else "#566570"
        add(f'<circle cx="{x(n)}" cy="{y(v)}" r="2.8" fill="{color}" opacity=".72"/>')
label(560, 704, "Matrix dimension n    /    Fixed inputs, one thread, Core i5-8350U", 16, "middle")
add("</g></svg>")
(root/"stage2-grid.svg").write_bytes(("\n".join(lines)+"\n").encode("utf-8"))
