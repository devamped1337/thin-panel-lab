using System;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using V = System.Runtime.Intrinsics.Vector256<double>;

// A reusable, single-caller workspace for a fixed factorisation n=2abc, a=b.
internal sealed class Four7 {
  readonly int a,b,c,s,n,line,block;
  readonly double[] packed,left,right,lo,hi;
  readonly int[] offset,col;
  readonly double[] x,y,d,first,shared,tile;
  readonly V[] x8,y8,d8,first8,shared8,tile8;

  public Four7(int a,int b,int c){
    if(a!=b || a<=0 || b<=0 || c<=0)throw new ArgumentOutOfRangeException();
    this.a=a; this.b=b; this.c=c;
    checked{
      s=a*b*c; n=2*s; line=a+b+c; block=s*(a+c)-a*c;
      packed=new double[5*s*s];
      left=new double[4*block]; right=new double[4*block];
      lo=new double[line]; hi=new double[line];
      offset=new int[s+1]; col=new int[4*block];
      x=new double[n]; y=new double[n]; d=new double[n];
      first=new double[n]; shared=new double[n]; tile=new double[4*c];
      x8=new V[n]; y8=new V[n]; d8=new V[n];
      first8=new V[n]; shared8=new V[n]; tile8=new V[4*c];
    }
    // Each half has a primary m-line plus a c-line. On diagonal
    // prefixes the two lines meet, so one point needs no extra slot.
    for(int r=0;r<s;r++){
      int i=r/(b*c),j=r/c%b;
      offset[r+1]=offset[r]+a+c-(i==j?1:0);
    }
    if(offset[s]!=block)throw new Exception("Correction geometry");
    for(int H=0;H<2;H++)for(int D=0;D<2;D++){
      int step=H==0?b*c:c,other=H==0?c:b*c;
      for(int r=0;r<s;r++){
        int i=r/(b*c),j=r/c%b,z=r%c;
        int p=D==0?i:j,q=D==0?j:i;
        int slot=(2*H+D)*block+offset[r];
        for(int v=0;v<a;v++)col[slot++]=D*s+p*other+z+v*step;
        for(int w=0;w<c;w++)if(i!=j || w!=z)
          col[slot++]=D*s+p*step+q*other+w;
      }
    }
  }

