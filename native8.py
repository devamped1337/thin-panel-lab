"""Emit fixed-size AVX2/FMA products for the Windows x64 calling convention."""
from generate8 import SIZES

# Each entry point receives A in rcx, B in rdx and C in r8. r9 is the end
# of this row group, r10 is the end of B and r11 walks B. All arguments are
# checked in the managed wrapper before the pointer call.
VARIANTS = {"u4": (4, False), "copy": (4, True), "u8": (8, False)}


def emit(op):
    print("    " + op)


def group(n, rows, blocks, unroll, copies, label):
    if not blocks:
        return
    emit(f"lea r9, [rcx + {blocks*rows*n*8}]")
    print(f".p2align 5\n{label}_rows:")
    for reg in range(2 * rows):
        emit(f"vxorpd ymm{reg}, ymm{reg}, ymm{reg}")
    emit("mov r11, rdx")
    print(f".p2align 5\n{label}_terms:")
    for t in range(unroll):
        emit(f"vmovupd ymm12, [r11 + {64*t}]")
        emit(f"vmovupd ymm13, [r11 + {64*t+32}]")
        for r in range(rows):
            low, high = 2*r, 2*r+1
            emit(f"vbroadcastsd ymm14, [rcx + {8*(n*r+t)}]")
            emit(f"vfmadd231pd ymm{low}, ymm12, ymm14")
            if copies and t > 0:
                # Same fused arithmetic, but send the high half through a
                # temporary register as seen in part of the .NET inner loop.
                emit(f"vfmadd213pd ymm14, ymm13, ymm{high}")
                emit(f"vmovapd ymm{high}, ymm14")
            else:
                emit(f"vfmadd231pd ymm{high}, ymm13, ymm14")
    emit(f"add rcx, {8*unroll}")
    emit(f"add r11, {64*unroll}")
    emit("cmp r11, r10")
    emit(f"jb {label}_terms")
    for reg in range(2 * rows):
        emit(f"vmovupd [r8 + {32*reg}], ymm{reg}")
    emit(f"add rcx, {(rows-1)*n*8}")
    emit(f"add r8, {64*rows}")
    emit("cmp rcx, r9")
    emit(f"jb {label}_rows")


def kernel(n, tag, unroll, copies):
    tail = {0: 0, 2: 8, 4: 4}[n % 6]
    assert n >= tail and n % unroll == 0 and (n-tail) % 6 == 0
    name = f"thin_{tag}_{n}"
    print(f".p2align 6\n.globl {name}\n.seh_proc {name}\n{name}:")
    emit("sub rsp, 152")
    emit(".seh_stackalloc 152")
    for reg in range(6, 15):
        off = 16*(reg-6)
        emit(f"vmovaps [rsp + {off}], xmm{reg}")
        emit(f".seh_savexmm xmm{reg}, {off}")
    emit(".seh_endprologue")
    emit(f"lea r10, [rdx + {64*n}]")
    group(n, 6, (n-tail)//6, unroll, copies, ".L"+name+"_main")
    group(n, 4, tail//4, unroll, copies, ".L"+name+"_tail")
    for reg in range(6, 15):
        emit(f"vmovaps xmm{reg}, [rsp + {16*(reg-6)}]")
    emit("vzeroupper")
    emit("add rsp, 152")
    emit("ret")
    print(".seh_endproc")
    print(f'.section .drectve,"yn"\n.ascii " /EXPORT:{name}"\n.text')


if __name__ == "__main__":
    print(".intel_syntax noprefix\n.text")
    for size in SIZES:
        for variant, args in VARIANTS.items():
            kernel(size, variant, *args)
