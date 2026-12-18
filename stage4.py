"""Local calibration, cached plan selection and generation for Windows x64."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from floatgen import CHOICES, WIDTHS, kernel
from float_score import fit, pick
import panelgen
import panel_score

ROOT = Path(__file__).resolve().parent
DEPS = ROOT / "blas-deps"
CACHE = DEPS / "stage4"
ZIG = DEPS / "zig14" / "zig.exe"
HOST = ["pwsh", "-NoProfile", "-File", str(ROOT / "stage4-host.ps1")]
GRID = json.loads((ROOT / "stage3-grid.json").read_text())
SOURCES = ("stage4.py", "floatgen.py", "float_score.py", "panelgen.py", "panel_score.py",
           "stage4-host.ps1", "Stage4.cs", "Stage1.cs", "stage1.py", "stage2.py",
           "native8.py", "stage3-grid.json")


def signature(cpu):
    key = hashlib.sha256(json.dumps(cpu, sort_keys=True).encode())
    for filename in SOURCES:
        key.update(filename.encode()+b"\0"+(ROOT / filename).read_text(encoding="utf-8").encode())
    return key.hexdigest()


def write(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, separators=(",", ":"), allow_nan=False)
        f.write("\n")


def generate(folder, mode, sizes, widths, profile=None):
    from contextlib import redirect_stdout
    if mode == "test":
        prior = json.loads((ROOT / "stage3-profile.json").read_text())
    if not ZIG.is_file():
        raise SystemExit("Run python fetch-zig.py first")
    folder.mkdir(parents=True, exist_ok=True)
    name = "panels.dll"
    with (folder / "panels.s").open("w", encoding="ascii", newline="\n") as f, redirect_stdout(f):
        print(".intel_syntax noprefix\n.text")
        for n in sorted(set(sizes)):
            for w in sorted(set(widths)):
                if mode == "train":
                    for i, choice in enumerate(CHOICES):
                        kernel(n, w, choice, f"train_{w}_{n}_{i}")
                else:
                    if mode == "test":
                        kernel(n, w, "direct", f"direct_{w}_{n}")
                        panelgen.kernel(n, w, panel_score.pick(prior, n, w), f"fp64_{w}_{n}")
                    for skew in (0, 1):
                        choice = pick(profile, n, w, skew)
                        if mode == "build" or choice != "direct":
                            kernel(n, w, choice, f"fp32_{w}_{n}_{skew}")
    env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(CACHE / "zig"), ZIG_LOCAL_CACHE_DIR=str(folder / "local"))
    subprocess.run([ZIG, "-cc1as", "-triple", "x86_64-pc-windows-msvc", "-filetype", "obj",
                    "-o", "panels.obj", "panels.s"], cwd=folder, env=env, check=True)
    subprocess.run([ZIG, "lld-link", "/dll", "/noentry", "/nodefaultlib", "/machine:x64",
                    "/out:"+name, "panels.obj"], cwd=folder, env=env, check=True)
    return folder / name


def measure(mode, cpu, profile=None):
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        folder = Path(tmp)
        kind = "test" if mode == "repeat" else mode
        dll = generate(folder, kind, GRID[kind], WIDTHS, profile)
        log = folder / "samples.json"
        subprocess.run(HOST + ["-Mode", mode, "-Dll", str(dll), "-Out", str(log)], check=True)
        data = json.loads(log.read_text())
        if data["cpu"] != cpu:
            raise ValueError("Processor or runtime changed")
        return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("tune", "build", "evaluate"))
    parser.add_argument("--sizes", type=int, nargs="+")
    parser.add_argument("--widths", type=int, choices=WIDTHS, nargs="+", default=list(WIDTHS))
    parser.add_argument("--out", type=Path, help="New directory for a build or evaluation")
    parser.add_argument("--refresh", action="store_true", help="Recalibrate even on a cache hit")
    a = parser.parse_args()
    if a.command == "build" and (not a.sizes or any(n<12 or n>8192 for n in a.sizes)):
        parser.error("build requires --sizes between 12 and 8192")
    if a.command != "build" and (a.sizes or a.widths != list(WIDTHS)):
        parser.error("Custom shapes apply only to build")
    if (a.command == "tune") == bool(a.out):
        parser.error("Use --out with build or evaluate only")
    if a.out and a.out.exists():
        parser.error("Choose a new output directory")
    cpu = json.loads(subprocess.check_output(HOST))
    key = signature(cpu)
    CACHE.mkdir(parents=True, exist_ok=True)
    dest = CACHE / key
    print(cpu["model"], key, flush=True)
    if a.refresh or not dest.exists():
        data = measure("train", cpu)
        profile = fit(data, GRID, key)
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            tmp = Path(tmp)
            fresh = tmp / "fresh"
            fresh.mkdir()
            write(fresh / "training.json", data)
            write(fresh / "profile.json", profile)
            if dest.exists():
                # Preserve the old calibration if the new one is requested.
                import uuid
                dest.rename(CACHE / (key+"-"+uuid.uuid4().hex))
            fresh.rename(dest)
        print("Calibration saved", dest)
    else:
        data = json.loads((dest / "training.json").read_text())
        profile = json.loads((dest / "profile.json").read_text())
        if data["cpu"] != cpu or profile != fit(data, GRID, key):
            raise ValueError("Cached profile mismatch. Use tune --refresh")
        print("Cache hit", dest)
    print(json.dumps(profile["choices"]), flush=True)
    if a.command == "tune":
        return
    if a.command == "build":
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            dll = generate(Path(tmp), "build", a.sizes, a.widths, profile)
            a.out.mkdir(parents=True)
            import shutil
            shutil.copyfile(dll, a.out / "panels.dll")
            write(a.out / "manifest.json", dict(cpu=cpu, key=key, plans=[
                [n,w,pick(profile,n,w,0),pick(profile,n,w,1)] for n in sorted(set(a.sizes)) for w in sorted(set(a.widths))]))
    else:
        from float_report import report
        a.out.mkdir(parents=True)
        write(a.out / "profile.json", profile)
        logs = {"train": data}
        for mode in ("train", "test", "repeat"):
            if mode != "train":
                logs[mode] = measure(mode, cpu, profile)
            log = logs[mode]
            for i in range(len(log["results"])//60):
                write(a.out / f"{mode}-{i+1}.json", dict(log, results=log["results"][60*i:60*i+60]))
        report(logs, profile, GRID, a.out)


if __name__ == "__main__":
    main()
