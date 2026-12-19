using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Runtime.Intrinsics.X86;

/// <summary>Checked access to the Windows x64 Stage 2 assembly exports.</summary>
public sealed unsafe class NativePanel {
  // Load once per process. Bound delegates can outlive this wrapper.
  readonly IntPtr library;
  public NativePanel(string dll){
    if(!OperatingSystem.IsWindows() || RuntimeInformation.ProcessArchitecture!=Architecture.X64 ||
       !Avx2.IsSupported || !Fma.IsSupported)throw new PlatformNotSupportedException();
    library=NativeLibrary.Load(Path.GetFullPath(dll));
  }
  public Action<double[],double[],double[]> Bind(int n,int width){
    if(width is not (4 or 12 or 16 or 32))throw new ArgumentOutOfRangeException(nameof(width));
    if(n<12 || n>8192)throw new ArgumentOutOfRangeException(nameof(n));
    if(!NativeLibrary.TryGetExport(library,$"stage2_{width}_{n}",out IntPtr fn))
      throw new ArgumentException("This dimension was not compiled into the DLL",nameof(n));
    return (a,b,c)=>{
      ArgumentNullException.ThrowIfNull(a);
      ArgumentNullException.ThrowIfNull(b);
      ArgumentNullException.ThrowIfNull(c);
      if(a.Length!=n*n || b.Length!=n*width || c.Length!=n*width || c==a || c==b)
        throw new ArgumentException("Wrong buffer length or output aliases an input");
      fixed(double* x=a,y=b,z=c)
        ((delegate* unmanaged[Cdecl]<double*,double*,double*,void>)fn)(x,y,z);
    };
  }
}
