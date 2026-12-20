'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const files = process.argv.length>2 ? process.argv.slice(2) :
  ['blas-samples.json','blas-controls.json'].map(f=>path.join(__dirname,f));
const names = [
  ['direct8','openblas32','openblas64','wide32','wide64'],
  ['direct8','ABC','At','Bt','AtBt','Ct','AtCt','BtCt','AtBtCt'],
  ['direct8','copy32','copy64','wide32','wide64']
];
const digests=['eda834fef27c8bf45f616d7a00738db2e750c12421d15ab8a7b6fe250ab86892',
               '6547e9fb966e9773caee2755e91a8bf4d6f3a2f0eebf9646b0158f8675ea4ab5'];
const groups=[[],[],[]], sizes=[64,128,256,504,512,1000,1024,1536];
let samples=0, peak=0;
function median(xs) {
  const a=[...xs].sort((x,y)=>x-y);
  return (a[(a.length-1)>>1]+a[a.length>>1])/2;
}
for (const file of files){
  const data=JSON.parse(fs.readFileSync(file,'utf8').replace(/^\uFEFF/,''));
  for(const run of data.runs ?? [data]){
    const mode=names.findIndex(a=>a[1]===run.methods[1]);
    assert(mode>=0);
    assert.deepEqual(run.methods,names[mode]);
    assert.equal(run.unit,'ms per batch');
    assert.deepEqual(run.checks,[4,12,32,68,128,260]);
    assert.deepEqual(run.libraries.map(l=>l.hash),digests);
    for (const [i,l] of run.libraries.entries()){
      assert.equal(l.threads,1);
      assert.equal(l.ilp64,i===1);
      assert(l.config.startsWith('OpenBLAS '));
    }
    const first=run.results[0].seed;
    assert(Number.isSafeInteger(first));
    const counts=[[1,2,8],[undefined],[2,4,8]][mode];
    const keys=[first,first+101].flatMap(s=>sizes.flatMap(n=>counts.map(c=>[s,n,c])));
    assert.deepEqual(run.results.map(r=>[r.seed,r.n,r.count]).sort(),keys.sort());
    for(const r of run.results){
      const len=mode===1?9:r.count===1?3:5;
      const rounds=len===5?20:18;
      assert(Number.isInteger(r.reps)&&r.reps>=1&&r.reps<=4096&&(r.reps&(r.reps-1))===0);
      for(const xs of [r.ms,r.med,r.err])assert.equal(xs.length,len);
      assert.equal(r.err[0],0);
      const m=r.ms.map((xs,i)=>{
        assert.equal(xs.length,rounds);
        assert(xs.every(x=>Number.isFinite(x)&&x>0));
        const v=median(xs);
        assert(Number.isFinite(r.med[i]) && Math.abs(v-r.med[i])<=1e-12*v,'median mismatch');
        assert(Number.isFinite(r.err[i]) && r.err[i]>=0 && r.err[i]<1e-11);
        peak=Math.max(peak,r.err[i]);
        samples+=xs.length;
        return v;
      });
      groups[mode].push({...r,med:m});
    }
  }
}
if(process.argv.length===2){
  assert.deepEqual(groups.map(g=>g.length),[144,16,96]);
  assert.deepEqual(groups.map(g=>[...new Set(g.map(r=>r.seed))].sort()),
    [[26783,26884,54031,54132,90864,90965],[72337,72438],[45632,45733,67381,67482]]);
}
console.log('Timings checked',samples,'peak reported relative error',peak);
function report(label,rows,indices){
  const ratios=rows.map(r=>Math.min(...indices.map(i=>r.med[i]))/r.med[0]);
  console.log(label,'Direct8 wins',ratios.filter(x=>x>1).length+'/'+rows.length,
              'median BLAS/Direct8',median(ratios).toFixed(4),
              'median Direct8/BLAS',median(ratios.map(x=>1/x)).toFixed(4));
}
const [main,layout,copy]=groups;
if(main.length){
  report('Separate calls LP64',main,[1]);
  report('Separate calls ILP64',main,[2]);
  report('Separate calls faster build',main,[1,2]);
  for(const k of [1,2,8]){
    const rows=main.filter(r=>r.count===k);
    report(k+' panels separately',rows,[1,2]);
    if(k>1)report(k+' panels prejoined',rows,[3,4]);
  }
}
if(layout.length)report('Best of 8 layouts',layout,[1,2,3,4,5,6,7,8]);
if(copy.length)for (const k of [2,4,8]){
  const rows=copy.filter(r=>r.count===k);
  report(k+' panels prejoined in conversion run',rows,[3,4]);
  report(k+' panels with copies',rows,[1,2]);
}