  // Reduce one row or column into a+b+c values. Reuse each c-sum twice.
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Reduce(double[] A,int index,int step,double[] temp){
    for(int i=0;i<a;i++){
      for(int j=0;j<b;j++){
        double v=A[index];
        index+=step;
        if(i+j==0)temp[a+b]=v; else temp[a+b]+=v;
        for(int k=1;k<c;k++){
          double z=A[index];
          index+=step;
          v+=z;
          if(i+j==0)temp[a+b+k]=z; else temp[a+b+k]+=z;
        }
        if(j==0)temp[i]=v; else temp[i]+=v;
        if(i==0)temp[a+j]=v; else temp[a+j]+=v;
      }
    }
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  public void Make(double[] A){
    if(A.Length!=n*n)throw new ArgumentException();
    // Build row and column coefficients in opposite directions. No
    // materialised permuted matrix or unmerged correction table is needed.
    int bc=b*c;
    for(int H=0;H<2;H++)for(int r=0;r<s;r++){
      int row=(H*s+r)*n;
      Reduce(A,row,1,lo); Reduce(A,row+s,1,hi);
      int i=r/bc,j=r/c%b,z=r%c;
      for(int D=0;D<2;D++){
        double[] first=D==0?hi:lo, second=D==0?lo:hi;
        int slot=(2*H+D)*block+offset[r];
        for(int v=0;v<a;v++)
          left[slot+v]=first[H*a+v]+second[(1-H)*a+v];
        if(i==j)left[slot+i]+=first[2*a+z];
        slot+=a;
        for(int w=0;w<c;w++)if(i!=j || w!=z)
          left[slot++]=first[2*a+w];
      }
    }
    for(int D=0;D<2;D++)for(int t=0;t<s;t++){
      int column=D*s+t;
      Reduce(A,column,n,lo); Reduce(A,column+s*n,n,hi);
      int i=t/bc,j=t/c%b,w=t%c;
      int step=D==0?bc:c,other=D==0?c:bc;
      for(int H=0;H<2;H++){
        double[] first=H==0?lo:hi, second=H==0?hi:lo;
        int v=H==0?i:j,p=H==0?j:i;
        int start=(2*H+D)*block;
        for(int q=0;q<a;q++){
          int r=p*step+q*other+w;
          double val=first[D*a+q]+second[(1-D)*a+q];
          if(i==j && q==p)val+=second[2*a+w];
          right[start+offset[r]+v]=val;
        }
        int third=v*step+p*other;
        for(int z=0;z<c;z++)if(i!=j || w!=z){
          int slot=a+w-(i==j && z<w?1:0);
          right[start+offset[third+z]+slot]=second[2*a+z];
        }
      }
    }
    // Each strip stores c consecutive coefficients for each of five products.
    int at=0;
    for(int i=0;i<s;i+=b*c)for(int u=0;u<s;u+=b*c)
    for(int j=0;j<b*c;j+=c)for(int v=0;v<b*c;v+=c){
      int f=i+j,g=s+v*b+u/b,h=v*b+i/b,l=s+u+j;
      int p=u+v,q=s+j*b+i/b;
      for(int k=0;k<c;k++){
        for(int w=0;w<c;w++){
          double m0=A[(f+k)*n+p+w],m3=A[(g+k)*n+q+w];
          double m1=A[(h+w)*n+l+k],m2=A[(l+w)*n+h+k];
          packed[at+w]=m0; packed[at+c+w]=m3;
          packed[at+2*c+w]=m1; packed[at+3*c+w]=m2;
          packed[at+4*c+w]=(m0+m3)+(m1+m2);
        }
        at+=5*c;
      }
    }
  }

  // Width-eight follow-up. Precomputed geometry bounds every strip to c
  // consecutive entries. Each packed tile has c strips of 5c coefficients.
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  public unsafe void ApplyStrip8(double[] B,double[] C){
    if(B.Length!=n*8 || C.Length!=B.Length)throw new ArgumentException();
    Array.Clear(first8); Array.Clear(shared8);
    fixed(V* X=x8,Y=y8,D=d8,F=first8,S=shared8,T=tile8)
    fixed(double* P=packed,L=left,R=right){
      for(int r=0;r<n;r++){
        X[r]=Vector256.LoadUnsafe(ref B[8*r]);
        Y[r]=Vector256.LoadUnsafe(ref B[8*r+4]);
        D[r]=X[r]-Y[r];
      }
      int m=c, stride=b*c;
      double* strip=P;
      for(int i=0;i<s;i+=stride)for(int u=0;u<s;u+=stride)
      for(int j=0;j<stride;j+=m)for(int v=0;v<stride;v+=m){
        int f=i+j,g=s+v*b+u/b,h=v*b+i/b,l=s+u+j;
        V* t3=T+m; V* t03=T+2*m; V* across=T+3*m;
        for(int w=0;w<m;w++){
          int p=u+v+w,q=s+j*b+i/b+w;
          T[w]=X[p]+Y[q]; t3[w]=Y[p]+X[q];
          t03[w]=Y[p]+Y[q]; across[w]=default;
        }
        V* fh=F+h; V* fl=F+l;
        for(int k=0;k<m;k++){
          var a1=X[l+k]+Y[h+k]; var a2=X[h+k]+Y[l+k];
          var b12=Y[l+k]+Y[h+k];
          V acc0=default,acc3=default,t=default;
          double* m3=strip+m; double* m1=strip+2*m;
          double* m2=strip+3*m; double* mt=strip+4*m;
          for(int w=0;w<m;w++){
            var z03=t03[w];
            var p0=(T[w]+b12)*strip[w];
            var p3=(t3[w]+b12)*m3[w];
            var p1=(a1+z03)*m1[w];
            var p2=(a2+z03)*m2[w];
            var z=(p0+p3)+(p1+p2)-(z03+b12)*mt[w];
            acc0+=p0; acc3+=p3; t+=z;
            fh[w]+=p1; fl[w]+=p2; across[w]+=z;
          }
          F[f+k]+=acc0; F[g+k]+=acc3;
          S[f+k]+=t; S[g+k]+=t;
          strip+=5*m;
        }
        for(int w=0;w<m;w++){
          S[h+w]+=across[w]; S[l+w]+=across[w];
        }
      }
      // Corrections in physical row order. Each stored entry is used once.
      for(int H=0;H<2;H++)for(int r=0;r<s;r++){
        int row=H*s+r;
        var f0=F[row]; var d0=S[row];
        for(int half=0;half<2;half++){
          int start=(2*H+half)*block;
          int end=start+offset[r+1];
          for(int p=start+offset[r];p<end;p++){
            int q=col[p];
            f0-=Y[q]*L[p]; d0-=D[q]*R[p];
          }
        }
        F[row]=f0; S[row]=d0;
      }
      for(int r=0;r<n;r++){
        F[r].StoreUnsafe(ref C[8*r]); (F[r]-S[r]).StoreUnsafe(ref C[8*r+4]);
      }
    }
  }

  // Width-two follow-up. Precomputed geometry bounds every strip to c
  // consecutive entries. Each packed tile has c strips of 5c coefficients.
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  public unsafe void ApplyStrip2(double[] B,double[] C){
    if(B.Length!=n*2 || C.Length!=B.Length)throw new ArgumentException();
    Array.Clear(first); Array.Clear(shared);
    fixed(double* X=x,Y=y,D=d,F=first,S=shared,T=tile)
    fixed(double* P=packed,L=left,R=right){
      for(int r=0;r<n;r++){
        X[r]=B[2*r];
        Y[r]=B[2*r+1];
        D[r]=X[r]-Y[r];
      }
      int m=c, stride=b*c;
      double* strip=P;
      for(int i=0;i<s;i+=stride)for(int u=0;u<s;u+=stride)
      for(int j=0;j<stride;j+=m)for(int v=0;v<stride;v+=m){
        int f=i+j,g=s+v*b+u/b,h=v*b+i/b,l=s+u+j;
        double* t3=T+m; double* t03=T+2*m; double* across=T+3*m;
        for(int w=0;w<m;w++){
          int p=u+v+w,q=s+j*b+i/b+w;
          T[w]=X[p]+Y[q]; t3[w]=Y[p]+X[q];
          t03[w]=Y[p]+Y[q]; across[w]=default;
        }
        double* fh=F+h; double* fl=F+l;
        for(int k=0;k<m;k++){
          var a1=X[l+k]+Y[h+k]; var a2=X[h+k]+Y[l+k];
          var b12=Y[l+k]+Y[h+k];
          double acc0=default,acc3=default,t=default;
          double* m3=strip+m; double* m1=strip+2*m;
          double* m2=strip+3*m; double* mt=strip+4*m;
          int w=0;
          if(m>=4){
            var f0=V.Zero; var f3=V.Zero; var sum=V.Zero;
            var va1=Vector256.Create(a1); var va2=Vector256.Create(a2);
            var vb=Vector256.Create(b12);
            for(;w<=m-4;w+=4){
              var z03=Vector256.Load(t03+w);
              var p0=(Vector256.Load(T+w)+vb)*Vector256.Load(strip+w);
              var p3=(Vector256.Load(t3+w)+vb)*Vector256.Load(m3+w);
              var p1=(va1+z03)*Vector256.Load(m1+w);
              var p2=(va2+z03)*Vector256.Load(m2+w);
              var z=(p0+p3)+(p1+p2)-(z03+vb)*Vector256.Load(mt+w);
              f0+=p0; f3+=p3; sum+=z;
              (Vector256.Load(fh+w)+p1).Store(fh+w);
              (Vector256.Load(fl+w)+p2).Store(fl+w);
              (Vector256.Load(across+w)+z).Store(across+w);
            }
            acc0=Vector256.Sum(f0); acc3=Vector256.Sum(f3); t=Vector256.Sum(sum);
          }
          for(;w<m;w++){
            var z03=t03[w];
            var p0=(T[w]+b12)*strip[w];
            var p3=(t3[w]+b12)*m3[w];
            var p1=(a1+z03)*m1[w];
            var p2=(a2+z03)*m2[w];
            var z=(p0+p3)+(p1+p2)-(z03+b12)*mt[w];
            acc0+=p0; acc3+=p3; t+=z;
            fh[w]+=p1; fl[w]+=p2; across[w]+=z;
          }
          F[f+k]+=acc0; F[g+k]+=acc3;
          S[f+k]+=t; S[g+k]+=t;
          strip+=5*m;
        }
        for(int w=0;w<m;w++){
          S[h+w]+=across[w]; S[l+w]+=across[w];
        }
      }
      // Corrections in physical row order. Each stored entry is used once.
      for(int H=0;H<2;H++)for(int r=0;r<s;r++){
        int row=H*s+r;
        var f0=F[row]; var d0=S[row];
        for(int half=0;half<2;half++){
          int start=(2*H+half)*block;
          int end=start+offset[r+1];
          for(int p=start+offset[r];p<end;p++){
            int q=col[p];
            f0-=Y[q]*L[p]; d0-=D[q]*R[p];
          }
        }
        F[row]=f0; S[row]=d0;
      }
      for(int r=0;r<n;r++){
        C[2*r]=F[r]; C[2*r+1]=F[r]-S[r];
      }
    }
  }
}
