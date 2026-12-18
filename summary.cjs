'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {cost}=require('./plans.cjs');
function read(file){return JSON.parse(fs.readFileSync(__dirname+'/'+file,'utf8').replace(/^\uFEFF/,''));}
function median(xs){
  const a=xs.slice().sort((x,y)=>x-y);
  assert(a.length && a.every(x=>Number.isFinite(x)&&x>0));
  return (a[(a.length-1)>>1]+a[a.length>>1])/2;
}
const {tests,cases}=read('node-results.json');
const {results}=read('avx-results.json');
const hosted=read('hosted-results.json');
assert.equal(hosted.samples.length,23);
assert.deepEqual(tests.original,{basis:7056,big:48});
assert.equal(tests.checks,285);assert.equal(tests.bases,7168);
assert.equal(cases.length,16);assert.equal(results.length,10);
const show=a=>console.log(a.join(' | '));
show(['Node n','bits','seed','fused','direct2','split','previous','win','setup','apply']);
for(const row of cases){
  const {n,bits,seed,ms,samples,counts}=row;
  assert.deepEqual(counts,cost(n,8));
  for(const key of Object.keys(ms)){
    assert.equal(samples[key].length,7);
    assert.equal(median(samples[key]),ms[key]);
  }
  show([n,bits,seed,...Object.values(ms).map(t=>t.toFixed(3))]);
}
show(['AVX n','seed','direct','setup','apply','setup+apply','apply/direct']);
for(const {n,seed,rel,med,ms} of results){
  assert(rel>=0&&rel<1e-11);
  for(let i=0;i<4;i++){
    assert.equal(ms[i].length,12);
    assert(Math.abs(med[i]-median(ms[i]))<1e-10);
  }
  show([n,seed,...med.map(t=>t.toFixed(5)),(med[2]/med[0]).toFixed(2)]);
}
