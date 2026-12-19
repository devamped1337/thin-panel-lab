'use strict';
// node layout-check.cjs [layout-local.json]
const assert=require('node:assert/strict');
const raw=JSON.parse(require('node:fs').readFileSync(process.argv[2]||__dirname+'/layout-samples.json','utf8'));
const runs=raw.runs||[raw];
const median=values=>{
  const s=values.slice().sort((a,b)=>a-b);
  return (s[(s.length-1)>>1]+s[s.length>>1])/2;
};
const rows=[],controls=[];
function check(row,methods,rounds){
  assert.equal(row.med.length,methods);assert.equal(row.ms.length,methods);
  for(let i=0;i<methods;i++){
    assert(Number.isInteger(row.reps[i]) && row.reps[i]>=1);
    assert.equal(row.ms[i].length,rounds);
    assert(row.ms[i].every(t=>Number.isFinite(t)&&t>0));
    assert(Math.abs(median(row.ms[i])-row.med[i])<1e-10);
  }
}
for(const run of runs){
  assert.equal(run.unit,'ms');
  assert.deepEqual(run.methods,['direct','direct4','pair','packed2','packed3','setup','setup2','setup3']);
  assert.equal(run.results.length,14);
  const cases=new Set();
  for(const r of run.results){
    check(r,8,16);
    assert.equal(r.rel.length,5);assert.equal(r.rel2.length,5);
    assert([...r.rel,...r.rel2].every(x=>x>=0&&x<1e-11));
    cases.add(r.n+'/'+r.seed);
    rows.push(r);
  }
  for(const seed of [31415,57641])for(const n of [64,128,256,504,512,1000,1024])
    assert(cases.has(n+'/'+seed));
  for(const c of run.controls||[]){
    assert.deepEqual(c.pads,[0,1,8,24]);check(c,4,12);controls.push(c);
  }
}
assert.equal(controls.length,6);
const count=fn=>rows.filter(r=>fn(r.med)).length;
console.log('Comparisons',rows.length);
console.log('Four-row wins over original direct',count(m=>m[1]<m[0]));
console.log('Median direct / direct4',median(rows.map(r=>r.med[0]/r.med[1])));
console.log('Packed2, packed3 wins over pair',count(m=>m[3]<m[2]),count(m=>m[4]<m[2]));
console.log('Faster packed variant beats faster direct',count(m=>Math.min(m[3],m[4])<Math.min(m[0],m[1])));
console.log('Largest relative error',Math.max(...rows.flatMap(r=>[...r.rel,...r.rel2])));
console.log('n seed direct direct4 pair packed2 packed3 setup setup2 setup3 (ms)');
for(const r of rows)console.log(r.n,r.seed,...r.med.map(x=>x.toFixed(5)));
console.log('n seed pad0 pad1 pad8 pad24 (ms) pad24/pad0');
for(const r of controls)console.log(r.n,r.seed,...r.med.map(x=>x.toFixed(5)),(r.med[3]/r.med[0]).toFixed(3));
