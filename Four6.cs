using System;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using V = System.Runtime.Intrinsics.Vector256<double>;

// A reusable, single-caller workspace for a fixed factorisation n=2abc.
internal sealed class Four6 {
  readonly int a,b,c,s,n,line,block;
  readonly double[] packed,left,right,temp;
  readonly int[] swap,col;
  readonly double[] x,y,d,first,shared,tile;
  readonly V[] x8,y8,d8,first8,shared8,tile8;

  public Four6(int a,int b,int c){
    if(a<=0 || b<=0 || c<=0)throw new ArgumentOutOfRangeException();
    this.a=a; this.b=b; this.c=c;
    checked{
      s=a*b*c; n=2*s; line=a+b+c; block=s*line;
      packed=new double[5*s*s];
      left=new double[4*block]; right=new double[4*block];
      temp=new double[line];
      swap=new int[block]; col=new int[block];
      x=new double[n]; y=new double[n]; d=new double[n];
      first=new double[n]; shared=new double[n]; tile=new double[4*c];
      x8=new V[n]; y8=new V[n]; d8=new V[n];
      first8=new V[n]; shared8=new V[n]; tile8=new V[4*c];
    }
    // Exchange the free digit with one of the local row digits.
    for(int r=0;r<s;r++){
      void Map(int offset,int len,int step){
        int fixedDigit=r/step%len;
        for(int digit=0;digit<len;digit++){
          int index=r*line+offset+digit;
          int t=r+(digit-fixedDigit)*step;
          col[index]=t;
          swap[index]=t*line+offset+fixedDigit;
        }
      }
      Map(0,a,b*c); Map(a,b,c); Map(a+b,c,1);
    }
  }

