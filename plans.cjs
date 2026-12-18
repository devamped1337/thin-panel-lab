'use strict';
const {make,direct,pair}=require('./kernels.cjs');
// A matrix-only plan for repeated right panels. Inputs must remain immutable.
function pairPlan(M,n){
  const z=typeof M[0]==='bigint'?0n:0;
  const row=make(n,z),col=make(n,z),skew=make(n*(n-1)/2,z);
  for(let i=0,t=0;i<n;i++){
    for(let j=0;j<n;j++){
      const a=M[i*n+j]; row[i]+=a;col[j]+=a;
      if(j>i)skew[t++]=a-M[j*n+i];
    }
  }
  return function apply(V){
    const o=make(2*n,z);
    for(let i=0,t=0;i<n;i++){
      const x=V[i],y=V[n+i],s=x+y,d=M[i*n+i]*s;
      let u=o[i]+d,w=o[n+i]+d;
      for(let j=i+1;j<n;j++){
        const v=V[n+j],p=M[i*n+j]*(V[j]+y),q=M[j*n+i]*(x+v);
        const r=skew[t++]*(v-y);
        u+=p; w+=q+r; o[j]+=q; o[n+j]+=p+r;
      }
      const b=row[i]*y;
      o[i]=u-b; o[n+i]=w+b-col[i]*s;
    }
    return o;
  }
}
// Strassen-Winograd: four left sums, four right sums, seven output sums.
function plan(M,n,k,mode='cached'){
  if(n<k||k<2||(k&(k-1))||n%k||M.length!==n*n)throw Error('need n divisible by k, k a power of two >=2');
  if(k===2){
    if(mode==='cached')return pairPlan(M,n);
    const leaf=mode==='pair'?pair:direct;
    return v=>leaf(M,v,n);
  }
  const m=n/2,h=k/2,z=typeof M[0]==='bigint'?0n:0;
  function subblock(D,r,c,w){
    const a=make(w*m,z);
    for(let i=0;i<w;i++)for(let j=0;j<m;j++)a[i*m+j]=D[(r+i)*n+c+j];
    return a;
  }
  function add(a,b){const t=make(a.length,z);for(let i=0;i<a.length;i++)t[i]=a[i]+b[i];return t}
  function sub(a,b){const t=make(a.length,z);for(let i=0;i<a.length;i++)t[i]=a[i]-b[i];return t}
  const a=subblock(M,0,0,m),b=subblock(M,0,m,m),c=subblock(M,m,0,m),d=subblock(M,m,m,m);
  const s1=add(c,d),s2=sub(s1,a),s3=sub(a,c),s4=sub(b,s2);
  const [P,Q,R,S,T,U,W]=[a,b,s4,d,s1,s2,s3].map(x=>plan(x,m,h,mode));
  return function apply(V){
    const e=subblock(V,0,0,h),f=subblock(V,h,0,h),g=subblock(V,0,m,h),l=subblock(V,h,m,h);
    const t1=sub(f,e),t2=sub(l,t1),t3=sub(l,f),t4=sub(t2,g);
    const p=P(e),q=Q(g),r=R(l),s=S(t4),t=T(t1),u=U(t2),v=W(t3);
    const o=make(n*k,z);
    for(let i=0;i<h;i++)for(let j=0;j<m;j++){
      const x=i*m+j,y=i*n+j;
      const u2=p[x]+u[x],u3=u2+v[x],u4=u2+t[x];
      o[y]=p[x]+q[x];o[y+h*n]=u4+r[x];o[y+m]=u3-s[x];o[y+h*n+m]=u3+t[x];
    }
    return o;
  }
}
// Full-width baseline. Load each scalar from M once per row.
function fused8(M,V,n){
  const z=typeof M[0]==='bigint'?0n:0,o=make(n*8,z);
  for(let i=0,s=0;i<n;i++){
    let a=z,b=z,c=z,d=z,e=z,f=z,g=z,h=z;
    for(let j=0;j<n;j++,s++){
      const m=M[s];
      a+=m*V[j];b+=m*V[j+n];c+=m*V[j+2*n];d+=m*V[j+3*n];
      e+=m*V[j+4*n];f+=m*V[j+5*n];g+=m*V[j+6*n];h+=m*V[j+7*n];
    }
    o[i]=a;o[i+n]=b;o[i+2*n]=c;o[i+3*n]=d;
    o[i+4*n]=e;o[i+5*n]=f;o[i+6*n]=g;o[i+7*n]=h;
  }
  return o;
}
function cost(n,k){
  if(k===2)return {mul:1.5*n*(n+1),old:7*n*n+2*n,win:7*n*n+2*n,setup:2*n*n+n*(n-1)/2,apply:4.5*n*n+1.5*n};
  const m=n/2,h=k/2,c=cost(m,h);
  return {mul:7*c.mul,old:7*c.old+5*m*m+13*m*h,win:7*c.win+4*m*m+11*m*h,
    setup:7*c.setup+4*m*m,apply:7*c.apply+11*m*h};
}
module.exports={pairPlan,plan,fused8,cost};
