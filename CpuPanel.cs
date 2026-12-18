using System;
using System.IO;
using System.Text.Json;
using Microsoft.Win32;
using System.Runtime.InteropServices;
using System.Runtime.Intrinsics.X86;

/// <summary>Checked access to the Windows x64 CPU-tuned assembly exports.</summary>
public sealed unsafe class CpuPanel {
  // Load once per process. Bound delegates can outlive this wrapper.
  readonly IntPtr library;
  public CpuPanel(string directory){
    if(!OperatingSystem.IsWindows() || RuntimeInformation.ProcessArchitecture!=Architecture.X64 ||
       !Avx2.IsSupported || !Fma.IsSupported)throw new PlatformNotSupportedException();
    string root=Path.GetFullPath(directory);
    using var manifest=JsonDocument.Parse(File.ReadAllBytes(Path.Combine(root,"manifest.json")));
    var cpu=manifest.RootElement.GetProperty("cpu");
    var name=(string)Registry.GetValue(@"HKEY_LOCAL_MACHINE\HARDWARE\DESCRIPTION\System\CentralProcessor\0",
                                        "ProcessorNameString","unknown");
    if(cpu.GetProperty("signature").GetInt32()!=X86Base.CpuId(1,0).Item1 ||
       cpu.GetProperty("model").GetString()!=name.Trim())
      throw new PlatformNotSupportedException("Regenerate the panels on this CPU");
    library=NativeLibrary.Load(Path.Combine(root,"panels.dll"));
  }
  public Action<double[],double[],double[]> Bind(int n,int width){
    if(width is not (4 or 8 or 12 or 16 or 32))throw new ArgumentOutOfRangeException(nameof(width));
    if(n<12 || n>8192)throw new ArgumentOutOfRangeException(nameof(n));
    if(!NativeLibrary.TryGetExport(library,$"cpu_{width}_{n}",out IntPtr fn))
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
