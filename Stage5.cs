using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;
using V = System.Runtime.Intrinsics.Vector256<double>;

// One common index per set of four matrix entries. Matrix layout is reusable.
internal sealed class Four5 {
  struct Cell {
    public int i,j,k,l,p,q,r,t;
    public double u,v,w,bottom,total;
  }
  struct Correction {
    public int row,col;
    public double left,right;
  }
  readonly int n,s;
  readonly int[] bases,steps;
  readonly Cell[] cells;
  readonly Correction[] corr;
  readonly double[] y,d,first,delta;
  readonly V[] y8,d8,first8,delta8;

  public Four5(int a,int b,int c){
    s=a*b*c; n=2*s;
    bases=new[]{a,b,c}; steps=new[]{b*c,c,1};
    cells=new Cell[s*s];
    corr=new Correction[4*s*(a+b+c)];
    y=new double[n]; d=new double[n]; first=new double[n]; delta=new double[n];
    y8=new V[n]; d8=new V[n]; first8=new V[n]; delta8=new V[n];
    int index=0;
    for(int h=0;h<4;h++)for(int j=0;j<3;j++){
      int k=h^(j+1), step=steps[j], count=bases[j];
      for(int r=0;r<s;r++){
        int col=(k%2)*s+r-(r/step%count)*step;
        for(int q=0;q<count;q++)
          corr[index++]=new Correction{row=h/2*s+r,col=col+q*step};
      }
    }
    if(index!=corr.Length)throw new Exception("Bad correction count");
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  public void Make(double[] A){
    for(int q=0;q<corr.Length;q++)corr[q].left=corr[q].right=0;
    Span<int> row=stackalloc int[4], col=stackalloc int[4];
    Span<double> val=stackalloc double[4];
    int bc=steps[0], c=steps[1], index=0;
    for(int r=0;r<s;r++){
      int i=r/bc*bc, j=r%bc/c*c, k=r%c;
      for(int t=0;t<s;t++){
        int u=t/bc*bc, v=t%bc/c*c, w=t%c;
        row[0]=r; row[1]=i+v+w; row[2]=s+u+j+w; row[3]=s+u+v+k;
        col[0]=t; col[1]=s+u+j+k; col[2]=i+v+k; col[3]=s+i+j+w;
        for(int h=0;h<4;h++)val[h]=A[row[h]*n+col[h]];
        cells[index++]=new Cell{i=row[0],j=row[1],k=row[2],l=row[3],
          p=col[0],q=col[1],r=col[2],t=col[3],u=val[0],v=val[1],w=val[2],
          bottom=val[3],total=val[0]+val[1]+val[2]+val[3]};
        int start=0;
        for(int h=0;h<4;h++)for(int digit=0;digit<3;digit++){
          int count=bases[digit];
          int at=start+(row[h]%s)*count+col[h]/steps[digit]%count;
          corr[at].left+=val[h];
          corr[at].right+=val[h^(digit+1)];
          start+=s*count;
        }
      }
    }
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  public void Apply2(double[] B,double[] C){
    var Y=y; var D=d;
    var F=first; var S=delta;
    Array.Clear(F); Array.Clear(S);
    for(int i=0;i<n;i++){
      Y[i]=B[2*i+1];
      D[i]=B[2*i]-Y[i];
    }
    foreach(ref readonly var x in cells.AsSpan()){
      var z=Y[x.p]+Y[x.q]+Y[x.r]+Y[x.t];
      var p0=(z+D[x.p])*x.u;
      var p1=(z+D[x.q])*x.v;
      var p2=(z+D[x.r])*x.w;
      var p3=(z+D[x.t])*x.bottom;
      var shared=p0+p1+p2+p3-z*x.total;
      F[x.i]+=p0; F[x.j]+=p1; F[x.k]+=p2; F[x.l]+=p3;
      S[x.i]+=shared; S[x.j]+=shared; S[x.k]+=shared; S[x.l]+=shared;
    }
    foreach(ref readonly var x in corr.AsSpan()){
      F[x.row]-=Y[x.col]*x.left;
      S[x.row]-=D[x.col]*x.right;
    }
    for(int i=0;i<n;i++){
      C[2*i]=F[i]; C[2*i+1]=F[i]-S[i];
    }
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  public void Apply8(double[] B,double[] C){
    var Y=y8; var D=d8;
    var F=first8; var S=delta8;
    Array.Clear(F); Array.Clear(S);
    for(int i=0;i<n;i++){
      Y[i]=Vector256.LoadUnsafe(ref B[8*i+4]);
      D[i]=Vector256.LoadUnsafe(ref B[8*i])-Y[i];
    }
    foreach(ref readonly var x in cells.AsSpan()){
      var z=Y[x.p]+Y[x.q]+Y[x.r]+Y[x.t];
      var p0=(z+D[x.p])*x.u;
      var p1=(z+D[x.q])*x.v;
      var p2=(z+D[x.r])*x.w;
      var p3=(z+D[x.t])*x.bottom;
      var shared=p0+p1+p2+p3-z*x.total;
      F[x.i]+=p0; F[x.j]+=p1; F[x.k]+=p2; F[x.l]+=p3;
      S[x.i]+=shared; S[x.j]+=shared; S[x.k]+=shared; S[x.l]+=shared;
    }
    foreach(ref readonly var x in corr.AsSpan()){
      F[x.row]-=Y[x.col]*x.left;
      S[x.row]-=D[x.col]*x.right;
    }
    for(int i=0;i<n;i++){
      F[i].StoreUnsafe(ref C[8*i]); (F[i]-S[i]).StoreUnsafe(ref C[8*i+4]);
    }
  }
}

public sealed unsafe partial class MklMatch {
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  static void Two5(int n,double[] A,double[] B,double[] C){
    if(n%4!=0)throw new ArgumentException();
    fixed(double* a=A,b=B,c=C){
      for(int r=0;r<n;r+=4){
        var i=Vector128<double>.Zero; var j=i; var k=i; var l=i;
        for(int t=0;t<n;t++){
          var v=Sse2.LoadVector128(b+2*t);
          i=Fma.MultiplyAdd(Vector128.Create(a[r*n+t]),v,i);
          j=Fma.MultiplyAdd(Vector128.Create(a[(r+1)*n+t]),v,j);
          k=Fma.MultiplyAdd(Vector128.Create(a[(r+2)*n+t]),v,k);
          l=Fma.MultiplyAdd(Vector128.Create(a[(r+3)*n+t]),v,l);
        }
        Sse2.Store(c+2*r,i); Sse2.Store(c+2*r+2,j);
        Sse2.Store(c+2*r+4,k); Sse2.Store(c+2*r+6,l);
      }
    }
  }

  static long Elapsed5(Action f,int cnt){
    long t=Stopwatch.GetTimestamp();
    for(int i=0;i<cnt;i++)f();
    return Stopwatch.GetTimestamp()-t;
  }

  public object Stage5(IntPtr module,int a,int b,int c,int width,int seed){
    int n=2*a*b*c;
    if((width!=2 && width!=8) || n<4 || n>2048 || a<=0 || b<=0 || c<=0)
      throw new ArgumentException();
    var A=new double[n*n]; var B=new double[n*width];
    var C=new double[B.Length]; var target=new double[B.Length];
    var alg=new Four5(a,b,c);
    Action apply=width==2?()=>alg.Apply2(B,C):()=>alg.Apply8(B,C);
    Action direct=()=>Two5(n,A,B,C);
    if(width==8){
      IntPtr ptr=NativeLibrary.GetExport(module,$"cpu_8_{n}");
      direct=()=>{
        fixed(double* p=A,q=B,r=C)
          ((delegate* unmanaged[Cdecl]<double*,double*,double*,void>)ptr)(p,q,r);
      };
    }
    Check();
    IntPtr handle=IntPtr.Zero;
    try{
      int status=((delegate* unmanaged[Cdecl]<IntPtr*,int,int,int,int,int,int,double,int,int,double,int,int>)create)
        (&handle,101,111,111,n,width,n,1,n,width,0,width);
      if(status!=0 || handle==IntPtr.Zero)throw new Exception("oneMKL JIT status "+status);
      IntPtr fn=((delegate* unmanaged[Cdecl]<IntPtr,IntPtr>)get)(handle);
      if(fn==IntPtr.Zero)throw new Exception("Missing JIT");
      IntPtr plan=handle;
      Action[] ops={direct,()=>Created(fn,plan,A,B,C),apply,()=>{alg.Make(A);apply();}};
      var rng=new Random(seed);
      void Reference(){
        for(int i=0;i<n;i++)for(int j=0;j<width;j++){
          double acc=0;
          for(int k=0;k<n;k++)acc=Math.FusedMultiplyAdd(A[i*n+k],B[k*width+j],acc);
          target[i*width+j]=acc;
        }
      }
      double[] Validate(bool exact,bool stress){
        Reference();
        var errors=new double[4];
        for(int m=0;m<4;m++){
          Array.Fill(C,double.NaN);
          ops[m]();
          for(int j=0;j<width;j++){
            double diff=0,norm=0;
            for(int k=j;k<C.Length;k+=width){
              double e=C[k]-target[k];
              if(!double.IsFinite(e) || (exact && e!=0))throw new Exception("Output mismatch");
              diff+=e*e; norm+=target[k]*target[k];
            }
            if(!stress || j>=width/2)
              errors[m]=Math.Max(errors[m],Math.Sqrt(diff/Math.Max(norm,1e-100)));
          }
          if(!stress && errors[m]>1e-10)throw new Exception("Excessive relative error");
        }
        return errors;
      }
      for(int i=0;i<A.Length;i++)A[i]=rng.Next(-4,5);
      for(int i=0;i<B.Length;i++)B[i]=rng.Next(-4,5);
      alg.Make(A);
      Validate(true,false);
      for(int i=0;i<A.Length;i++)A[i]=rng.NextDouble()*2-1;
      for(int i=0;i<B.Length;i++)B[i]=rng.NextDouble()*2-1;
      alg.Make(A);
      var normal=Validate(false,false);
      int[] reps=new int[4];
      for(int m=0;m<4;m++){
        ops[m]();
        long ticks=Elapsed5(ops[m],2);
        reps[m]=(int)Math.Clamp(Math.Ceiling(.002*Stopwatch.Frequency/Math.Max(ticks,1)),1,2048);
      }
      var rounds=new long[8][];
      for(int t=0;t<8;t++){
        rounds[t]=new long[4];
        for(int j=0;j<4;j++){
          int m=(t+(t<4?j:4-j))%4;
          rounds[t][m]=Elapsed5(ops[m],reps[m]);
        }
      }
      for(int k=0;k<B.Length;k++)if(k%width<width/2)B[k]*=1099511627776.0;
      var stress=Validate(false,true);
      Check();
      return new {n,width,seed,radices=new[]{a,b,c},normal,stress,reps,rounds};
    }finally{
      if(handle!=IntPtr.Zero && ((delegate* unmanaged[Cdecl]<IntPtr,int>)destroy)(handle)!=0)
        throw new Exception("JIT release failed");
    }
  }
}
