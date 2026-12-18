"""Emit shape-specific Windows x64 FP64 panels for six tuning choices."""
from contextlib import redirect_stdout
import io
from native8 import emit
import stage1
import stage2

WIDTHS = (4, 8, 12, 16, 32)
CHOICES = ("fixed", "unroll2", "unroll8", "shortRows", "block64", "block128")
ROWS = {**stage2.ROWS, 8: 6}
SHORT = {4: 9, 8: 5, 12: 3, 16: 2, 32: 2}


def group(n, w, rows, blocks, label, k, unroll, resume):
    if not blocks:
        return
    vectors = min(w, 16)//4
    end = k-k%unroll
    emit(f"lea r9, [rcx + {blocks*rows*n*8}]")
    print(f".p2align 5\n{label}_rows:")
    for panel in range(0, w, 16):
        if panel and end:
            emit(f"sub rcx, {8*end}")
        for reg in range(vectors*rows):
            r, v = divmod(reg, vectors)
            if resume:
                emit(f"vmovupd ymm{reg}, [r8 + {8*(r*w+panel+4*v)}]")
            else:
                emit(f"vxorpd ymm{reg}, ymm{reg}, ymm{reg}")
        emit("mov r11, rdx")
        if end:
            print(f".p2align 5\n{label}_terms{panel}:")
            stage2.terms(n, w, rows, panel, unroll)
            emit(f"add rcx, {8*unroll}")
            emit(f"add r11, {w*8*unroll}")
            emit("cmp r11, r10")
            emit(f"jb {label}_terms{panel}")
        stage2.terms(n, w, rows, panel, k-end)
        for r in range(rows):
            for v in range(vectors):
                emit(f"vmovupd [r8 + {8*(r*w+panel+4*v)}], ymm{r*vectors+v}")
    emit(f"add rcx, {(rows*n-end)*8}")
    emit(f"add r8, {8*w*rows}")
    emit("cmp rcx, r9")
    emit(f"jb {label}_rows")


def sweep(n, w, rows, k, unroll, label, resume):
    # One pass over A's rows for a contiguous slice of the inner dimension.
    blocks, tail = divmod(n, rows)
    tails = [tail] if tail else []
    if 0 < 2*tail < rows:
        blocks -= 1
        tails = [(rows+tail+1)//2, (rows+tail)//2]
    emit(f"lea r10, [rdx + {8*w*(k-k%unroll)}]")
    group(n, w, rows, blocks, label+"_main", k, unroll, resume)
    for i, rem in enumerate(tails):
        group(n, w, rem, 1, f"{label}_tail{i}", k, unroll, resume)


def advance(n, w, k):
    emit(f"sub rcx, {(n*n-k)*8}")
    emit(f"add rdx, {w*k*8}")
    emit(f"sub r8, {w*n*8}")


def kernel(n, w, choice, name):
    if type(n) is not int or not 12 <= n <= 8192 or w not in WIDTHS or choice not in CHOICES:
        raise ValueError("Invalid panel plan")
    if choice == "fixed":
        # Retain the actual previous implementations, changing only symbols.
        buf = io.StringIO()
        with redirect_stdout(buf):
            if w == 8:
                stage1.kernel(n)
            else:
                stage2.kernel(n, w)
        print(buf.getvalue().replace(f"stage1_{n}" if w == 8 else f"stage2_{w}_{n}", name), end="")
        return
    rows = SHORT[w] if choice == "shortRows" else ROWS[w]
    unroll = {"unroll2": 2, "unroll8": 8}.get(choice, 4)
    k = {"block64": 64, "block128": 128}.get(choice, n)
    if choice.startswith("block") and n < 256:
        k //= 2
    k = min(n, k)
    print(f".p2align 6\n.globl {name}\n.seh_proc {name}\n{name}:")
    emit("sub rsp, 168")
    emit(".seh_stackalloc 168")
    for reg in range(6, 16):
        off = 16*(reg-6)
        emit(f"vmovaps [rsp + {off}], xmm{reg}")
        emit(f".seh_savexmm xmm{reg}, {off}")
    emit(".seh_endprologue")
    label = ".L"+name
    sweep(n, w, rows, k, unroll, label+"_first", False)
    full, rem = divmod(n, k)
    if full > 1:
        emit(f"mov eax, {full-1}")
        print(label+"_next:")
        advance(n, w, k)
        sweep(n, w, rows, k, unroll, label+"_more", True)
        emit("dec eax")
        emit(f"jnz {label}_next")
    if rem:
        advance(n, w, k)
        sweep(n, w, rows, rem, unroll, label+"_end", True)
    for reg in range(6, 16):
        emit(f"vmovaps xmm{reg}, [rsp + {16*(reg-6)}]")
    emit("vzeroupper")
    emit("add rsp, 168")
    emit("ret")
    print(".seh_endproc")
    print(f'.section .drectve,"yn"\n.ascii " /EXPORT:{name}"\n.text')
