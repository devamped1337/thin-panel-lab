using System;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;
using V=System.Runtime.Intrinsics.Vector256<double>;

// Compile with LayoutStudy.cs. The extra arrays used by the reference
// methods in the harness are not accessed by Sums or Tiles.
public sealed unsafe partial class LayoutStudy {
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Sums(){
    Array.Clear(L);
    for(int i=0;i<N;i++){
      double r=0;
      for(int j=0;j<N;j++){double a=A[i*N+j];r+=a;L[j]+=a;}
      R[i]=r;
    }
  }

  // t = N is the unblocked control. Retain each output row's ordering:
  // lower-index terms, diagonal, upper-index terms, then corrections.
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Tiles(double[] src,int pitch,int t){
    Array.Clear(C);
    int n=N;
    fixed(double* a=src,b=B,c=C){
      for(int ii=0;ii<n;ii+=t){
        int endI=Math.Min(ii+t,n);
        for(int jj=ii;jj<n;jj+=t){
          int endJ=Math.Min(jj+t,n);
          for(int i=ii;i<endI;i++){
            V x=Avx.LoadVector256(b+8*i),y=Avx.LoadVector256(b+8*i+4);
            V u=Avx.LoadVector256(c+8*i),w=Avx.LoadVector256(c+8*i+4);
            if(ii==jj){
              V diag=Avx.BroadcastScalarToVector256(a+i*pitch+i)*(x+y);
              u+=diag;w+=diag;
            }
            for(int j=Math.Max(i+1,jj);j<endJ;j++){
              V v=Avx.LoadVector256(b+8*j+4);
              V left=Avx.BroadcastScalarToVector256(a+i*pitch+j);
              V right=Avx.BroadcastScalarToVector256(a+j*pitch+i);
              V p=left*(Avx.LoadVector256(b+8*j)+y);
              V q=right*(x+v);
              V r=(left-right)*(v-y);
              u+=p; w+=q+r;
              Avx.Store(c+8*j,Avx.LoadVector256(c+8*j)+q);
              Avx.Store(c+8*j+4,Avx.LoadVector256(c+8*j+4)+(p+r));
            }
            if(endJ==n){
              V corr=Vector256.Create(R[i])*y;
              u-=corr;w=Fma.MultiplyAddNegated(Vector256.Create(L[i]),x+y,w+corr);
            }
            Avx.Store(c+8*i,u);Avx.Store(c+8*i+4,w);
          }
        }
      }
    }
  }

