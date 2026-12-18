'use strict';
const {performance}=require('node:perf_hooks');
const assert=require('node:assert/strict');
const {data,naive,pair,many,paired,direct,certify,trial}=require('./kernels.cjs');
const {plan,fused8,cost}=require('./plans.cjs');
function inputs(n,k,bits,seed){
  const M=data(n,bits,seed)[0], V=data(n,bits,seed+10231)[0].slice(0,n*k);
  return [M,V];
}
function verify(){
  let checks=0;
  for(const n of [8,16,24,32,64])for(const k of [2,4,8])for(const bits of [32,256,2048]){
    const [M,V]=inputs(n,k,bits,3049);
    const truth=naive(M,V,n,k);
    for(const mode of ['cached','pair','direct']){
      const f=plan(M,n,k,mode);
      assert.deepEqual(f(V),truth);checks++;
      const b=V.slice().reverse();assert.deepEqual(f(b),naive(M,b,n,k));checks++;
    }
    if(k===8){assert.deepEqual(fused8(M,V,n),truth);checks++;}
  }
  // For n = 8 check every matrix and panel basis pair for the cached plan.
  let bases=0;
  for(const k of [2,4,8])for(let i=0;i<64;i++){
    const M=Array(64).fill(0n);M[i]=1n;
    const f=plan(M,8,k);
    for(let j=0;j<8*k;j++){
      const V=Array(8*k).fill(0n);V[j]=1n;
      const truth=Array(8*k).fill(0n);
      if(j%8===i%8)truth[(j>>3)*8+(i>>3)]=1n;
      assert.deepEqual(f(V),truth);bases++;
    }
  }
  return {original:certify(),checks,bases,stress:trial(128,44)};
}
function median(a){const s=a.slice().sort((x,y)=>x-y);return (s[(s.length-1)>>1]+s[s.length>>1])/2}
let sink;
function batch(f,r){
  const start=performance.now();
  for(let i=0;i<r;i++)sink=f();
  return performance.now()-start;
}
function run(n,bits,seed,rounds){
  const [M,V]=inputs(n,8,bits,seed),truth=naive(M,V,n,8);
  const cached=plan(M,n,8),F={
    fused:()=>fused8(M,V,n),
    direct2:()=>paired(M,V,n,8,direct),
    split:()=>many(M,V,n,8,direct),
    previous:()=>many(M,V,n,8,pair),
    win:()=>plan(M,n,8,'pair')(V),
    setup:()=>plan(M,n,8),
    apply:()=>cached(V)
  };
  const errors={},samples={},repeat={};
  for(const [key,f] of Object.entries(F)){
    const y=key==='setup'?f()(V):f();
    if(bits)assert.deepEqual(y,truth);
    else{
      const e=Math.sqrt(y.reduce((a,b,i)=>a+(b-truth[i])**2,0)/truth.reduce((a,b)=>a+b*b,0));
      assert(e<1e-11);errors[key]=e;
    }
    samples[key]=[];let reps=1;
    while(batch(f,reps)<6&&reps<1024)reps*=2;
    repeat[key]=reps;
  }
  const keys=Object.keys(F);
  for(let r=0;r<rounds;r++)for(let j=0;j<keys.length;j++){
    const key=keys[(r+((r%2)?keys.length-1-j:j))%keys.length];
    samples[key].push(batch(F[key],repeat[key])/repeat[key]);
  }
  const ms=Object.fromEntries(keys.map(k=>[k,median(samples[k])]));
  return {n,bits,seed,rounds,counts:cost(n,8),errors,ms,repeat,samples};
}
const tests=verify(),cases=[];
if(process.argv.includes('--full')){
  for(const [n,b] of [[128,0],[256,0],[512,0],[64,1024],[64,2048],[64,4096],[64,8192],[128,4096]]){
    for(const seed of [31415,57641]){
      const c=run(n,b,seed,7);cases.push(c);
      console.error(n,b,seed,Object.values(c.ms).map(v=>v.toFixed(3)).join(' '));
    }
  }
}
console.log(JSON.stringify({runtime:process.version,arch:process.arch,platform:process.platform,tests,cases},null,1));
