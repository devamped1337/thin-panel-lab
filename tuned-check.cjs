'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const read=file=>JSON.parse(fs.readFileSync(file,'utf8').replace(/^\uFEFF/,''));
const stored=file=>read(path.join(__dirname,file));
const shapes=[64,128,256,504,512,1000,1024,1536];
const training=[1327,1428,1529,1630];
const plans=stored('plans8.json');
const train=stored('tuning8.json');
const names=[4,5,6].flatMap(r=>[2,4,8].map(u=>'R'+r+'U'+u)).concat(['R4U4A','R5U4A','R6U4A']);
const median=xs=>{
  const a=xs.slice().sort((a,b)=>a-b);
  return (a[(a.length-1)>>1]+a[a.length>>1])/2;
};
let total=0;
function measure(row,len,rounds){
  assert(Number.isInteger(row.reps)&&row.reps>0&&row.reps<=4096&&!(row.reps&(row.reps-1)));
  assert.equal(row.ms.length,len);
  return row.ms.map(xs=>{
    assert.equal(xs.length,rounds);
    assert(xs.every(x=>Number.isFinite(x)&&x>0));
    total+=xs.length;
    return median(xs);
  });
}
assert.equal(train.unit,'ms per product');
assert.deepEqual(train.methods,names);
assert.equal(train.results.length,32);
assert.deepEqual(Object.keys(plans).map(Number),shapes);
for(const n of shapes){
  const cases=train.results.filter(row=>row.n===n);
  assert.deepEqual(cases.map(x=>x.seed).sort(),training);
  const vectors=cases.map(r=>{
    const v=measure(r,12,12),centre=median(v);
    return v.map(x=>x/centre);
  });
  const scores=names.map((_,j)=>median(vectors.map(v=>v[j])));
  assert.equal(plans[n],names[scores.indexOf(Math.min(...scores))],'plan mismatch');
}
console.log('Verified all eight schedules from',total,'training timings');
total=0;
const sets=[[],[]],seeds=new Set();
const files=process.argv.length>2?process.argv.slice(2):['tuned-samples.json','stride-samples.json'].map(f=>path.join(__dirname,f));
for(const file of files){
  const data=read(file);
  for(const run of data.runs??[data]){
    const stride=Number(run.methods[1]==='sixRows');
    assert.deepEqual(run.methods,['direct8',stride?'sixRows':'dgemm','intelJit','uniform','tuned']);
    assert.deepEqual(run.plans,plans);
    assert.equal(run.unit,'ms per product');
    assert.equal(run.library.threads,1);
    assert.equal(run.library.layer,'sequential');
    assert.equal(run.library.abi,'LP64');
    assert(run.library.version.includes('2026.3-Product Build 20261215'));
    assert.deepEqual(run.checks,[4,12,68,128,260,512,1000,1024,1536,504,256,64]);
    const s=run.results[0].seed;
    assert(Number.isSafeInteger(s));
    for(const seed of [s,s+101]){
      assert(!training.includes(seed)&&!seeds.has(seed),'seed reuse');
      seeds.add(seed);
    }
    const keys=[s,s+101].flatMap(seed=>shapes.flatMap(n=>(n<256?[false]:[false,true]).map(r=>[seed,n,r])));
    assert.deepEqual(run.results.map(x=>[x.seed,x.n,x.rotate]).sort(),keys.sort());
    for(const r of run.results){
      assert.equal(r.status,0);
      assert.equal(r.count,r.rotate?Math.ceil(3145728/(r.n*r.n)):1);
      assert.equal(r.err.length,5);
      assert.equal(r.med.length,5);
      const med=measure(r,5,20);
      for(const [i,v] of med.entries()){
        assert(Number.isFinite(r.med[i])&&Math.abs(v-r.med[i])<=1e-12*v,'median mismatch');
        assert(Number.isFinite(r.err[i])&&r.err[i]>=0&&r.err[i]<1e-11);
        if(i===0||i>=3||(stride&&i===1))assert.equal(r.err[i],0);
      }
      sets[stride].push({...r,med});
    }
  }
}
if(process.argv.length===2)assert.deepEqual(sets.map(a=>a.length),[84,56]);
console.log('Verified',total,'held-out timings');
function pair(rows,base,test){
  const ratios=rows.map(x=>x.med[base]/x.med[test]);
  return ratios.filter(x=>x>1).length+'/'+rows.length+' ('+median(ratios).toFixed(4)+'x)';
}
for(const [stride,rows] of sets.entries()){
  if(!rows.length)continue;
  const test=stride?1:4;
  console.log(stride?'SixRows':'Tuned8','wins and median speedup against each baseline');
  const labels=['Direct8',stride?'SixRows':'DGEMM','Intel JIT','Uniform','Tuned8'];
  for(const [label,f] of [['All',rows],['Fixed',rows.filter(x=>!x.rotate)],['Rotating',rows.filter(x=>x.rotate)]]){
    console.log(label,labels.map((name,i)=>i===test?'':name+' '+pair(f,i,test)).join(' '));
  }
  if(!stride){
    console.log('Schedule differs from uniform',pair(rows.filter(r=>plans[r.n]!=='R6U4'),3,4));
    console.log('Intel JIT over Direct8',pair(rows,0,2),'Intel JIT over Tuned8',pair(rows,4,2));
    for(const n of shapes)console.log(n,plans[n],pair(rows.filter(r=>r.n===n),2,4));
  }
}
