"""Build the opt-in exact integer DLL using the project's Zig compiler."""
from pathlib import Path
import subprocess, os

root = Path(__file__).resolve().parent
out = root/"blas-deps"/"stage19"
dll = out/"exact19.dll"
if __name__ == "__main__":
    out.mkdir(parents=True,exist_ok=True)
    zig = root/"blas-deps"/"zig14"/"zig.exe"
    env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(out/"global"), ZIG_LOCAL_CACHE_DIR=str(out/"local"))
    subprocess.run([zig,"-cc1","-triple","x86_64-pc-windows-msvc","-emit-obj","-ffreestanding","-fdeclspec","-isystem",zig.parent/"lib"/"include",
                    "-target-feature","+avx2","-O3","-fwrapv","-Wall","-Wextra","-Werror","-std=c11",root/"exact19.c","-o","exact19.obj"],
                   cwd=out,env=env,check=True)
    subprocess.run([zig,"lld-link","/dll","/noentry","/nodefaultlib","/machine:x64",
                    "/out:exact19.dll","exact19.obj"],cwd=out,env=env,check=True)
