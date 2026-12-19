'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {check,passes,root,widths}=require('./stage2-check.cjs');
const {score}=require('./stage1-check.cjs');

// Two different order effects. Total B/A times are 2 and 3.
const order=[0,1,2,3,0,1,0,1,3,2,1,0,1,0,1,0];
const ticks=order.flatMap(i=>[[1,2,2,1],[3,1,1,3],[1,1,1,1],[2,2,2,2]][i]);
const example={ticks,order,reps:4,err:0};
assert.deepEqual(score(example),{ratio:2.5,control:1,outer:2,inner:3});
for(const change of [
  r=>r.ticks.pop(),r=>r.ticks[4]=0,r=>r.order[1]=0,r=>r.order[2]=4,
  r=>r.err=1e-11,r=>r.reps=3
]){
  const bad=structuredClone(example);
  change(bad);
  assert.throws(()=>score(bad),{code:'ERR_ASSERTION'});
}

const row={ratio:1.1,aligned:1.1,offset:1.1,baseline:'jit',rotate:false};
const group=Array(101).fill(row);
assert(passes(group));
assert(!passes(group.slice(1)));
for(const edit of [{baseline:'dgemm'},{rotate:true},{aligned:1},{offset:0.9}])
  assert(!passes(group.map(r=>({...r,...edit}))));
const read=f=>JSON.parse(fs.readFileSync(f,'utf8'));
const altered=change=>f=>{
  const doc=read(f);
  if(doc.pass===1&&doc.half===1)change(doc.results[0]);
  return doc;
};
for(const change of [
  r=>r.seed++,r=>r.w=8,r=>r.phase[1]=16,r=>r.count++,r=>r.status=2,r=>r.n++
])assert.throws(()=>check(4,root,altered(change)),{code:'ERR_ASSERTION'});
const split=check(4,root,altered(r=>r.status=1-r.status));
assert.equal(split.mixed.length,1);
assert.equal(split.dimensions.length,235);
let meta,total=0;
for(const w of widths){
  const run=check(w);
  if(meta)assert.deepEqual(meta,run.meta);
  meta=run.meta;
  assert.equal(run.cases.length,472);
  assert.equal(run.dimensions.length+run.mixed.length,236);
  total+=run.cases.reduce((s,c)=>s+c.values,0);
}
assert.equal(total,37186816);
console.log('Stage 2 scoring, coverage, rejection and fallback tests passed.');
