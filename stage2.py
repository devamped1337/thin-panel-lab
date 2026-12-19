"""Windows x64 AVX2/FMA kernels for four FP64 panel widths."""
import json
import sys
from pathlib import Path
from native8 import emit

ROWS = {4: 12, 12: 4, 16: 3, 32: 3}


def terms(n, w, rows, panel, count):
    vectors = min(w, 16) // 4
    for t in range(count):
        if vectors <= 3:
            # Hold all B vectors and reuse each broadcast across the tile.
            for v in range(vectors):
                emit(f"vmovupd ymm{12+v}, [r11 + {8*(t*w+panel+4*v)}]")
            for r in range(rows):
                emit(f"vbroadcastsd ymm15, [rcx + {8*(n*r+t)}]")
                for v in range(vectors):
                    emit(f"vfmadd231pd ymm{r*vectors+v}, ymm{12+v}, ymm15")
        else:
            # Four B vectors cannot coexist with 12 sums and one broadcast.
            # Keep three A broadcasts live and stream one B vector at a time.
            for r in range(rows):
                emit(f"vbroadcastsd ymm{12+r}, [rcx + {8*(n*r+t)}]")
            for v in range(vectors):
                emit(f"vmovupd ymm15, [r11 + {8*(t*w+panel+4*v)}]")
                for r in range(rows):
                    emit(f"vfmadd231pd ymm{r*vectors+v}, ymm15, ymm{12+r}")


def group(n, w, rows, blocks, label):
    if not blocks:
        return
    vectors = min(w, 16) // 4
    assert 1 <= rows <= ROWS[w] and rows*vectors <= 12
    emit(f"lea r9, [rcx + {blocks*rows*n*8}]")
    print(f".p2align 5\n{label}_rows:")
    for panel in range(0, w, 16):
        if panel:
            emit(f"sub rcx, {8*(n-n%4)}")
        for reg in range(vectors*rows):
            emit(f"vxorpd ymm{reg}, ymm{reg}, ymm{reg}")
        emit("mov r11, rdx")
        print(f".p2align 5\n{label}_terms{panel}:")
        terms(n, w, rows, panel, 4)
        emit("add rcx, 32")
        emit(f"add r11, {32*w}")
        emit("cmp r11, r10")
        emit(f"jb {label}_terms{panel}")
        terms(n, w, rows, panel, n%4)
        for r in range(rows):
            for v in range(vectors):
                emit(f"vmovupd [r8 + {8*(r*w+panel+4*v)}], ymm{r*vectors+v}")
    emit(f"add rcx, {((rows-1)*n+n%4)*8}")
    emit(f"add r8, {8*w*rows}")
    emit("cmp rcx, r9")
    emit(f"jb {label}_rows")


def kernel(n, w):
    if not 12 <= n <= 8192:
        raise ValueError("Expected a dimension from 12 to 8192")
    rows = ROWS[w]
    blocks, tail = divmod(n, rows)
    tails = [tail] if tail else []
    if 0 < 2*tail < rows:
        blocks -= 1
        tails = [(rows+tail+1)//2, (rows+tail)//2]
    assert blocks*rows + sum(tails) == n
    name = f"stage2_{w}_{n}"
    print(f".p2align 6\n.globl {name}\n.seh_proc {name}\n{name}:")
    emit("sub rsp, 168")
    emit(".seh_stackalloc 168")
    for reg in range(6, 16):
        off = 16*(reg-6)
        emit(f"vmovaps [rsp + {off}], xmm{reg}")
        emit(f".seh_savexmm xmm{reg}, {off}")
    emit(".seh_endprologue")
    emit(f"lea r10, [rdx + {8*w*(n-n%4)}]")
    group(n, w, rows, blocks, ".L"+name+"_main")
    for i, rem in enumerate(tails):
        group(n, w, rem, 1, f".L{name}_tail{i}")
    for reg in range(6, 16):
        emit(f"vmovaps xmm{reg}, [rsp + {16*(reg-6)}]")
    emit("vzeroupper")
    emit("add rsp, 168")
    emit("ret")
    print(".seh_endproc")
    print(f'.section .drectve,"yn"\n.ascii " /EXPORT:{name}"\n.text')


if __name__ == "__main__":
    print(".intel_syntax noprefix\n.text")
    sizes = ([int(x) for x in sys.argv[1:]] if len(sys.argv)>1 else
             json.loads(Path(__file__).with_name("stage1-grid.json").read_text())["sizes"])
    for size in sorted(set(sizes)):
        for width in ROWS:
            kernel(size, width)
