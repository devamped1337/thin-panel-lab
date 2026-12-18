'use strict';
// Matrices are row major. V and output each store two consecutive columns.
// Use even n >= 2. Inputs are either all JS Number or all BigInt.
function make(n,z){return z===0n?Array(n).fill(0n):new Float64Array(n)}
function direct(M,V,n){
  const z=typeof M[0]==="bigint"?0n:0, out=make(2*n,z);
  for(let i=0,k=0;i<n;i++){
    let a=z,b=z;
    for(let j=0;j<n;j++,k++){
      const m=M[k]; a+=m*V[j]; b+=m*V[n+j];
    }
    out[i]=a; out[n+i]=b;
  }
  return out;
}
function blocks(M,V,n,shared){
  const s=n/2,z=typeof M[0]==="bigint"?0n:0,out=make(2*n,z);
  for(let k=0;k<n;k+=s){
    const pc=make(s,z),qc=make(s,z),rc=make(s,z);
    const ac=make(s,z),bc=make(s,z),cc=shared?null:make(s,z);
    for(let i=0;i<s;i++){
      let p=z,q=z,r=z,a=z,b=z,c=z;
      const v=V[n+s+i],u=V[s+i];
      for(let j=0;j<s;j++){
        const A=M[(k+i)*n+j],B=M[(k+j)*n+s+i],C=A+B;
        const P=A*(V[j]+v),Q=B*(V[n+j]+u),R=C*(V[n+j]+v);
        a+=A; b+=B; ac[j]+=A; bc[j]+=B;
        if(!shared){c+=C; cc[j]+=C}
        p+=P; q+=Q; r+=R; pc[j]+=P; qc[j]+=Q; rc[j]+=R;
      }
      const av=a*v;
      out[k+i]=p-av;
      out[n+k+i]=shared?r-q-av+b*(u-v):(r-c*v)-(q-b*u);
    }
    for(let j=0;j<s;j++){
      const x=V[j],y=V[n+j],by=bc[j]*y;
      out[k+j]+=qc[j]-by;
      out[n+k+j]+=shared?rc[j]-pc[j]-by+ac[j]*(x-y)
                          :(rc[j]-cc[j]*y)-(pc[j]-ac[j]*x);
    }
  }
  return out;
}
function pair(M,V,n){
  const z=typeof M[0]==="bigint"?0n:0;
  const out=make(2*n,z),rows=make(n,z),cols=make(n,z);
  for(let i=0;i<n;i++){
    const a=M[i*n+i],x=V[i],y=V[n+i],d=a*(x+y);
    let r=rows[i]+a,c=cols[i]+a,u=out[i]+d,w=out[n+i]+d;
    for(let j=i+1;j<n;j++){
      const A=M[i*n+j],B=M[j*n+i],v=V[n+j];
      const p=A*(V[j]+y),q=B*(x+v),t=(A-B)*(v-y);
      u+=p; w+=q+t; out[j]+=q; out[n+j]+=p+t;
      r+=A; c+=B; rows[j]+=B; cols[j]+=A;
    }
    const b=r*y;
    out[i]=u-b; out[n+i]=w+b-c*(x+y);
  }
  return out;
}
const methods={direct,literal:(M,V,n)=>blocks(M,V,n,false),
 shared:(M,V,n)=>blocks(M,V,n,true),pair};
