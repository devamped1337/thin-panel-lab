using System;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;
using V=System.Runtime.Intrinsics.Vector256<double>;

public sealed unsafe partial class LayoutStudy {
  // Apply the edge (i,j) in the same arithmetic order as Packed2.
  [MethodImpl(MethodImplOptions.AggressiveInlining)]
  static void Edge(V left,V right,V xi,V yi,V xj,V yj,
                   ref V ui,ref V wi,ref V uj,ref V wj){
    V p=left*(xj+yi);
    V q=right*(xi+yj);
    V r=(left-right)*(yj-yi);
    ui+=p;wi+=q+r;
    uj+=q;wj+=p+r;
  }

  [MethodImpl(MethodImplOptions.AggressiveInlining)]
  void Finish(int i,V x,V y,ref V u,ref V w){
    V corr=Vector256.Create(R[i])*y;
    u-=corr;
    w=Fma.MultiplyAddNegated(Vector256.Create(L[i]),x+y,w+corr);
  }

  // A value-type parameter lets the JIT specialise the two access patterns.
  struct Stream {}
  struct Square {}
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void DoubleRow<Layout>(int t) where Layout:struct {
    int n=N;
    if(t<2 || (t&1)!=0 || t>n)throw new ArgumentException("Even tile size required");
    Array.Clear(C);
    fixed(double* a=A,b=B,c=C,ab=AB){
      for(int ii=0;ii<n;ii+=t){
        int endI=Math.Min(ii+t,n);
        for(int jj=ii;jj<n;jj+=t){
          int endJ=Math.Min(jj+t,n);
          for(int i=ii;i<endI;i+=2){
            double* bi=b+8*i;double* ci=c+8*i;
            V x0=Avx.LoadVector256(bi),y0=Avx.LoadVector256(bi+4);
            V x1=Avx.LoadVector256(bi+8),y1=Avx.LoadVector256(bi+12);
            V u0=Avx.LoadVector256(ci),w0=Avx.LoadVector256(ci+4);
            V u1=Avx.LoadVector256(ci+8),w1=Avx.LoadVector256(ci+12);
            if(ii==jj){
              V g=Avx.BroadcastScalarToVector256(a+i*n+i)*(x0+y0);
              u0+=g;w0+=g;
              Edge(Avx.BroadcastScalarToVector256(a+i*n+i+1),
                   Avx.BroadcastScalarToVector256(a+(i+1)*n+i),
                   x0,y0,x1,y1,ref u0,ref w0,ref u1,ref w1);
              g=Avx.BroadcastScalarToVector256(a+(i+1)*n+i+1)*(x1+y1);
              u1+=g;w1+=g;
            }
            int start=Math.Max(i+2,jj);
            // Packed row k starts at k*(2*n-k-1) doubles.
            int off0=i*(2*n-i-1)+2*(start-i-1);
            int off1=(i+1)*(2*n-i-2)+2*(start-i-2);
            for(int j=start;j<endJ;j++,off0+=2,off1+=2){
              V xj=Avx.LoadVector256(b+8*j),yj=Avx.LoadVector256(b+8*j+4);
              V uj=Avx.LoadVector256(c+8*j),wj=Avx.LoadVector256(c+8*j+4);
              if(typeof(Layout)==typeof(Stream)){
                Edge(Avx.BroadcastScalarToVector256(ab+off0),Avx.BroadcastScalarToVector256(ab+off0+1),
                     x0,y0,xj,yj,ref u0,ref w0,ref uj,ref wj);
                Edge(Avx.BroadcastScalarToVector256(ab+off1),Avx.BroadcastScalarToVector256(ab+off1+1),
                     x1,y1,xj,yj,ref u1,ref w1,ref uj,ref wj);
              }else{
                Edge(Avx.BroadcastScalarToVector256(a+i*n+j),Avx.BroadcastScalarToVector256(a+j*n+i),
                     x0,y0,xj,yj,ref u0,ref w0,ref uj,ref wj);
                Edge(Avx.BroadcastScalarToVector256(a+(i+1)*n+j),Avx.BroadcastScalarToVector256(a+j*n+i+1),
                     x1,y1,xj,yj,ref u1,ref w1,ref uj,ref wj);
              }
              Avx.Store(c+8*j,uj);Avx.Store(c+8*j+4,wj);
            }
            if(endJ==n){
              Finish(i,x0,y0,ref u0,ref w0);Finish(i+1,x1,y1,ref u1,ref w1);
            }
            Avx.Store(ci,u0);Avx.Store(ci+4,w0);
            Avx.Store(ci+8,u1);Avx.Store(ci+12,w1);
          }
        }
      }
    }
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Direct6(){
    int n=N;
    fixed(double* a=A,b=B,c=C){
      int i=0;
      for(;i<=n-6;i+=6){
        V a0=V.Zero,a1=V.Zero,a2=V.Zero,a3=V.Zero,a4=V.Zero,a5=V.Zero;
        V b0=V.Zero,b1=V.Zero,b2=V.Zero,b3=V.Zero,b4=V.Zero,b5=V.Zero;
        double* row=a+i*n;
        for(int j=0;j<n;j++){
          V x=Avx.LoadVector256(b+j*8),y=Avx.LoadVector256(b+j*8+4);
          V m=Avx.BroadcastScalarToVector256(row+j);
          a0=Fma.MultiplyAdd(m,x,a0);b0=Fma.MultiplyAdd(m,y,b0);
          m=Avx.BroadcastScalarToVector256(row+n+j);
          a1=Fma.MultiplyAdd(m,x,a1);b1=Fma.MultiplyAdd(m,y,b1);
          m=Avx.BroadcastScalarToVector256(row+2*n+j);
          a2=Fma.MultiplyAdd(m,x,a2);b2=Fma.MultiplyAdd(m,y,b2);
          m=Avx.BroadcastScalarToVector256(row+3*n+j);
          a3=Fma.MultiplyAdd(m,x,a3);b3=Fma.MultiplyAdd(m,y,b3);
          m=Avx.BroadcastScalarToVector256(row+4*n+j);
          a4=Fma.MultiplyAdd(m,x,a4);b4=Fma.MultiplyAdd(m,y,b4);
          m=Avx.BroadcastScalarToVector256(row+5*n+j);
          a5=Fma.MultiplyAdd(m,x,a5);b5=Fma.MultiplyAdd(m,y,b5);
        }
        double* z=c+8*i;
        Avx.Store(z,a0);Avx.Store(z+4,b0);Avx.Store(z+8,a1);Avx.Store(z+12,b1);
        Avx.Store(z+16,a2);Avx.Store(z+20,b2);Avx.Store(z+24,a3);Avx.Store(z+28,b3);
        Avx.Store(z+32,a4);Avx.Store(z+36,b4);Avx.Store(z+40,a5);Avx.Store(z+44,b5);
      }
      for(;i<n;i++){
        V u=V.Zero,w=V.Zero;
        for(int j=0;j<n;j++){
          V v=Avx.BroadcastScalarToVector256(a+i*n+j);
          u=Fma.MultiplyAdd(v,Avx.LoadVector256(b+8*j),u);
          w=Fma.MultiplyAdd(v,Avx.LoadVector256(b+8*j+4),w);
        }
        Avx.Store(c+8*i,u);Avx.Store(c+8*i+4,w);
      }
    }
  }

  public static object RegisterTest(int n,int seed,bool checkOnly){
    var o=new LayoutStudy();o.Init(n,seed);return o.CompareRegisters(seed,checkOnly);
  }
  object CompareRegisters(int seed,bool checkOnly){
    int n=N;
    Direct4();var dr=(double[])C.Clone();
    Direct6();Same(dr);
    Pair();var pr=(double[])C.Clone();
    Packed2();Same(pr);
    foreach(int t in new int[]{2,6,14,16,32,64,n}){
      if(t>n)continue;
      DoubleRow<Stream>(t);Same(pr);
      DoubleRow<Square>(t);Same(pr);
    }
    if(checkOnly)return true;
    if(n<64)throw new ArgumentException("Timed sizes start at 64");
    Action[] f={Direct4,Direct6,Packed2,()=>DoubleRow<Stream>(n),
                ()=>Tiles(A,n,16),()=>DoubleRow<Square>(16),
                ()=>DoubleRow<Square>(32),()=>DoubleRow<Square>(64)};
    const int rounds=16;
    var ms=new double[f.Length][];var reps=new int[f.Length];var med=new double[f.Length];
    for(int i=0;i<f.Length;i++){
      ms[i]=new double[rounds];
      f[i]();Same(i<2?dr:pr);
      int k=1;
      while(Time(f[i],k)*k<3 && k<8192)k*=2;
      reps[i]=k;
    }
    for(int r=0;r<rounds;r++)for(int j=0;j<f.Length;j++){
      bool reverse=(r>=8)^(seed%2==0);
      int i=(3*r+(reverse?7-j:j))%8;
      ms[i][r]=Time(f[i],reps[i]);
    }
    for(int i=0;i<f.Length;i++)med[i]=Mid(ms[i]);
    return new {n,seed,ms,med,reps};
  }
}