  // Block the contraction dimension in the direct method too.
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void DirectBlocks(int t){
    int n=N;
    fixed(double* a=A,b=B,c=C){
      for(int jj=0;jj<n;jj+=t){
        int end=Math.Min(jj+t,n);
        for(int i=0;i<n;i+=4){
          double* z=c+i*8;
          V a0=V.Zero,a1=V.Zero,a2=V.Zero,a3=V.Zero;
          V b0=V.Zero,b1=V.Zero,b2=V.Zero,b3=V.Zero;
          if(jj!=0){
            a0=Avx.LoadVector256(z);b0=Avx.LoadVector256(z+4);
            a1=Avx.LoadVector256(z+8);b1=Avx.LoadVector256(z+12);
            a2=Avx.LoadVector256(z+16);b2=Avx.LoadVector256(z+20);
            a3=Avx.LoadVector256(z+24);b3=Avx.LoadVector256(z+28);
          }
          double* row=a+i*n;
          for(int j=jj;j<end;j++){
            V x=Avx.LoadVector256(b+j*8),y=Avx.LoadVector256(b+j*8+4);
            V m=Avx.BroadcastScalarToVector256(row+j);
            a0=Fma.MultiplyAdd(m,x,a0); b0=Fma.MultiplyAdd(m,y,b0);
            m=Avx.BroadcastScalarToVector256(row+n+j);
            a1=Fma.MultiplyAdd(m,x,a1); b1=Fma.MultiplyAdd(m,y,b1);
            m=Avx.BroadcastScalarToVector256(row+2*n+j);
            a2=Fma.MultiplyAdd(m,x,a2); b2=Fma.MultiplyAdd(m,y,b2);
            m=Avx.BroadcastScalarToVector256(row+3*n+j);
            a3=Fma.MultiplyAdd(m,x,a3); b3=Fma.MultiplyAdd(m,y,b3);
          }
          Avx.Store(z,a0);Avx.Store(z+4,b0);Avx.Store(z+8,a1);Avx.Store(z+12,b1);
          Avx.Store(z+16,a2);Avx.Store(z+20,b2);Avx.Store(z+24,a3);Avx.Store(z+28,b3);
        }
      }
    }
  }
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Fused(int t){
    double[] src=A;int pitch=N;Array.Clear(R);Array.Clear(L);
    Array.Clear(C);
    int n=N;
    fixed(double* a=src,b=B,c=C){
      for(int ii=0;ii<n;ii+=t){
        int endI=Math.Min(ii+t,n);
        for(int jj=ii;jj<n;jj+=t){
          int endJ=Math.Min(jj+t,n);
          for(int i=ii;i<endI;i++){
            V x=Avx.LoadVector256(b+8*i),y=Avx.LoadVector256(b+8*i+4);
            V u=Avx.LoadVector256(c+8*i),w=Avx.LoadVector256(c+8*i+4);
            double row=R[i],col=L[i];
            if(ii==jj){
              row+=a[i*pitch+i];col+=a[i*pitch+i];
              V diag=Avx.BroadcastScalarToVector256(a+i*pitch+i)*(x+y);
              u+=diag;w+=diag;
            }
            for(int j=Math.Max(i+1,jj);j<endJ;j++){
              V v=Avx.LoadVector256(b+8*j+4);
              double l=a[i*pitch+j],h=a[j*pitch+i];
              row+=l;col+=h;R[j]+=h;L[j]+=l;
              V left=Vector256.Create(l),right=Vector256.Create(h);
              V p=left*(Avx.LoadVector256(b+8*j)+y);
              V q=right*(x+v);
              V r=(left-right)*(v-y);
              u+=p; w+=q+r;
              Avx.Store(c+8*j,Avx.LoadVector256(c+8*j)+q);
              Avx.Store(c+8*j+4,Avx.LoadVector256(c+8*j+4)+(p+r));
            }
            R[i]=row;L[i]=col;
            if(endJ==n){
              V corr=Vector256.Create(R[i])*y;
              u-=corr;w=Fma.MultiplyAddNegated(Vector256.Create(L[i]),x+y,w+corr);
            }
            Avx.Store(c+8*i,u);Avx.Store(c+8*i+4,w);
          }
        }
      }
    }
  }

