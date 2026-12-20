"""Extract two pinned OpenBLAS DLLs from verified PyPI wheels. No installation."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent / "blas-deps"
BUILDS = [
    (
        "scipy-openblas32/0.3.34.481.6",
        "scipy_openblas32-0.3.34.481.6-py3-none-win_amd64.whl",
        "cac5235c66b11772d973d341da347acb87495bd6de35caa042c512f61772ac47",
        "scipy_openblas32/lib/scipy_openblas.dll",
        "eda834fef27c8bf45f616d7a00738db2e750c12421d15ab8a7b6fe250ab86892",
    ),
    (
        "numpy/2.2.6",
        "numpy-2.2.6-cp312-cp312-win_amd64.whl",
        "c1f9540be57940698ed329904db803cf7a402f3fc200bfe599334c9bd84a40b2",
        "numpy.libs/libscipy_openblas64_-13e2df515630b4a41f92893938845698.dll",
        "6547e9fb966e9773caee2755e91a8bf4d6f3a2f0eebf9646b0158f8675ea4ab5",
    ),
]


def verify(data, expected):
    if sha256(data).hexdigest() != expected:
        raise ValueError("SHA-256 mismatch")


def fetch(package, filename, wheel_hash, member, dll_hash):
    dest = ROOT / Path(member).name
    if dest.exists():
        verify(dest.read_bytes(), dll_hash)
        print("Verified", dest.name)
        return
    with urlopen(f"https://pypi.org/pypi/{package}/json", timeout=45) as response:
        meta = json.load(response)
    item = next(x for x in meta["urls"] if x["filename"] == filename)
    url = item["url"]
    if not url.startswith("https://files.pythonhosted.org/") or item["yanked"]:
        raise ValueError("Unexpected source or withdrawn wheel")
    with urlopen(url, timeout=90) as response:
        wheel = response.read()
    verify(wheel, wheel_hash)
    with ZipFile(BytesIO(wheel)) as archive:
        dll = archive.read(member)
    verify(dll, dll_hash)
    with dest.open("xb") as out:
        out.write(dll)
    print("Extracted", dest.name)


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    for build in BUILDS:
        fetch(*build)
