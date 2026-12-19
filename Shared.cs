using System;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;
using V=System.Runtime.Intrinsics.Vector256<double>;

public sealed unsafe partial class LayoutStudy {
  struct Cached {}
  struct Total {}
  struct Ordinary {}

  [MethodImpl(MethodImplOptions.AggressiveInlining)]
  static void AddEdge<Mode,Storage>(double* at,V xi,V yi,V xj,V yj,
                                    ref V ui,ref V wi,ref V uj,ref V wj)
                                    where Mode:struct where Storage:struct {
    V a=Avx.BroadcastScalarToVector256(at);
    V b=Avx.BroadcastScalarToVector256(at+1);
    V d=typeof(Storage)==typeof(Cached)?Avx.BroadcastScalarToVector256(at+2):a-b;
    V p=a*(xj+yi),q=b*(xi+yj);
    ui+=p;uj+=q;
    if(typeof(Mode)==typeof(Total)){
      // Keep the sum of the two uncorrected outputs in w.
      V h=Fma.MultiplyAdd(d,yj-yi,p+q);
      wi+=h;wj+=h;
    }else{
      V r=d*(yj-yi);
      wi+=q+r;wj+=p+r;
    }
  }

  [MethodImpl(MethodImplOptions.AggressiveInlining)]
  void Complete<Mode>(int i,V x,V y,ref V u,ref V w) where Mode:struct {
    if(typeof(Mode)==typeof(Total)){
      u-=Vector256.Create(R[i])*y;
      w=Fma.MultiplyAddNegated(Vector256.Create(L[i]),x+y,w-u);
    }else Finish(i,x,y,ref u,ref w);
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void PanelRows<Mode,Storage>() where Mode:struct where Storage:struct {
    int n=N,k=typeof(Storage)==typeof(Cached)?3:2;
    Array.Clear(C);
    fixed(double* a=A,b=B,c=C,ab=typeof(Storage)==typeof(Cached)?ABD:AB){
      for(int i=0;i<n;i+=2){
        double* bi=b+8*i;double* ci=c+8*i;
        V x0=Avx.LoadVector256(bi),y0=Avx.LoadVector256(bi+4);
        V x1=Avx.LoadVector256(bi+8),y1=Avx.LoadVector256(bi+12);
        V u0=Avx.LoadVector256(ci),w0=Avx.LoadVector256(ci+4);
        V u1=Avx.LoadVector256(ci+8),w1=Avx.LoadVector256(ci+12);
        V g=Avx.BroadcastScalarToVector256(a+i*n+i)*(x0+y0);
        u0+=g;w0+=typeof(Mode)==typeof(Total)?g+g:g;
        int off0=(i*(2*n-i-1)/2)*k,off1=off0+(n-i-1)*k;
        AddEdge<Mode,Storage>(ab+off0,x0,y0,x1,y1,ref u0,ref w0,ref u1,ref w1);
        off0+=k;
        g=Avx.BroadcastScalarToVector256(a+(i+1)*n+i+1)*(x1+y1);
        u1+=g;w1+=typeof(Mode)==typeof(Total)?g+g:g;
        for(int j=i+2;j<n;j++,off0+=k,off1+=k){
          V xj=Avx.LoadVector256(b+8*j),yj=Avx.LoadVector256(b+8*j+4);
          V uj=Avx.LoadVector256(c+8*j),wj=Avx.LoadVector256(c+8*j+4);
          AddEdge<Mode,Storage>(ab+off0,x0,y0,xj,yj,ref u0,ref w0,ref uj,ref wj);
          AddEdge<Mode,Storage>(ab+off1,x1,y1,xj,yj,ref u1,ref w1,ref uj,ref wj);
          Avx.Store(c+8*j,uj);Avx.Store(c+8*j+4,wj);
        }
        Complete<Mode>(i,x0,y0,ref u0,ref w0);
        Complete<Mode>(i+1,x1,y1,ref u1,ref w1);
        Avx.Store(ci,u0);Avx.Store(ci+4,w0);
        Avx.Store(ci+8,u1);Avx.Store(ci+12,w1);
      }
    }
  }

  double[] Relative(double[] expected){
    var e=new double[2];var norm=new double[2];
    for(int i=0;i<C.Length;i++){
      int h=(i/4)%2;double d=C[i]-expected[i];
      e[h]+=d*d;norm[h]+=expected[i]*expected[i];
    }
    for(int h=0;h<2;h++){
      e[h]=Math.Sqrt(e[h]/norm[h]);
      if(!double.IsFinite(e[h]))throw new Exception("Undefined error");
    }
    return e;
  }
  void PrepareThree(){
    ABD=new double[3*D.Length];
    PackRows(ABD,true);
  }

  // Exact integer examples. Even after scaling, all direct products and
  // partial sums are representable since n*7*7 < 2^53 before scaling.
  public static object TestScale(int n,int seed,int exponent){
    if(exponent < -48 || exponent > 48)throw new ArgumentOutOfRangeException();
    var o=new LayoutStudy();o.Init(n,seed);
    var rng=new Random(seed);
    for(int i=0;i<o.A.Length;i++)o.A[i]=rng.Next(-7,8);
    for(int i=0;i<o.B.Length;i++)
      o.B[i]=Math.ScaleB((double)rng.Next(-7,8),(i%8<4)?Math.Max(exponent,0):Math.Max(-exponent,0));
    o.PackRows(o.AB,false);o.PrepareThree();
    o.Direct4();var truth=(double[])o.C.Clone();
    o.PanelRows<Ordinary,Stream>();var ordinary=o.Relative(truth);
    o.PanelRows<Total,Stream>();var total=o.Relative(truth);
    var saved=(double[])o.C.Clone();
    o.PanelRows<Total,Cached>();o.Same(saved);
    if(exponent==0 && ordinary[0]+ordinary[1]+total[0]+total[1]!=0)
      throw new Exception("Integer mismatch");
    // Diagnostic only. Normalize each input column by its own maximum's
    // binary exponent. Only use this on the bounded integer test family.
    var shifts=new int[8];
    for(int k=0;k<8;k++){
      double peak=0;
      for(int j=k;j<o.B.Length;j+=8)peak=Math.Max(peak,Math.Abs(o.B[j]));
      shifts[k]=peak==0?0:Math.ILogB(peak);
      for(int j=k;j<o.B.Length;j+=8)o.B[j]=Math.ScaleB(o.B[j],-shifts[k]);
    }
    o.PanelRows<Total,Stream>();
    for(int j=0;j<o.C.Length;j++)o.C[j]=Math.ScaleB(o.C[j],shifts[j%8]);
    var balanced=o.Relative(truth);
    if(balanced[0]!=0 || balanced[1]!=0)throw new Exception("Scaling mismatch");
    return new {n,seed,exponent,ordinary,total,balanced};
  }
  public static object TotalTest(int n,int seed){
    var o=new LayoutStudy();o.Init(n,seed);o.PrepareThree();
    return o.CompareTotal(seed);
  }
  object CompareTotal(int seed){
    int n=N;
    Direct4();var dr=(double[])C.Clone();
    Pair();var pr=(double[])C.Clone();
    var ordinary=Relative(dr);
    PanelRows<Total,Stream>();var tr=(double[])C.Clone();
    var total=Relative(dr);
    if(Math.Max(Math.Max(total[0],total[1]),Math.Max(ordinary[0],ordinary[1]))>1e-11)
      throw new Exception("Balanced input error");
    Action[] f={Direct4,Packed2,()=>DoubleRow<Stream>(n),Packed3,
                PanelRows<Ordinary,Stream>,PanelRows<Ordinary,Cached>,
                PanelRows<Total,Stream>,PanelRows<Total,Cached>};

    const int rounds=16;
    var ms=new double[f.Length][];var reps=new int[f.Length];var med=new double[f.Length];
    for(int i=0;i<f.Length;i++){
      ms[i]=new double[rounds];
      f[i]();Same(i==0?dr:(i>=6?tr:pr));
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
    return new {n,seed,ms,med,reps,ordinary,total};
  }
}
