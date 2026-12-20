using System;
using System.Runtime.CompilerServices;
using System.Runtime.Intrinsics;
using V = System.Runtime.Intrinsics.Vector256<double>;

// One plan per caller, side n. B stores x then y in each row, or four of each.
internal sealed class Edge8 {
  struct Group {
    public int i,j,k,l,p,q;
    public double u,v,w,t,h,g,total;
  }
  struct Pair {
    public int i,j;
    public double u,v,total;
  }
  struct Margin {
    public int i,j,k,slot;
    public double left,right;
  }
  readonly int n,m;
  readonly Group[] full,partial;
  readonly Pair[] pairs;
  readonly Margin[] margins;
  readonly double[] row,col,diag,left,right;
  readonly int[] a,b;
  readonly double[] x,y,d,f,s;
  readonly V[] x8,y8,d8,f8,s8;

  public Edge8(int n){
    if(n<6 || n>2048)throw new ArgumentOutOfRangeException(nameof(n));
    this.n=n;
    int vertices=4;
    while(vertices*(vertices-1)/2<n)vertices++;
    m=vertices;
    int[,] id=new int[m,m];
    a=new int[n]; b=new int[n];
    int at=0;
    // n is the sentinel for a missing edge. Vector scratch has a zero guard.
    for(int j=0;j<m;j++)for(int i=0;i<j;i++){
      id[i,j]=id[j,i]=Math.Min(n,at);
      if(at<n){a[at]=i; b[at]=j;}
      at++;
    }
    int r=at-n;
    int count=m*(m-1)*(m-2)*(m-3)/24-r*(r-1)*(r-2)/6;
    int z=m-1-r;
    int complete=(m-1)*(m-2)*(m-3)*(m-4)/24+z*(z-1)*(z-2)/6;
    full=new Group[complete]; partial=new Group[count-complete];
    int nf=0,np=0;
    for(int v=3;v<m;v++)for(int u=2;u<v;u++)
    for(int t=1;t<u;t++)for(int h=0;h<t;h++){
      var g=new Group{i=id[h,t],j=id[u,v],k=id[h,u],l=id[t,v],p=id[h,v],q=id[t,u]};
      // The three edges on h,t,u always exist.
      if(g.j<n)full[nf++]=g;
      else if(g.p<n)partial[np++]=g;
    }
    if(nf!=full.Length || np!=partial.Length)throw new InvalidOperationException();
    pairs=new Pair[m*(m-1)*(m-2)/2-2*r*(m-2)+r*(r-1)/2];
    int na=0;
    for(int h=0;h<m;h++)for(int i=0;i<m;i++)if(i!=h && id[h,i]<n)
      for(int j=i+1;j<m;j++)if(j!=h && id[h,j]<n)
        pairs[na++]=new Pair{i=id[h,i],j=id[h,j]};
    if(na!=pairs.Length)throw new InvalidOperationException();
    int size=n*(m-2)-r*(r-1)/2-(z==1?m-2:z==2?1:0);
    margins=new Margin[size];
    int nm=0;
    for(int i=0;i<n;i++)for(int c=0;c<m;c++)if(c!=a[i] && c!=b[i]){
      int j=id[a[i],c],k=id[b[i],c];
      int degree=c==m-1?z:m-2+(c<z?1:0);
      int used=(j<n?1:0)+(k<n?1:0);
      if(used>0 && degree>used)margins[nm++]=new Margin{i=i,j=j,k=k,slot=i*m+c};
    }
    if(nm!=size)throw new InvalidOperationException();
    row=new double[n]; col=new double[n]; diag=new double[n];
    left=new double[n*m]; right=new double[n*m];
    x=new double[n+1]; y=new double[n+1]; d=new double[n+1];
    f=new double[n+1]; s=new double[n+1];
    x8=new V[n+1]; y8=new V[n+1]; d8=new V[n+1];
    f8=new V[n+1]; s8=new V[n+1];
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  public void Make(double[] A){
    if(A.Length!=n*n)throw new ArgumentException();
    Array.Clear(col); Array.Clear(left); Array.Clear(right);
    for(int i=0;i<n;i++){
      int u=a[i],v=b[i];
      double sum=0;
      for(int j=0;j<n;j++){
        double value=A[i*n+j];
        if(i==j)continue;
        sum+=value; col[j]+=value;
        int w=a[j],t=b[j];
        if(w==u || t==u || w==v || t==v)continue;
        left[i*m+w]+=value; left[i*m+t]+=value;
        right[j*m+u]+=value; right[j*m+v]+=value;
      }
      row[i]=sum; diag[i]=A[i*n+i];
    }
    for(int i=0;i<n;i++)col[i]=diag[i]-col[i];
    foreach(ref var e in margins.AsSpan()){
      e.left=left[e.slot]; e.right=right[e.slot];
    }
    foreach(ref var e in pairs.AsSpan()){
      e.u=A[e.i*n+e.j]; e.v=A[e.j*n+e.i]; e.total=e.u+e.v;
    }
    foreach(ref var e in full.AsSpan()){
      e.u=A[e.i*n+e.j]; e.v=A[e.j*n+e.i];
      e.w=A[e.k*n+e.l]; e.t=A[e.l*n+e.k];
      e.h=A[e.p*n+e.q]; e.g=A[e.q*n+e.p];
      e.total=(e.u+e.v)+(e.w+e.t)+(e.h+e.g);
    }
    foreach(ref var e in partial.AsSpan()){
      e.h=A[e.p*n+e.q]; e.g=A[e.q*n+e.p];
      e.total=e.h+e.g;
      if(e.l<n){
        e.w=A[e.k*n+e.l]; e.t=A[e.l*n+e.k];
        e.total+=e.w+e.t;
      }
    }
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  public void Apply2(double[] B,double[] C){
    if(B.Length!=2*n || B.Length!=C.Length)throw new ArgumentException();
    var X=x; var Y=y; var D=d; var F=f; var S=s;
    S[n]=default;
    for(int i=0;i<n;i++){
      X[i]=B[2*i];
      Y[i]=B[2*i+1];
      D[i]=X[i]-Y[i];
      F[i]=X[i]*diag[i]-Y[i]*row[i];
      S[i]=D[i]*col[i];
    }
    foreach(ref readonly var e in full.AsSpan()){
      var z=(Y[e.i]+Y[e.j])+(Y[e.k]+Y[e.l])+(Y[e.p]+Y[e.q]);
      var A=(z+D[e.j])*e.u; var Bp=(z+D[e.i])*e.v;
      var U=(z+D[e.l])*e.w; var W=(z+D[e.k])*e.t;
      var E=(z+D[e.q])*e.h; var G=(z+D[e.p])*e.g;
      var delta=(A+Bp)+(U+W)+(E+G)-z*e.total;
      F[e.i]+=A; F[e.j]+=Bp; F[e.k]+=U; F[e.l]+=W; F[e.p]+=E; F[e.q]+=G;
      S[e.i]+=delta; S[e.j]+=delta; S[e.k]+=delta;
      S[e.l]+=delta; S[e.p]+=delta; S[e.q]+=delta;
    }
    foreach(ref readonly var e in partial.AsSpan()){
      var z=(Y[e.i]+Y[e.k])+Y[e.l]+(Y[e.p]+Y[e.q]);
      var E=(z+D[e.q])*e.h; var G=(z+D[e.p])*e.g;
      var delta=(E+G)-z*e.total;
      F[e.p]+=E; F[e.q]+=G;
      if(e.l<n){
        var U=(z+D[e.l])*e.w; var W=(z+D[e.k])*e.t;
        delta+=U+W;
        F[e.k]+=U; F[e.l]+=W;
        // Accumulate the final delta only after all active pairs are included.
        S[e.l]+=delta;
      }
      S[e.i]+=delta; S[e.k]+=delta; S[e.p]+=delta; S[e.q]+=delta;
    }
    foreach(ref readonly var e in pairs.AsSpan()){
      var A=(X[e.j]+Y[e.i])*e.u; var Bp=(X[e.i]+Y[e.j])*e.v;
      var delta=A+Bp-(Y[e.i]+Y[e.j])*e.total;
      F[e.i]+=A; F[e.j]+=Bp; S[e.i]+=delta; S[e.j]+=delta;
    }
    foreach(ref readonly var e in margins.AsSpan()){
      F[e.i]-=(Y[e.j]+Y[e.k])*e.left;
      var value=D[e.i]*e.right;
      S[e.j]-=value; S[e.k]-=value;
    }
    for(int i=0;i<n;i++){
      C[2*i]=F[i]; C[2*i+1]=F[i]-S[i];
    }
  }

  [MethodImpl(MethodImplOptions.AggressiveOptimization)]
  public void Apply8(double[] B,double[] C){
    if(B.Length!=8*n || B.Length!=C.Length)throw new ArgumentException();
    var X=x8; var Y=y8; var D=d8; var F=f8; var S=s8;
    S[n]=default;
    for(int i=0;i<n;i++){
      X[i]=Vector256.LoadUnsafe(ref B[8*i]);
      Y[i]=Vector256.LoadUnsafe(ref B[8*i+4]);
      D[i]=X[i]-Y[i];
      F[i]=X[i]*diag[i]-Y[i]*row[i];
      S[i]=D[i]*col[i];
    }
    foreach(ref readonly var e in full.AsSpan()){
      var z=(Y[e.i]+Y[e.j])+(Y[e.k]+Y[e.l])+(Y[e.p]+Y[e.q]);
      var A=(z+D[e.j])*e.u; var Bp=(z+D[e.i])*e.v;
      var U=(z+D[e.l])*e.w; var W=(z+D[e.k])*e.t;
      var E=(z+D[e.q])*e.h; var G=(z+D[e.p])*e.g;
      var delta=(A+Bp)+(U+W)+(E+G)-z*e.total;
      F[e.i]+=A; F[e.j]+=Bp; F[e.k]+=U; F[e.l]+=W; F[e.p]+=E; F[e.q]+=G;
      S[e.i]+=delta; S[e.j]+=delta; S[e.k]+=delta;
      S[e.l]+=delta; S[e.p]+=delta; S[e.q]+=delta;
    }
    foreach(ref readonly var e in partial.AsSpan()){
      var z=(Y[e.i]+Y[e.k])+Y[e.l]+(Y[e.p]+Y[e.q]);
      var E=(z+D[e.q])*e.h; var G=(z+D[e.p])*e.g;
      var delta=(E+G)-z*e.total;
      F[e.p]+=E; F[e.q]+=G;
      if(e.l<n){
        var U=(z+D[e.l])*e.w; var W=(z+D[e.k])*e.t;
        delta+=U+W;
        F[e.k]+=U; F[e.l]+=W;
        // Accumulate the final delta only after all active pairs are included.
        S[e.l]+=delta;
      }
      S[e.i]+=delta; S[e.k]+=delta; S[e.p]+=delta; S[e.q]+=delta;
    }
    foreach(ref readonly var e in pairs.AsSpan()){
      var A=(X[e.j]+Y[e.i])*e.u; var Bp=(X[e.i]+Y[e.j])*e.v;
      var delta=A+Bp-(Y[e.i]+Y[e.j])*e.total;
      F[e.i]+=A; F[e.j]+=Bp; S[e.i]+=delta; S[e.j]+=delta;
    }
    foreach(ref readonly var e in margins.AsSpan()){
      F[e.i]-=(Y[e.j]+Y[e.k])*e.left;
      var value=D[e.i]*e.right;
      S[e.j]-=value; S[e.k]-=value;
    }
    for(int i=0;i<n;i++){
      F[i].StoreUnsafe(ref C[8*i]); (F[i]-S[i]).StoreUnsafe(ref C[8*i+4]);
    }
  }
}
