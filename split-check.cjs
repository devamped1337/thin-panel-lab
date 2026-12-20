'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const input = process.argv[2] || require('node:path').join(__dirname,'split-samples.json');
const data = JSON.parse(fs.readFileSync(input,'utf8').replace(/^\uFEFF/,''));
const runs = data.runs ?? [data];
const names = ['direct4','direct6','unroll2','eight','seven','setup+seven','joint','across'];
const counts = [1,2,8];
const all = [];
let peak = 0, samples = 0;
function median(x) {
  const sorted = x.slice().sort((a,b)=>a-b);
  return (sorted[(x.length-1)>>1]+sorted[x.length>>1])/2;
}
if (data.runs) {
  assert.deepEqual(runs.map(x=>x.api),['internal Leaf8','internal Leaf8','ThinDirect8.Multiply']);
  assert.deepEqual(runs.map(x=>x.results[0].seed),[61033,75314,86427]);
}
for (const run of runs) {
  assert.deepEqual(run.methods,names);
  assert.deepEqual(run.checks,[16,32,48,80,144,272]);
  assert.equal(run.unit,'ms per batch');
  const first = run.results[0].seed;
  assert(Number.isSafeInteger(first));
  const keys = [first,first+101].flatMap(s=>[128,256,512,1008,1024].flatMap(n=>counts.map(k=>[s,n,k])));
  assert.deepEqual(run.results.map(r=>[r.seed,r.n,r.count]).sort(),keys.sort());
  for (const r of run.results) {
    const entry={count:r.count,api:run.api};
    for (const a of [r.ms,r.reps,r.med,r.err]) assert.equal(a.length,names.length);
    names.forEach((name,i)=>{
      const reps=r.reps[i], xs=r.ms[i], e=r.err[i];
      assert(Number.isInteger(reps) && reps>=1 && reps<=4096 && (reps&(reps-1))===0);
      assert.equal(xs.length,16);
      assert(xs.every(x=>Number.isFinite(x)&&x>0));
      samples+=xs.length;
      const m=median(xs);
      assert(Number.isFinite(r.med[i]) && Math.abs(r.med[i]-m)<=m*1e-12,'median mismatch');
      entry[name]=m;
      assert(Number.isFinite(e) && e>=0 && e<1e-11);
      if (i<3 || i>5) assert.equal(e,0);
      peak=Math.max(peak,e);
    });
    assert.equal(r.err[4],r.err[5]);
    all.push(entry);
  }
}
function compare(rows,a,b) {
  const v=rows.map(r=>r[a]/r[b]);
  console.log(a+'/'+b,median(v).toFixed(4),b,'wins',v.filter(x=>x>1).length+'/'+v.length);
}
console.log('Checked',samples,'timings. Peak reported relative error',peak);
for (const k of [0,...counts]) {
  const rows=k ? all.filter(r=>r.count===k) : all;
  console.log(k ? k+' panels' : 'All cases');
  for (const [a,b] of [['direct4','unroll2'],['direct6','unroll2'],['eight','seven'],['direct4','seven'],
                       ['unroll2','seven'],['unroll2','setup+seven'],['unroll2','joint'],['unroll2','across']])
    compare(rows,a,b);
  console.log('unroll2 fastest',rows.filter(r=>names.every(s=>s==='unroll2'||r[s]>r.unroll2)).length+'/'+rows.length);
}
const api=all.filter(r=>r.api==='ThinDirect8.Multiply');
if (api.length) {
  console.log('Public API only');
  compare(api,'direct4','unroll2');
  compare(api.filter(r=>r.count===1),'direct4','unroll2');
}