  // Reduce one row or column into a+b+c values. Reuse each c-sum twice.
  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  void Reduce(double[] A,int index,int step){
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
    for(int h=0;h<4;h++){
      int origin=(h/2*n+h%2)*s;
      for(int r=0;r<s;r++){
        Reduce(A,origin+n*r,1);
        Array.Copy(temp,0,left,h*block+r*line,line);
        Reduce(A,origin+r,n);
        for(int j=0;j<line;j++){
          int target=h^(j<a?1:j<a+b?2:3);
          right[target*block+swap[r*line+j]]=temp[j];
        }
      }
    }
    // Each strip stores c consecutive coefficients for each of five products.
    int at=0;
    for(int i=0;i<s;i+=b*c)for(int u=0;u<s;u+=b*c)
    for(int j=0;j<b*c;j+=c)for(int v=0;v<b*c;v+=c){
      int f=i+j,g=s+u+v,h=i+v,l=s+u+j;
      for(int k=0;k<c;k++){
        for(int w=0;w<c;w++){
          double m0=A[(f+k)*n+g-s+w],m3=A[(g+k)*n+f+s+w];
          double m1=A[(h+w)*n+l+k],m2=A[(l+w)*n+h+k];
          packed[at+w]=m0; packed[at+c+w]=m3;
          packed[at+2*c+w]=m1; packed[at+3*c+w]=m2;
          packed[at+4*c+w]=(m0+m3)+(m1+m2);
        }
        at+=5*c;
      }
    }
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  public void Apply2(double[] B,double[] C){
    if(B.Length!=n*2 || C.Length!=B.Length)throw new ArgumentException();
    var X=x; var Y=y; var D=d;
    var F=first; var S=shared; var T=tile;
    Array.Clear(F); Array.Clear(S);
    for(int r=0;r<n;r++){
      X[r]=B[2*r];
      Y[r]=B[2*r+1];
      D[r]=X[r]-Y[r];
    }
    int at=0;
    for(int i=0;i<s;i+=b*c)for(int u=0;u<s;u+=b*c)
    for(int j=0;j<b*c;j+=c)for(int v=0;v<b*c;v+=c){
      int f=i+j,g=s+u+v,h=i+v,l=s+u+j;
      for(int w=0;w<c;w++){
        int p=g-s+w,q=f+s+w;
        T[w]=X[p]+Y[q]; T[c+w]=Y[p]+X[q];
        T[2*c+w]=Y[p]+Y[q]; T[3*c+w]=default;
      }
      for(int k=0;k<c;k++){
        var a1=X[l+k]+Y[h+k]; var a2=X[h+k]+Y[l+k];
        var b12=Y[l+k]+Y[h+k];
        double acc0=default,acc3=default,t=default;
        int w=0;
        // Four w positions at once. Leave any short tail to the scalar loop.
        if(c>=4){
          var f0=V.Zero; var f3=V.Zero; var sum=V.Zero;
          var va1=Vector256.Create(a1); var va2=Vector256.Create(a2);
          var vb=Vector256.Create(b12);
          for(;w<=c-4;w+=4){
            var b03=Vector256.LoadUnsafe(ref T[2*c+w]);
            var p0=(Vector256.LoadUnsafe(ref T[w])+vb)*Vector256.LoadUnsafe(ref packed[at+w]);
            var p3=(Vector256.LoadUnsafe(ref T[c+w])+vb)*Vector256.LoadUnsafe(ref packed[at+c+w]);
            var p1=(b03+va1)*Vector256.LoadUnsafe(ref packed[at+2*c+w]);
            var p2=(b03+va2)*Vector256.LoadUnsafe(ref packed[at+3*c+w]);
            var z=(p0+p3)+(p1+p2)-(b03+vb)*Vector256.LoadUnsafe(ref packed[at+4*c+w]);
            f0+=p0; f3+=p3; sum+=z;
            (Vector256.LoadUnsafe(ref F[h+w])+p1).StoreUnsafe(ref F[h+w]);
            (Vector256.LoadUnsafe(ref F[l+w])+p2).StoreUnsafe(ref F[l+w]);
            (Vector256.LoadUnsafe(ref T[3*c+w])+z).StoreUnsafe(ref T[3*c+w]);
          }
          acc0=Vector256.Sum(f0); acc3=Vector256.Sum(f3); t=Vector256.Sum(sum);
        }
        for(;w<c;w++){
          var b03=T[2*c+w];
          var p0=(T[w]+b12)*packed[at+w];
          var p3=(T[c+w]+b12)*packed[at+c+w];
          var p1=(a1+b03)*packed[at+2*c+w];
          var p2=(a2+b03)*packed[at+3*c+w];
          var z=(p0+p3)+(p1+p2)-(b03+b12)*packed[at+4*c+w];
          acc0+=p0; acc3+=p3; t+=z;
          F[h+w]+=p1; F[l+w]+=p2; T[3*c+w]+=z;
        }
        // Add after completing the strip. When j==v the two row pairs overlap.
        F[f+k]+=acc0; F[g+k]+=acc3;
        S[f+k]+=t; S[g+k]+=t;
        at+=5*c;
      }
      for(int w=0;w<c;w++){
        S[h+w]+=T[3*c+w]; S[l+w]+=T[3*c+w];
      }
    }
    for(int h=0;h<4;h++){
      for(int r=0;r<s;r++){
        int row=h/2*s+r;
        var fv=F[row]; var sv=S[row];
        for(int j=0;j<line;j++){
          int k=h^(j<a?1:j<a+b?2:3);
          int p=r*line+j,q=k%2*s+col[p];
          fv-=Y[q]*left[h*block+p];
          sv-=D[q]*right[h*block+p];
        }
        F[row]=fv; S[row]=sv;
      }
    }
    for(int r=0;r<n;r++){
      C[2*r]=F[r]; C[2*r+1]=F[r]-S[r];
    }
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  public void Apply8(double[] B,double[] C){
    if(B.Length!=n*8 || C.Length!=B.Length)throw new ArgumentException();
    var X=x8; var Y=y8; var D=d8;
    var F=first8; var S=shared8; var T=tile8;
    Array.Clear(F); Array.Clear(S);
    for(int r=0;r<n;r++){
      X[r]=Vector256.LoadUnsafe(ref B[8*r]);
      Y[r]=Vector256.LoadUnsafe(ref B[8*r+4]);
      D[r]=X[r]-Y[r];
    }
    int at=0;
    for(int i=0;i<s;i+=b*c)for(int u=0;u<s;u+=b*c)
    for(int j=0;j<b*c;j+=c)for(int v=0;v<b*c;v+=c){
      int f=i+j,g=s+u+v,h=i+v,l=s+u+j;
      for(int w=0;w<c;w++){
        int p=g-s+w,q=f+s+w;
        T[w]=X[p]+Y[q]; T[c+w]=Y[p]+X[q];
        T[2*c+w]=Y[p]+Y[q]; T[3*c+w]=default;
      }
      for(int k=0;k<c;k++){
        var a1=X[l+k]+Y[h+k]; var a2=X[h+k]+Y[l+k];
        var b12=Y[l+k]+Y[h+k];
        V acc0=default,acc3=default,t=default;
        int w=0;
        for(;w<c;w++){
          var b03=T[2*c+w];
          var p0=(T[w]+b12)*packed[at+w];
          var p3=(T[c+w]+b12)*packed[at+c+w];
          var p1=(a1+b03)*packed[at+2*c+w];
          var p2=(a2+b03)*packed[at+3*c+w];
          var z=(p0+p3)+(p1+p2)-(b03+b12)*packed[at+4*c+w];
          acc0+=p0; acc3+=p3; t+=z;
          F[h+w]+=p1; F[l+w]+=p2; T[3*c+w]+=z;
        }
        // Add after completing the strip. When j==v the two row pairs overlap.
        F[f+k]+=acc0; F[g+k]+=acc3;
        S[f+k]+=t; S[g+k]+=t;
        at+=5*c;
      }
      for(int w=0;w<c;w++){
        S[h+w]+=T[3*c+w]; S[l+w]+=T[3*c+w];
      }
    }
    for(int h=0;h<4;h++){
      for(int r=0;r<s;r++){
        int row=h/2*s+r;
        var fv=F[row]; var sv=S[row];
        for(int j=0;j<line;j++){
          int k=h^(j<a?1:j<a+b?2:3);
          int p=r*line+j,q=k%2*s+col[p];
          fv-=Y[q]*left[h*block+p];
          sv-=D[q]*right[h*block+p];
        }
        F[row]=fv; S[row]=sv;
      }
    }
    for(int r=0;r<n;r++){
      F[r].StoreUnsafe(ref C[8*r]); (F[r]-S[r]).StoreUnsafe(ref C[8*r+4]);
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
        int f=i+j,g=s+u+v,h=i+v,l=s+u+j;
        V* t3=T+m; V* t03=T+2*m; V* across=T+3*m;
        for(int w=0;w<m;w++){
          int p=g-s+w,q=f+s+w;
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
      // h and h+2 always address the same right-hand side. Reuse
      // its two vector loads for both output halves in the same order.
      for(int h=0;h<2;h++)for(int r=0;r<s;r++){
        var f0=F[r]; var d0=S[r]; var f1=F[s+r]; var d1=S[s+r];
        int start=h*block+r*line;
        for(int j=0;j<line;j++){
          int p=start+j;
          int q=col[r*line+j]+((j<a || j>=a+b)?(1-h)*s:h*s);
          var yq=Y[q]; var dq=D[q];
          f0-=yq*L[p]; d0-=dq*R[p];
          f1-=yq*L[p+2*block]; d1-=dq*R[p+2*block];
        }
        F[r]=f0; S[r]=d0; F[s+r]=f1; S[s+r]=d1;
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
        int f=i+j,g=s+u+v,h=i+v,l=s+u+j;
        double* t3=T+m; double* t03=T+2*m; double* across=T+3*m;
        for(int w=0;w<m;w++){
          int p=g-s+w,q=f+s+w;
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
      // h and h+2 always address the same right-hand side. Reuse
      // its two vector loads for both output halves in the same order.
      for(int h=0;h<2;h++)for(int r=0;r<s;r++){
        var f0=F[r]; var d0=S[r]; var f1=F[s+r]; var d1=S[s+r];
        int start=h*block+r*line;
        for(int j=0;j<line;j++){
          int p=start+j;
          int q=col[r*line+j]+((j<a || j>=a+b)?(1-h)*s:h*s);
          var yq=Y[q]; var dq=D[q];
          f0-=yq*L[p]; d0-=dq*R[p];
          f1-=yq*L[p+2*block]; d1-=dq*R[p+2*block];
        }
        F[r]=f0; S[r]=d0; F[s+r]=f1; S[s+r]=d1;
      }
      for(int r=0;r<n;r++){
        C[2*r]=F[r]; C[2*r+1]=F[r]-S[r];
      }
    }
  }
}