// For finite, non-extreme Number inputs. Balance the column magnitudes.
function balance(M,V,n){
  let a=0,b=0;
  for(let i=0;i<n;i++){
    a=Math.max(a,Math.abs(V[i]));b=Math.max(b,Math.abs(V[n+i]));
  }
  if(!a||!b)return direct(M,V,n);
  const shift=Math.floor(Math.log2(b))-Math.floor(Math.log2(a));
  if(Math.abs(shift)>900)return direct(M,V,n);
  const f=2**shift, W=V.slice();
  for(let i=0;i<n;i++)W[i]*=f;
  const out=pair(M,W,n);
  for(let i=0;i<n;i++)out[i]/=f;
  return out;
}
function data(n,bits,seed){
  let st=seed|0;
  function rand(){st^=st<<13; st^=st>>>17; st^=st<<5;return st>>>0}
  function value(){
    if(!bits) return rand()/2147483648-1;
    let v=0n;
    for(let k=0;k<bits;k+=32) v=(v<<32n)|BigInt(rand());
    v|=1n<<BigInt(bits-1);
    return rand()%2?v:-v;
  }
  const gen=k=>bits?Array.from({length:k},value):Float64Array.from({length:k},value);
  return [gen(n*n),gen(2*n),n];
}
function check(args){
  const truth=direct(...args);
  for(const [key,fn] of Object.entries(methods)){
    let res=fn(...args);
    if(res.some((x,i)=>x!==truth[i])) throw Error("Mismatch: "+key+" n="+args[2]);
  }
}
function certify(){
  let basis=0, big=0;
  for(const n of [2,4,6,8,10,12]){
    const M=Array(n*n).fill(0n),V=Array(2*n).fill(0n);
    for(let i=0;i<M.length;i++){
      M[i]=1n;
      for(let j=0;j<V.length;j++){
        V[j]=1n;check([M,V,n]);basis++;V[j]=0n;
      }
      M[i]=0n;
    }
  }
  for(const n of [2,4,8,16,32,64])for(const bits of [32,256,1024,2048])
    for(let seed=1;seed<=2;seed++){check(data(n,bits,seed));big++}
  return {basis,big};
}
function trial(n,shift){
  // Construct dyadic inputs whose scaled numerators are exactly representable.
  let [M,V]=data(n,0,375);
  M=M.map(x=>Math.floor(1024*x));V=V.map(x=>Math.floor(1024*x));
  const exact=direct(Array.from(M,BigInt),Array.from(V,BigInt),n);
  for(let i=0;i<n;i++) V[i]*=2**shift;
  const errors={};
  for(let [key,fn] of Object.entries({...methods,balance})){
    let res=fn(M,V,n);
    errors[key]=[0,1].map(k=>{
      let err=0,norm=0;
      for(let i=k*n;i<(k+1)*n;i++){
        let t=Number(exact[i])*(k?1:2**shift);
        norm+=t*t;err+=(t-res[i])**2;
      }
      return Math.sqrt(err/norm);
    });
  }
  return errors;
}
function bench(n,bits,seed=98765,rounds=8){
  const args=data(n,bits,seed), keys=Object.keys(methods);
  if(bits)check(args);
  const truth=direct(...args);
  const err=keys.map(k=>{
    if(bits)return 0;
    let e=0,t=0;
    methods[k](...args).forEach((v,i)=>{e+=(v-truth[i])**2;t+=truth[i]**2});
    return Math.sqrt(e/t);
  });
  let guard;
  function time(k,num){
    const f=methods[k],start=Date.now();
    for(let i=0;i<num;i++)guard=f(...args)[i%n];
    return Date.now()-start;
  }
  const reps=keys.map(k=>{
    let m=1;while(m<4096 && time(k,m)<9)m*=2;
    return m;
  });
  let samples=keys.map(()=>[]);
  for(let j=0;j<rounds;j++)for(let k=0;k<4;k++){
    const i=((j%4)+(j%8<4?k:3-k))%4;
    samples[i].push(time(keys[i],reps[i])/reps[i]);
  }
  function median(a){
    const b=a.slice().sort((x,y)=>x-y);
    return (b[(b.length-1)>>1]+b[b.length>>1])/2;
  }
  const ms=samples.map(median);
  if(guard===undefined)throw Error("empty");
  return {n,bits,seed,keys,err,reps,ms,ratio:ms.map(t=>ms[0]/t),samples};
}
// Recursive Strassen split to width two, with a selectable leaf kernel.
// M row major, V and output column major. n even, k divides n, k a power of two.
function many(M,V,n,k,leaf){
  if(k===2)return leaf(M,V,n);
  const m=n/2,h=k/2,z=typeof M[0]==="bigint"?0n:0;
  function block(D,ld,r,c,w){
    const a=make(w*m,z);
    for(let i=0;i<w;i++)for(let j=0;j<m;j++)a[i*m+j]=D[(r+i)*ld+c+j];
    return a;
  }
  function add(a,b){const t=make(a.length,z);for(let i=0;i<a.length;i++)t[i]=a[i]+b[i];return t}
  function sub(a,b){const t=make(a.length,z);for(let i=0;i<a.length;i++)t[i]=a[i]-b[i];return t}
  const a=block(M,n,0,0,m),b=block(M,n,0,m,m),c=block(M,n,m,0,m),d=block(M,n,m,m,m);
  const e=block(V,n,0,0,h),f=block(V,n,h,0,h),g=block(V,n,0,m,h),l=block(V,n,h,m,h);
  const go=(L,R)=>many(L,R,m,h,leaf);
  const p=go(add(a,d),add(e,l)),q=go(add(c,d),e),r=go(a,sub(f,l)),
    s=go(d,sub(g,e)),t=go(add(a,b),l),u=go(sub(c,a),add(e,f)),v=go(sub(b,d),add(g,l));
  const out=make(k*n,z);
  for(let i=0;i<h;i++)for(let j=0;j<m;j++){
    const x=i*m+j,y=i*n+j;
    out[y]=p[x]+s[x]-t[x]+v[x];out[y+m]=q[x]+s[x];
    out[y+h*n]=r[x]+t[x];out[y+h*n+m]=p[x]-q[x]+r[x]+u[x];
  }
  return out;
}
function paired(M,V,n,k,op=pair){
  const out=make(n*k,typeof M[0]==="bigint"?0n:0);
  for(let col=0;col<k;col+=2){
    const t=op(M,V.slice(n*col,n*(col+2)),n);
    for(let i=0;i<2*n;i++)out[n*col+i]=t[i];
  }
  return out;
}
function naive(M,V,n,k){
  const z=typeof M[0]==="bigint"?0n:0,out=make(n*k,z);
  for(let i=0;i<n;i++)for(let j=0;j<k;j++){
    let s=z;for(let t=0;t<n;t++)s+=M[n*i+t]*V[j*n+t];
    out[j*n+i]=s;
  }
  return out;
}
function wide(n,k,bits,seed=78531,rounds=8){
  const m=data(n,bits,seed)[0],v=data(n,bits,seed+1)[0].slice(0,k*n);
  const fs=[()=>paired(m,v,n,k,direct),()=>paired(m,v,n,k),
      ()=>many(m,v,n,k,direct),()=>many(m,v,n,k,pair)];
  const truth=naive(m,v,n,k), times=fs.map(()=>[]),err=[];
  for(const f of fs){
    const t=f();
    if(bits&&t.some((x,i)=>x!==truth[i]))throw Error("wide");
    err.push(bits?0:Math.sqrt(t.reduce((e,x,i)=>e+(x-truth[i])**2,0)/truth.reduce((s,x)=>s+x*x,0)));
  }
  let guard;
  for(let j=0;j<rounds;j++)for(let a=0;a<4;a++){
    const i=(j+(j%8<4?a:3-a))%4,start=Date.now();
    guard=fs[i]()[j%n];times[i].push(Date.now()-start);
  }
  if(guard===undefined)throw Error("empty");
  const ms=times.map(ts=>{const s=ts.slice().sort((a,b)=>a-b);return (s[rounds/2-1]+s[rounds/2])/2});
  return {n,k,bits,seed,ms,err,times};
}

module.exports={make,direct,blocks,pair,methods,balance,data,certify,trial,many,paired,naive,wide,bench};
