using System;
using static ThinDirect8;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;
using V=System.Runtime.Intrinsics.Vector256<double>;

// One level of Strassen-Winograd. Each leaf uses an ordinary FMA kernel.
// All dimensions and buffer sizes are fixed by SplitTest before pointer use.
public sealed unsafe partial class LayoutStudy {
  double[][] inputs,outputs;
  double[] forms,right,products;

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void MakeForms(){
    int m=N/2,s=m*m;
    fixed(double* a=A,h=forms){
      for(int i=0;i<m;i++)for(int j=0;j<m;j+=4){
        int t=i*N+j,k=i*m+j;
        V a11=Avx.LoadVector256(a+t),a12=Avx.LoadVector256(a+t+m);
        V a21=Avx.LoadVector256(a+t+m*N),a22=Avx.LoadVector256(a+t+m*N+m);
        V s1=a21+a22,s2=s1-a11,s3=a11-a21,s4=a12-s2;
        Avx.Store(h+k,s1);Avx.Store(h+s+k,s2);
        Avx.Store(h+2*s+k,s3);Avx.Store(h+3*s+k,s4);
      }
    }
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization | MethodImplOptions.NoInlining)]
  static void Leaf4(double* a,int ld,double* b,double* c,int n){
    for(int i=0;i<n;i+=8){
      V u0=V.Zero,u1=V.Zero,u2=V.Zero,u3=V.Zero;
      V u4=V.Zero,u5=V.Zero,u6=V.Zero,u7=V.Zero;
      double* row=a+i*ld;
      for(int j=0;j<n;j++){
        V x=Avx.LoadVector256(b+4*j);
        u0=Fma.MultiplyAdd(Avx.BroadcastScalarToVector256(row+j),x,u0);
        u1=Fma.MultiplyAdd(Avx.BroadcastScalarToVector256(row+ld+j),x,u1);
        u2=Fma.MultiplyAdd(Avx.BroadcastScalarToVector256(row+2*ld+j),x,u2);
        u3=Fma.MultiplyAdd(Avx.BroadcastScalarToVector256(row+3*ld+j),x,u3);
        u4=Fma.MultiplyAdd(Avx.BroadcastScalarToVector256(row+4*ld+j),x,u4);
        u5=Fma.MultiplyAdd(Avx.BroadcastScalarToVector256(row+5*ld+j),x,u5);
        u6=Fma.MultiplyAdd(Avx.BroadcastScalarToVector256(row+6*ld+j),x,u6);
        u7=Fma.MultiplyAdd(Avx.BroadcastScalarToVector256(row+7*ld+j),x,u7);
      }
      double* z=c+4*i;
      Avx.Store(z,u0);Avx.Store(z+4,u1);Avx.Store(z+8,u2);Avx.Store(z+12,u3);
      Avx.Store(z+16,u4);Avx.Store(z+20,u5);Avx.Store(z+24,u6);Avx.Store(z+28,u7);
    }
  }
  [MethodImpl(MethodImplOptions.AggressiveInlining)]
  static void Leaf(double* a,int ld,double* b,double* c,int n,int width){
    if(width==8)Leaf8(a,ld,b,c,n);
    else Leaf4(a,ld,b,c,n);
  }
  // Two independent panels share each broadcast of a matrix entry.
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Joint(){
    if(inputs.Length==1){DirectSingle();return;}
    int n=N;
    fixed(double* a=A){
      for(int k=0;k<inputs.Length;k+=2){
        fixed(double* b=inputs[k],d=inputs[k+1],c=outputs[k],e=outputs[k+1]){
          for(int i=0;i<n;i+=2){
            V u0=V.Zero,v0=V.Zero,u1=V.Zero,v1=V.Zero;
            V s0=V.Zero,t0=V.Zero,s1=V.Zero,t1=V.Zero;
            double* row=a+i*n;
            for(int j=0;j<n;j++){
              V l=Avx.BroadcastScalarToVector256(row+j);
              V r=Avx.BroadcastScalarToVector256(row+n+j);
              V x=Avx.LoadVector256(b+8*j),y=Avx.LoadVector256(b+8*j+4);
              u0=Fma.MultiplyAdd(l,x,u0);v0=Fma.MultiplyAdd(l,y,v0);
              u1=Fma.MultiplyAdd(r,x,u1);v1=Fma.MultiplyAdd(r,y,v1);
              x=Avx.LoadVector256(d+8*j);y=Avx.LoadVector256(d+8*j+4);
              s0=Fma.MultiplyAdd(l,x,s0);t0=Fma.MultiplyAdd(l,y,t0);
              s1=Fma.MultiplyAdd(r,x,s1);t1=Fma.MultiplyAdd(r,y,t1);
            }
            double* z=c+8*i;
            Avx.Store(z,u0);Avx.Store(z+4,v0);Avx.Store(z+8,u1);Avx.Store(z+12,v1);
            z=e+8*i;
            Avx.Store(z,s0);Avx.Store(z+4,t0);Avx.Store(z+8,s1);Avx.Store(z+12,t1);
          }
        }
      }
    }
  }
  void DirectSingle(){B=inputs[0];C=outputs[0];Direct4();}

  // Process all panels for four rows before advancing through A.
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Across(){
    int n=N;
    fixed(double* a=A){
      for(int i=0;i<n;i+=4){
        for(int k=0;k<inputs.Length;k++){
          fixed(double* b=inputs[k],c=outputs[k]){
            double* row=a+i*n;
            V u0=V.Zero,u1=V.Zero,u2=V.Zero,u3=V.Zero;
            V v0=V.Zero,v1=V.Zero,v2=V.Zero,v3=V.Zero;
            for(int j=0;j<n;j++){
              Step8(row+j,n,b+8*j,ref u0,ref v0,ref u1,ref v1,ref u2,ref v2,ref u3,ref v3);
            }
            double* z=c+8*i;
            Avx.Store(z,u0);Avx.Store(z+4,v0);Avx.Store(z+8,u1);Avx.Store(z+12,v1);
            Avx.Store(z+16,u2);Avx.Store(z+20,v2);Avx.Store(z+24,u3);Avx.Store(z+28,v3);
          }
        }
      }
    }
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Straight(int mode){
    for(int k=0;k<inputs.Length;k++){
      B=inputs[k];C=outputs[k];
      if(mode==0)Direct4();
      else if(mode==1)Direct6();
      else Multiply(N,A,B,C);
    }
  }

  // One panel splits into two 4-column halves. For two or more panels,
  // use two distinct 8-column panels as the left and right halves.
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Split(bool seven){
    int n=N,m=n/2,s=m*m,w=inputs.Length==1?4:8,d=m*w;
    fixed(double* a=A,h=forms,t=right,p=products){
      for(int k=0;k<inputs.Length;k+=w/4){
        int other=w==4?k:k+1;
        fixed(double* b0=inputs[k],b1=inputs[other],c0=outputs[k],c1=outputs[other]){
          for(int i=0;i<m;i++)for(int j=0;j<w;j+=4){
            int l=i*8+j,r=l+(8-w),q=i*w+j;
            V b11=Avx.LoadVector256(b0+l),b12=Avx.LoadVector256(b1+r);
            V b21=Avx.LoadVector256(b0+l+8*m),b22=Avx.LoadVector256(b1+r+8*m);
            Avx.Store(t+q,b11);Avx.Store(t+d+q,b21);Avx.Store(t+2*d+q,b22);
            if(seven){
              V t1=b12-b11,t2=b22-t1;
              Avx.Store(t+3*d+q,t2-b21);Avx.Store(t+4*d+q,t1);
              Avx.Store(t+5*d+q,t2);Avx.Store(t+6*d+q,b22-b12);
            }else Avx.Store(t+3*d+q,b12);
          }
          Leaf(a,n,t,p,m,w);
          Leaf(a+m,n,t+d,p+d,m,w);
          if(seven){
            Leaf(h+3*s,m,t+2*d,p+2*d,m,w);
            Leaf(a+m*n+m,n,t+3*d,p+3*d,m,w);
            Leaf(h,m,t+4*d,p+4*d,m,w);
            Leaf(h+s,m,t+5*d,p+5*d,m,w);
            Leaf(h+2*s,m,t+6*d,p+6*d,m,w);
          }else{
            Leaf(a,n,t+3*d,p+2*d,m,w);
            Leaf(a+m,n,t+2*d,p+3*d,m,w);
            Leaf(a+m*n,n,t,p+4*d,m,w);
            Leaf(a+m*n+m,n,t+d,p+5*d,m,w);
            Leaf(a+m*n,n,t+3*d,p+6*d,m,w);
            Leaf(a+m*n+m,n,t+2*d,p+7*d,m,w);
          }
          for(int i=0;i<m;i++)for(int j=0;j<w;j+=4){
            int l=i*8+j,r=l+(8-w),q=i*w+j;
            V p1=Avx.LoadVector256(p+q),p2=Avx.LoadVector256(p+d+q);
            V p3=Avx.LoadVector256(p+2*d+q),p4=Avx.LoadVector256(p+3*d+q);
            V p5=Avx.LoadVector256(p+4*d+q),p6=Avx.LoadVector256(p+5*d+q);
            V p7=Avx.LoadVector256(p+6*d+q);
            V c12,c21,c22;
            if(seven){
              V u2=p1+p6,u3=u2+p7;
              c12=(u2+p5)+p3;c21=u3-p4;c22=u3+p5;
            }else{
              c12=p3+p4;c21=p5+p6;c22=p7+Avx.LoadVector256(p+7*d+q);
            }
            Avx.Store(c0+l,p1+p2);Avx.Store(c1+r,c12);
            Avx.Store(c0+l+8*m,c21);Avx.Store(c1+r+8*m,c22);
          }
        }
      }
    }
  }

  public static object SplitTest(int n,int seed,int count,bool integral){
    if(n<16 || n>2048 || n%16!=0 || (count!=1 && count!=2 && count!=8))
      throw new ArgumentException("Expected n divisible by 16 in [16,2048] and 1, 2 or 8 panels");
    if(!Avx2.IsSupported || !Fma.IsSupported)throw new PlatformNotSupportedException();
    var o=new LayoutStudy();
    o.N=n;o.A=new double[n*n];o.forms=new double[n*n];
    o.inputs=new double[count][];o.outputs=new double[count][];
    o.right=new double[7*4*n];o.products=new double[8*4*n];
    var rng=new Random(seed);
    double Next()=>integral?rng.Next(-7,8):rng.NextDouble()*2-1;
    for(int i=0;i<n*n;i++)o.A[i]=Next();
    for(int k=0;k<count;k++){
      o.inputs[k]=new double[8*n];o.outputs[k]=new double[8*n];
      for(int i=0;i<8*n;i++)o.inputs[k][i]=Next();
    }
    return o.MeasureSplit(seed,integral);
  }
  object MeasureSplit(int seed,bool integral){
    int n=N,count=inputs.Length;
    MakeForms();
    Action[] f={ ()=>Straight(0),()=>Straight(1),()=>Straight(2),
                 ()=>Split(false),()=>Split(true),()=>{MakeForms();Split(true);},Joint,Across };
    var expected=new double[count][];
    Straight(0);
    for(int k=0;k<count;k++){
      B=inputs[k];C=outputs[k];
      expected[k]=integral?Reference():(double[])C.Clone();
    }
    var err=new double[f.Length];
    for(int i=0;i<f.Length;i++){
      foreach(var panel in outputs)Array.Fill(panel,double.NaN);
      if(i==5)Array.Fill(forms,double.NaN);
      f[i]();
      for(int k=0;k<count;k++){
        double e=0,norm=0;
        for(int j=0;j<n*8;j++){
          double got=outputs[k][j],want=expected[k][j],diff=got-want;
          if(!double.IsFinite(got) || (integral && got!=want) ||
             ((i<3 || i>=6) && !integral && BitConverter.DoubleToInt64Bits(got)!=BitConverter.DoubleToInt64Bits(want)))
            throw new Exception("Output failed at "+i+"/"+k+"/"+j);
          e+=diff*diff;norm+=want*want;
        }
        err[i]=Math.Max(err[i],Math.Sqrt(e/norm));
        if(!(err[i]<1e-11))throw new Exception("Accuracy");
      }
    }
    if(integral)return true;
    var ms=new double[8][];var reps=new int[8];var med=new double[8];
    for(int i=0;i<8;i++){
      ms[i]=new double[16];int c=1;
      while(Time(f[i],c)*c<2.0 && c<4096)c*=2;
      reps[i]=c;
    }
    for(int r=0;r<16;r++)for(int j=0;j<8;j++){
      bool flip=(r>=8)^(seed%2==0);
      int i=(3*r+(flip?7-j:j))%8;
      ms[i][r]=Time(f[i],reps[i]);
    }
    for(int i=0;i<8;i++)med[i]=Mid(ms[i]);
    return new {n,seed,count,ms,med,reps,err};
  }
}
