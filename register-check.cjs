'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const data = JSON.parse(fs.readFileSync(process.argv[2] || path.join(__dirname,'register-samples.json'),'utf8').replace(/^\uFEFF/,''));
const runs = data.runs ?? [data];
const reg = ['direct4','direct6','packed2','packedRows2','t16','rows2t16','rows2t32','rows2t64'];
const shared = ['direct4','packed2','packedRows2','packed3','ordinary2','ordinary3','total2','total3'];
const groups = [[],[]], stress = [];
let timings = 0;
function median(a) {
  const x = [...a].sort((p,q)=>p-q);
  return (x[(x.length-1)>>1]+x[x.length>>1])/2;
}
function errors(a) {
  assert.equal(a.length,2);
  assert(a.every(e=>Number.isFinite(e) && e>=0));
}
if (data.runs) assert.equal(runs.length,4);
const seen = new Set();
for (const [index,run] of runs.entries()) {
  const kind = Number('scale' in run);
  const names = kind ? shared : reg;
  if (data.runs) assert.equal(kind,index>>1);
  assert.deepEqual(run.methods,names);
  assert.equal(run.unit,'ms');
  const seed = run.results[0].seed;
  assert(Number.isSafeInteger(seed));
  const seeds = [seed,seed+101];
  for (const s of seeds) {
    assert(!seen.has(s));
    seen.add(s);
  }
  function coverage(rows,keys,expected){
    const actual=rows.map(r=>keys.map(k=>r[k]));
    assert.deepEqual(actual.sort(),expected.sort());
  }
  coverage(run.results,['seed','n'],seeds.flatMap(s=>[128,256,504,512,1000,1024].map(n=>[s,n])));
  for (const row of run.results) {
    for (const a of [row.ms,row.med,row.reps]) assert.equal(a.length,names.length);
    const entry = {n:row.n,seed:row.seed};
    names.forEach((name,i)=>{
      const a=row.ms[i], k=row.reps[i];
      assert(Number.isInteger(k) && k>0 && k<=8192 && (k&(k-1))===0);
      assert.equal(a.length,16);
      assert(a.every(t=>Number.isFinite(t) && t>0));
      timings+=a.length;
      entry[name]=median(a);
      assert(Number.isFinite(row.med[i]) && Math.abs(entry[name]-row.med[i])<=1e-12*entry[name], 'median mismatch');
    });
    if (kind) {
      errors(row.ordinary);errors(row.total);
      entry.error=Math.max(...row.total);
      assert(Math.max(...row.ordinary,entry.error)<=1e-11);
    }
    groups[kind].push(entry);
  }
  if (kind) {
    coverage(run.scale,['seed','n','exponent'],seeds.flatMap(s=>[4,12,68,128,516].flatMap(n=>[-44,-32,0,32,44].map(e=>[s,n,e]))));
    for (const ex of run.scale) {
      for (const a of [ex.ordinary,ex.total,ex.balanced]) errors(a);
      assert.deepEqual(ex.balanced,[0,0]);
      if (!ex.exponent) assert.equal(Math.max(...ex.ordinary,...ex.total),0);
      stress.push(ex);
    }
  } else assert.deepEqual(run.checks,[4,8,12,16,20,28,36,60,68,132,516,1028]);
}
console.log('Verified timings',timings);
function compare(rows,a,b){
  const ratios=rows.map(r=>r[a]/r[b]);
  const large=rows.filter(r=>r.n===1024).map(r=>(r[a]/r[b]).toFixed(3));
  console.log(a+'/'+b, 'median',median(ratios).toFixed(4), b,'wins',ratios.filter(x=>x>1).length+'/'+rows.length,'n=1024',large.join(' '));
}
if (groups[0].length) {
  for (const [a,b] of [['direct4','direct6'],['packed2','packedRows2'],['t16','rows2t16'],['t16','rows2t32'],['t16','rows2t64']])
    compare(groups[0],a,b);
}
if (groups[1].length) {
  for (const [a,b] of [['packed2','total2'],['ordinary2','total2'],['ordinary3','total3'],['total2','total3'],['total2','direct4']])
    compare(groups[1],a,b);
  console.log('Peak total2 error on balanced random inputs',Math.max(...groups[1].map(x=>x.error)));
  console.log('Integer cases',stress.length);
  for (const k of ['ordinary','total','balanced']) console.log('Peak group error',k,Math.max(...stress.flatMap(x=>x[k])));
}
