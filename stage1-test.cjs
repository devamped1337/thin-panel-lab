'use strict';
const assert=require('node:assert/strict');
const {score,check}=require('./stage1-check.cjs');
const {grid,kind}=require('./stage1-grid.cjs');
const {sizes,rotating}=grid();
assert.equal(new Set(sizes).size,200);
assert.equal(new Set(rotating).size,36);
assert(rotating.every(n=>sizes.includes(n)));
for(const type of ['prime','even2','even4','oddComposite'])
  assert.equal(sizes.filter(n=>kind(n)===type).length,50);

// Two deliberately different order effects. Total B/A times are 2 and 3.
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
const archive=check(__dirname+'/stage1-raw');
assert.equal(archive.fallback.length,0);
assert.equal(archive.cases.length,472);
assert.equal(archive.dimensions.length,236);
console.log('Grid, order reversal, null comparison, six rejection tests and archive coverage passed.');
