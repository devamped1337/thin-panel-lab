"""Fetch just the pinned sequential Windows AVX2 runtime for local tests."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent / "blas-deps" / "mkl"
WHEEL = "mkl-2026.3.0-py2.py3-none-win_amd64.whl"
SHA = "f8bc30732ace86d56da9665d8d6261f110242affb43eadf14d603f19089d28f3"
DLLS = {
    "libimalloc.dll": "41d8ff1080665d43cee3e45324f6260bf5974e1e5e156176bf3a61d66f874d12",
    "mkl_avx2.3.dll": "67cab4a9116a8d49e325e3c43366799f2eb7f728538d4567c966b4f70997e0ca",
    "mkl_core.3.dll": "a4b62a78efc4d0ae438b3cfbbc2e319804a915eed039a1aa423619db656a35e8",
    "mkl_rt.3.dll": "ff7cacadfa4bfe7720b97da6d9e1514ff8764e09715b7cb9d71a013ea7dfd38c",
    "mkl_sequential.3.dll": "efdb8987a11cb64c39e8cbd85a943ec3ab3a5e32cfb5a2f3529a7a134165f778"
}


def check(data, digest):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Unexpected DLL digest")


def extract(stream):
    stream.seek(0)
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024*1024), b""):
        h.update(block)
    if h.hexdigest() != SHA:
        raise ValueError("Wheel digest mismatch")
    with ZipFile(stream) as archive:
        for name, digest in DLLS.items():
            path = ROOT / name
            if path.exists():
                check(path.read_bytes(), digest)
                continue
            data = archive.read("mkl-2026.3.0.data/data/Library/bin/" + name)
            check(data, digest)
            with path.open("xb") as f:
                f.write(data)
            print("Verified and extracted", name)


def main():
    ROOT.mkdir(exist_ok=True, parents=True)
    missing = False
    for name, digest in DLLS.items():
        path = ROOT / name
        if path.exists():
            check(path.read_bytes(), digest)
        else:
            missing = True
    if not missing:
        print("Verified all five runtime files")
        return
    wheel = ROOT.parent / WHEEL
    if wheel.exists():
        with wheel.open("rb") as f:
            extract(f)
        return
    with urlopen("https://pypi.org/pypi/mkl/2026.3.0/json", timeout=40) as res:
        metadata = json.load(res)
    item = next(x for x in metadata["urls"] if x["filename"] == WHEEL)
    if item["yanked"] or not item["url"].startswith("https://files.pythonhosted.org/"):
        raise ValueError("Unexpected source or withdrawn wheel")
    with tempfile.TemporaryFile(dir=ROOT) as temp:
        with urlopen(item["url"], timeout=120) as res:
            shutil.copyfileobj(res, temp, 1024*1024)
        extract(temp)


if __name__ == "__main__":
    main()