  public static object MeasureReuse(int n,int seed,int count){
    if(count<1 || count>64)throw new ArgumentException("Panel count outside [1,64]");
    var o=new LayoutStudy();o.Init(n,seed);return o.Reuse(n,seed,count);
  }
  object Reuse(int n,int seed,int count){
    var rng=new Random(seed+1069);
    var panels=new double[count][];
    for(int k=0;k<count;k++){
      B=panels[k]=new double[8*n];
      for(int j=0;j<B.Length;j++)B[j]=rng.NextDouble()*2-1;
      Sums();Pair();var expected=(double[])C.Clone();
      Fused(16);Same(expected);
      Tiles(A,N,16);Same(expected);
      Packed2();Same(expected);
    }
    // Include each setup in every timed batch. All storage is preallocated.
    Action[] f={
      ()=>{foreach(var v in panels){B=v;Direct4();}},
      ()=>{PackRows(AB,false);foreach(var v in panels){B=v;Packed2();}},
      ()=>{Sums();foreach(var v in panels){B=v;Tiles(A,N,16);}},
      ()=>{B=panels[0];Fused(16);for(int j=1;j<panels.Length;j++){B=panels[j];Tiles(A,N,16);}}
    };
    var ms=new double[4][];var med=new double[4];
    for(int i=0;i<4;i++){f[i]();ms[i]=new double[8];}
    for(int r=0;r<8;r++)for(int j=0;j<4;j++){
      int i=(r+(r<4?j:3-j))%4;
      ms[i][r]=Time(f[i],1);
    }
    for(int i=0;i<4;i++)med[i]=Mid(ms[i]);
    return new {n,seed,count,med,ms};
  }
  void Same(double[] expected){
    for(int i=0;i<C.Length;i++)
      if(!double.IsFinite(C[i]) || BitConverter.DoubleToInt64Bits(C[i])!=BitConverter.DoubleToInt64Bits(expected[i]))
        throw new Exception("different result at "+i);
  }
  void Init(int n,int seed){
    if(!Avx2.IsSupported||!Fma.IsSupported)throw new PlatformNotSupportedException();
    if(n<4||n>2048||n%4!=0)throw new ArgumentException("Expected n divisible by 4 in [4,2048]");
    var rng=new Random(seed);N=n;
    A=new double[n*n];B=new double[n*8];C=new double[n*8];
    R=new double[n];L=new double[n];D=new double[n*(n-1)/2];AB=new double[2*D.Length];
    for(int i=0;i<A.Length;i++)A[i]=rng.NextDouble()*2-1;
    for(int i=0;i<B.Length;i++)B[i]=rng.NextDouble()*2-1;
    Pack();PackRows(AB,false);
  }
  static double Mid(double[] t){
    var a=(double[])t.Clone();Array.Sort(a);return (a[(a.Length-1)/2]+a[a.Length/2])/2;
  }
  public static object MeasureTiles(int n,int seed){
    var o=new LayoutStudy();o.Init(n,seed);return o.Grid(n,seed);
  }
  object Grid(int n,int seed){
    Direct4();var dr=(double[])C.Clone();
    Pair();var pr=(double[])C.Clone();
    double err=0,norm=0;
    for(int i=0;i<C.Length;i++){double d=dr[i]-pr[i];err+=d*d;norm+=dr[i]*dr[i];}
    double rel=Math.Sqrt(err/norm);
    if(!(rel<1e-11))throw new Exception("accuracy");
    Sums();
    foreach(int t in new int[]{1,3,8,16,32,64,128,n}){Tiles(A,n,t);Same(pr);}
    foreach(int t in new int[]{31,128,256}){DirectBlocks(t);Same(dr);}
    Action[] f={Direct4,()=>DirectBlocks(128),Pair,Packed2,()=>Tiles(A,n,n),
                ()=>Tiles(A,n,8),()=>Tiles(A,n,16),()=>Tiles(A,n,32),()=>Tiles(A,n,64),
                Sums,()=>PackRows(AB,false),()=>{Sums();Tiles(A,n,32);}};
    var ms=new double[f.Length][];var reps=new int[f.Length];var med=new double[f.Length];
    for(int i=0;i<f.Length;i++){
      f[i]();if(i!=9&&i!=10)Same(i<2?dr:pr);
      ms[i]=new double[f.Length];int count=1;
      while(Time(f[i],count)*count<2.5 && count<8192)count*=2;
      reps[i]=count;
    }
    for(int r=0;r<f.Length;r++)for(int j=0;j<f.Length;j++){
      int i=(r+(seed%2==0?f.Length-1-j:j))%f.Length;
      ms[i][r]=Time(f[i],reps[i]);
    }
    for(int i=0;i<f.Length;i++)med[i]=Mid(ms[i]);
    return new {n,seed,rel,ms,med,reps};
  }
  public static object ProbePitch(int seed){
    var o=new LayoutStudy();o.Init(1000,seed);return o.Probe(seed);
  }
  object Probe(int seed){
    int[] pitches={1000,1008,1016,1020,1022,1023,1024,1025,1026,1028,1032,1040,1048};
    var buf=GC.AllocateArray<double>(N*1048,pinned:true);
    Pair();var truth=(double[])C.Clone();Sums();
    int m=pitches.Length;var row=new double[m][];var tile=new double[m][];
    var rowMed=new double[m];var tileMed=new double[m];
    for(int i=0;i<m;i++){row[i]=new double[m];tile[i]=new double[m];}
    int pitch=N;
    Action a=()=>Tiles(buf,pitch,N),b=()=>Tiles(buf,pitch,32);
    for(int r=0;r<m;r++)for(int j=0;j<m;j++){
      int i=(r*5+(seed%2==0?m-1-j:j))%m;
      pitch=pitches[i];Array.Fill(buf,double.NaN);
      for(int k=0;k<N;k++)Array.Copy(A,k*N,buf,k*pitch,N);
      a();Same(truth);b();Same(truth);
      if((r+i+seed)%2==0){row[i][r]=Time(a,1);tile[i][r]=Time(b,1);}
      else{tile[i][r]=Time(b,1);row[i][r]=Time(a,1);}
    }
    for(int i=0;i<m;i++){rowMed[i]=Mid(row[i]);tileMed[i]=Mid(tile[i]);}
    return new {seed,pitches,row,tile,rowMed,tileMed};
  }
}
