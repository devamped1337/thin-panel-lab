"""Generate a U4 DLL for any requested set of row counts from 6 to 8192."""
import json
import sys
from pathlib import Path
from native8 import emit


def terms(n, rows, count):
    for t in range(count):
        emit(f"vmovupd ymm12, [r11 + {64*t}]")
        emit(f"vmovupd ymm13, [r11 + {64*t+32}]")
        for r in range(rows):
            emit(f"vbroadcastsd ymm14, [rcx + {8*(n*r+t)}]")
            emit(f"vfmadd231pd ymm{2*r}, ymm12, ymm14")
            emit(f"vfmadd231pd ymm{2*r+1}, ymm13, ymm14")


def group(n, rows, blocks, label):
    if not blocks:
        return
    emit(f"lea r9, [rcx + {blocks*rows*n*8}]")
    print(f".p2align 5\n{label}_rows:")
    for reg in range(2 * rows):
        emit(f"vxorpd ymm{reg}, ymm{reg}, ymm{reg}")
    emit("mov r11, rdx")
    print(f".p2align 5\n{label}_terms:")
    terms(n, rows, 4)
    emit("add rcx, 32")
    emit("add r11, 256")
    emit("cmp r11, r10")
    emit(f"jb {label}_terms")
    terms(n, rows, n % 4)
    for reg in range(2 * rows):
        emit(f"vmovupd [r8 + {32*reg}], ymm{reg}")
    emit(f"add rcx, {((rows-1)*n+n%4)*8}")
    emit(f"add r8, {64*rows}")
    emit("cmp rcx, r9")
    emit(f"jb {label}_rows")


def kernel(n):
    if not 6 <= n <= 8192:
        raise ValueError("Expected a dimension from 6 to 8192")
    # Split residual groups of 7, 8 and 9 into 4+3, 4+4 and 5+4.
    tails = [(), (4, 3), (4, 4), (5, 4), (4,), (5,)][n % 6]
    name = f"stage1_{n}"
    print(f".p2align 6\n.globl {name}\n.seh_proc {name}\n{name}:")
    emit("sub rsp, 152")
    emit(".seh_stackalloc 152")
    for reg in range(6, 15):
        off = 16*(reg-6)
        emit(f"vmovaps [rsp + {off}], xmm{reg}")
        emit(f".seh_savexmm xmm{reg}, {off}")
    emit(".seh_endprologue")
    emit(f"lea r10, [rdx + {64*(n-n%4)}]")
    group(n, 6, (n-sum(tails))//6, ".L"+name+"_main")
    for i, rows in enumerate(tails):
        group(n, rows, 1, f".L{name}_tail{i}")
    for reg in range(6, 15):
        emit(f"vmovaps xmm{reg}, [rsp + {16*(reg-6)}]")
    emit("vzeroupper")
    emit("add rsp, 152")
    emit("ret")
    print(".seh_endproc")
    print(f'.section .drectve,"yn"\n.ascii " /EXPORT:{name}"\n.text')


if __name__ == "__main__":
    print(".intel_syntax noprefix\n.text")
    sizes = ([int(x) for x in sys.argv[1:]] if len(sys.argv)>1 else
             json.loads(Path(__file__).with_name("stage1-grid.json").read_text())["sizes"])
    for size in sorted(set(sizes)):
        kernel(size)
