"""Order-preserving Windows x64 FP32 panels, including mixed 8+4 lanes."""
from native8 import emit
from panelgen import WIDTHS

CHOICES = ("direct", "u2", "u8", "short", "block64", "block128", "block256", "alternate")
ROWS = {4: 12, 8: 12, 12: 6, 16: 6, 32: 3}
SHORT = {4: 9, 8: 9, 12: 5, 16: 5, 32: 2}
ALT = {4: 14, 8: 14, 12: 4, 16: 12, 32: 6}


def design(n, w, choice):
    rows = (SHORT if choice == "short" else ALT if choice == "alternate" else ROWS)[w]
    step = {"u2": 2, "u8": 8}.get(choice, 4)
    k = n
    if choice.startswith("block"):
        k = int(choice[5:]) // (4 if n < 256 else 2 if n < 768 else 1)
    span = w//2 if choice == "alternate" and w >= 16 else w
    lane = 4 if choice == "alternate" and w == 12 else 8
    parts = [(i, "ymm" if span-i >= 8 and lane == 8 else "xmm") for i in range(0, span, lane)]
    return rows, step, min(k,n), span, parts


def terms(n, w, rows, panel, parts, count):
    v = len(parts)
    for t in range(count):
        if v < 4:
            base = 15-v
            assert rows*v <= base
            for i, (col, reg) in enumerate(parts):
                emit(f"vmovups {reg}{base+i}, [r11 + {4*(t*w+panel+col)}]")
            for r in range(rows):
                emit(f"vbroadcastss {parts[0][1]}15, [rcx + {4*(n*r+t)}]")
                for i, (_, reg) in enumerate(parts):
                    emit(f"vfmadd231ps {reg}{v*r+i}, {reg}{base+i}, {reg}15")
        else:
            assert rows <= 3
            for r in range(rows):
                emit(f"vbroadcastss ymm{12+r}, [rcx + {4*(n*r+t)}]")
            for i, (col, reg) in enumerate(parts):
                emit(f"vmovups ymm15, [r11 + {4*(t*w+panel+col)}]")
                for r in range(rows):
                    emit(f"vfmadd231ps ymm{v*r+i}, ymm15, ymm{12+r}")


def group(n, w, rows, blocks, label, k, step, resume, span, parts):
    if not blocks:
        return
    end = k-k%step
    emit(f"lea r9, [rcx + {blocks*rows*n*4}]")
    print(f".p2align 5\n{label}_rows:")
    for panel in range(0, w, span):
        if panel and end:
            emit(f"sub rcx, {4*end}")
        for r in range(rows):
            for i, (col, reg) in enumerate(parts):
                acc = f"{reg}{len(parts)*r+i}"
                if resume:
                    emit(f"vmovups {acc}, [r8 + {4*(r*w+panel+col)}]")
                else:
                    emit(f"vxorps {acc}, {acc}, {acc}")
        emit("mov r11, rdx")
        if end:
            print(f".p2align 5\n{label}_terms{panel}:")
            terms(n, w, rows, panel, parts, step)
            emit(f"add rcx, {4*step}")
            emit(f"add r11, {w*4*step}")
            emit("cmp r11, r10")
            emit(f"jb {label}_terms{panel}")
        terms(n, w, rows, panel, parts, k-end)
        for r in range(rows):
            for i, (col, reg) in enumerate(parts):
                emit(f"vmovups [r8 + {4*(r*w+panel+col)}], {reg}{len(parts)*r+i}")
    emit(f"add rcx, {(rows*n-end)*4}")
    emit(f"add r8, {4*w*rows}")
    emit("cmp rcx, r9")
    emit(f"jb {label}_rows")


def sweep(n, w, rows, k, unroll, label, resume, span, parts):
    # One pass over A's rows for a contiguous slice of the inner dimension.
    blocks, tail = divmod(n, rows)
    tails = [tail] if tail else []
    if 0 < 2*tail < rows:
        blocks -= 1
        tails = [(rows+tail+1)//2, (rows+tail)//2]
    emit(f"lea r10, [rdx + {4*w*(k-k%unroll)}]")
    group(n, w, rows, blocks, label+"_main", k, unroll, resume, span, parts)
    for i, rem in enumerate(tails):
        group(n, w, rem, 1, f"{label}_tail{i}", k, unroll, resume, span, parts)


def advance(n, w, k):
    emit(f"sub rcx, {(n*n-k)*4}")
    emit(f"add rdx, {w*k*4}")
    emit(f"sub r8, {w*n*4}")


def kernel(n, w, choice, name):
    if type(n) is not int or not 12 <= n <= 8192 or w not in WIDTHS or choice not in CHOICES:
        raise ValueError("Invalid panel plan")
    rows, unroll, k, span, parts = design(n, w, choice)
    print(f".p2align 6\n.globl {name}\n.seh_proc {name}\n{name}:")
    emit("sub rsp, 168")
    emit(".seh_stackalloc 168")
    for reg in range(6, 16):
        off = 16*(reg-6)
        emit(f"vmovaps [rsp + {off}], xmm{reg}")
        emit(f".seh_savexmm xmm{reg}, {off}")
    emit(".seh_endprologue")
    label = ".L"+name
    sweep(n, w, rows, k, unroll, label+"_first", False, span, parts)
    full, rem = divmod(n, k)
    if full > 1:
        emit(f"mov eax, {full-1}")
        print(label+"_next:")
        advance(n, w, k)
        sweep(n, w, rows, k, unroll, label+"_more", True, span, parts)
        emit("dec eax")
        emit(f"jnz {label}_next")
    if rem:
        advance(n, w, k)
        sweep(n, w, rows, rem, unroll, label+"_end", True, span, parts)
    for reg in range(6, 16):
        emit(f"vmovaps xmm{reg}, [rsp + {16*(reg-6)}]")
    emit("vzeroupper")
    emit("add rsp, 168")
    emit("ret")
    print(".seh_endproc")
    print(f'.section .drectve,"yn"\n.ascii " /EXPORT:{name}"\n.text')
