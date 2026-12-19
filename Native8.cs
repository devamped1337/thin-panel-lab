using System;
using System.IO;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Runtime.Intrinsics.X86;

/// <summary>Windows x64 eight-column product with per-shape native entry points.</summary>
public sealed unsafe class Native8 {
  readonly IntPtr lib;
  public Native8(string file){
    if(!OperatingSystem.IsWindows() || RuntimeInformation.ProcessArchitecture!=Architecture.X64 ||
       !Avx2.IsSupported || !Fma.IsSupported)throw new PlatformNotSupportedException();
    // Keep the module resident for the lifetime of its delegates. Load once per process.
    lib=NativeLibrary.Load(Path.GetFullPath(file));
  }

  public Action<double[],double[],double[]> Bind(int n,string variant="u4"){
    if(n is not (64 or 128 or 256 or 504 or 512 or 1000 or 1024 or 1536))
      throw new ArgumentOutOfRangeException(nameof(n));
    if(variant is not ("copy" or "u4" or "u8"))throw new ArgumentException("Unknown variant");
    var fn=NativeLibrary.GetExport(lib,"thin_"+variant+"_"+n);
    return (a,b,c)=>Run(n,fn,a,b,c);
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  static void Run(int n,IntPtr fn,double[] a,double[] b,double[] c){
    ArgumentNullException.ThrowIfNull(a);
    ArgumentNullException.ThrowIfNull(b);
    ArgumentNullException.ThrowIfNull(c);
    if(a.Length!=n*n || b.Length!=8*n || c.Length!=8*n || c==a || c==b)
      throw new ArgumentException("Wrong size or output alias");
    fixed(double* x=a,y=b,z=c)
      ((delegate* unmanaged[Cdecl]<double*,double*,double*,void>)fn)(x,y,z);
  }
}
