"""Exploratory second seed at 432, increasing the operand size to 4096 bits."""
from pathlib import Path
from runpy import run_path
import json
import platform
import sys

if __name__=="__main__":
    mod=run_path(str(Path(__file__).with_name("stage5-integers.py")))
    path=Path(sys.argv[1] if len(sys.argv)>1 else "stage5-extra-local.json")
    if path.exists():
        raise FileExistsError(path)
    r=mod["trial"]((6,6,6),4096,92750)
    print(r["n"],r["bits"],mod["summarize"](r))
    with path.open("x",encoding="utf-8") as f:
        json.dump(dict(python=platform.python_version(),unit="ns",slots=["prepare","apply","release"],
                       results=[r]),f,separators=(",",":"))
        f.write("\n")
