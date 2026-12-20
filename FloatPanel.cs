using System;
using System.IO;
using System.Text.Json;
using Microsoft.Win32;
using System.Runtime.InteropServices;
using System.Runtime.Intrinsics.X86;

/// <summary>Checked access to the Windows x64 CPU-tuned FP32 assembly exports.</summary>
public sealed unsafe class FloatPanel {
  // Load once per process. Bound delegates can outlive this wrapper.
  readonly IntPtr library;
  public FloatPanel(string directory){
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
  public Action<float[],float[],float[]> Bind(int n,int width){
    if(width is not (4 or 8 or 12 or 16 or 32))throw new ArgumentOutOfRangeException(nameof(width));
    if(n<12 || n>8192)throw new ArgumentOutOfRangeException(nameof(n));
    if(!NativeLibrary.TryGetExport(library,$"fp32_{width}_{n}_0",out IntPtr aligned) ||
       !NativeLibrary.TryGetExport(library,$"fp32_{width}_{n}_1",out IntPtr other))
      throw new ArgumentException("This dimension was not compiled into the DLL",nameof(n));
    return (a,b,c)=>{
      ArgumentNullException.ThrowIfNull(a);
      ArgumentNullException.ThrowIfNull(b);
      ArgumentNullException.ThrowIfNull(c);
      if(a.Length!=n*n || b.Length!=n*width || c.Length!=n*width || c==a || c==b)
        throw new ArgumentException("Wrong buffer length or output aliases an input");
      // Inspect B only after pinning. Its address may change between calls.
      fixed(float* x=a,y=b,z=c){
        var fn=((nuint)y&31)==0?aligned:other;
        ((delegate* unmanaged[Cdecl]<float*,float*,float*,void>)fn)(x,y,z);
      }
    };
  }
}
