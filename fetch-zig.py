"""Local Windows x64 toolchain subset used to assemble the native kernels."""
from pathlib import Path
from hashlib import sha256
from urllib.request import urlopen
from zipfile import ZipFile
from io import BytesIO
import json

ROOT = Path(__file__).resolve().parent / "blas-deps" / "zig14"
WHEEL = "ziglang-0.14.1-py3-none-win_amd64.whl"
SHA = "e4f7e089a44d5ce34181853a90cdb8456e63c6640f5d44b844a117055326c375"


def main():
    with urlopen("https://pypi.org/pypi/ziglang/0.14.1/json", timeout=40) as f:
        item = next(i for i in json.load(f)["urls"] if i["filename"] == WHEEL)
    if item["yanked"] or not item["url"].startswith("https://files.pythonhosted.org/"):
        raise ValueError("Withdrawn wheel or unexpected source")
    with urlopen(item["url"], timeout=120) as f:
        data = f.read()
    if sha256(data).hexdigest() != SHA:
        raise ValueError("Toolchain wheel digest mismatch")
    with ZipFile(BytesIO(data)) as z:
        for member in z.namelist():
            if member not in ("ziglang/zig.exe", "ziglang/LICENSE", "ziglang/lib/std/std.zig") and not member.startswith("ziglang/lib/include/"):
                continue
            if member.endswith("/"):
                continue
            target = ROOT / member.removeprefix("ziglang/")
            if not target.resolve().is_relative_to(ROOT.resolve()):
                raise ValueError("Invalid member")
            target.parent.mkdir(exist_ok=True, parents=True)
            payload = z.read(member)
            if target.exists():
                if target.read_bytes() != payload:
                    raise ValueError("Local file differs " + target.name)
            else:
                with target.open("xb") as out:
                    out.write(payload)
    print("Verified Zig 0.14.1 for local assembly")


if __name__ == "__main__":
    main()
