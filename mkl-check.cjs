'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const sizes=[64,128,256,504,512,1000,1024,1536];
const uses=n=>n<=128?[1,8,32,128]:n<=512?[1,8,32]:[1,2,8];
const main=[],life=[];
let peak=0,samples=0;
function median(xs){
  const s=[...xs].sort((a,b)=>a-b);
  return (s[(s.length-1)>>1]+s[s.length>>1])/2;
}
const files=process.argv.length>2?process.argv.slice(2):
  ['mkl-samples.json','mkl-lifetime.json'].map(f=>path.join(__dirname,f));
for(const file of files){
  const data=JSON.parse(fs.readFileSync(file,'utf8').replace(/^\uFEFF/,''));
  for(const run of data.runs??[data]){
    assert.equal(run.library.threads,1);
    assert.equal(run.library.layer,'sequential');
    assert.equal(run.library.abi,'LP64');
    assert(run.library.version.includes('2026.3-Product Build 20261215'));
    assert.deepEqual(run.methods,['direct8','dgemm','created']);
    assert.deepEqual(run.checks,[4,12,32,68,128,260]);
    const batch=run.unit==='ms per batch';
    if(!batch)assert.equal(run.unit,'ms per product');
    const seed=run.results[0].seed;
    assert(Number.isSafeInteger(seed));
    const keys=[seed,seed+101].flatMap(s=>sizes.flatMap(n=>
      (batch?uses(n):n<256?[false]:[false,true]).map(v=>[s,n,v])));
    assert.deepEqual(run.results.map(r=>[r.seed,r.n,batch?r.uses:r.rotate]).sort(),keys.sort());
    for(const r of run.results){
      if(!batch){
        assert.equal(r.status,0,'Expected a generated kernel, check fallback status');
        assert.equal(r.count,r.rotate?Math.ceil(3145728/(r.n*r.n)):1);
        assert(Number.isFinite(r.createMs)&&r.createMs>=0);
      }
      assert(Number.isInteger(r.reps)&&r.reps>=1&&r.reps<=(batch?64:4096)&&!(r.reps&(r.reps-1)));
      for(const a of [r.ms,r.med,r.err])assert.equal(a.length,3);
      assert.equal(r.err[0],0);
      const m=r.ms.map((xs,i)=>{
        assert.equal(xs.length,batch?12:18);
        assert(xs.every(x=>Number.isFinite(x)&&x>0));
        samples+=xs.length;
        const v=median(xs);
        assert(Number.isFinite(r.med[i])&&Math.abs(r.med[i]-v)<=1e-12*v,'median mismatch');
        assert(Number.isFinite(r.err[i])&&r.err[i]>=0&&r.err[i]<1e-11);
        peak=Math.max(peak,r.err[i]);
        return v;
      });
      (batch?life:main).push({...r,med:m});
    }
  }
}
if(process.argv.length===2){
  assert.deepEqual([main.length,life.length],[84,104]);
  assert.deepEqual([...new Set(main.map(r=>r.seed))].sort(),[26783,26884,54031,54132,90864,90965]);
  assert.deepEqual([...new Set(life.map(r=>r.seed))].sort(),[45632,45733,67381,67482]);
}
console.log(samples,'timings checked. Peak relative error',peak);
function compare(rows,i,j){
  const ratios=rows.map(r=>r.med[i]/r.med[j]);
  return ratios.filter(x=>x>1).length+'/'+rows.length+' ('+median(ratios).toFixed(4)+'x)';
}
if(main.length){
  console.log('Cases, Direct8 over DGEMM, Intel JIT over Direct8');
  for(const [label,rows] of [['All',main],['Fixed',main.filter(r=>!r.rotate)],['Rotating',main.filter(r=>r.rotate)]]){
    console.log(label,compare(rows,1,0),compare(rows,0,2));
    if(label!=='All')for(const n of sizes){
      const f=rows.filter(r=>r.n===n);
      if(f.length)console.log(n,compare(f,1,0),compare(f,0,2));
    }
  }
}
if(life.length){
  console.log('Matrix size, uses, fastest counts [Direct8, DGEMM, JIT including setup]');
  for(const n of sizes)for(const k of uses(n)){
    const rows=life.filter(r=>r.n===n&&r.uses===k);
    console.log(n,k,[0,1,2].map(i=>rows.filter(r=>r.med[i]===Math.min(...r.med)).length));
  }
}
