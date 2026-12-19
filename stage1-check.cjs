'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {grid,kind,bands}=require('./stage1-grid.cjs');
const spec=grid();
assert.deepEqual(spec,require('./stage1-grid.json'));
const list=spec.sizes.concat(spec.rotating);
const median=x=>{
  const a=[...x].sort((a,b)=>a-b);
  return (a[(a.length-1)>>1]+a[a.length>>1])/2;
};
function score(r) {
  assert(Number.isFinite(r.err) && r.err>=0 && r.err<1e-11);
  assert(Number.isInteger(r.reps)&&r.reps>0&&r.reps<=8192&&!(r.reps&(r.reps-1)));
  assert.equal(r.ticks.length,64);
  assert(r.ticks.every(t=>Number.isSafeInteger(t)&&t>0));
  assert.equal(r.order.length,16);
  const groups=[[],[],[],[]];
  for(const [i,code] of r.order.entries()){
    assert([0,1,2,3].includes(code));
    const [a,b,c,d]=r.ticks.slice(4*i,4*i+4);
    const x=a+d,y=b+c;
    groups[code].push(code%2 ? x/y : y/x);
  }
  assert.deepEqual(groups.map(g=>g.length),[6,6,2,2]);
  return {ratio:median(groups[0].concat(groups[1])),control:median(groups[2].concat(groups[3])),
    outer:median(groups[0]),inner:median(groups[1])};
}
function check(prefix){
  let meta;
  const cases=[],fallback=[];
  for(const pass of [1,2])for(const half of [1,2]){
    const {pass:p,half:h,results,...env}=JSON.parse(fs.readFileSync(prefix+'-'+pass+'-'+half+'.json','utf8'));
    assert.equal(p,pass);assert.equal(h,half);assert.equal(results.length,118);
    assert.equal(env.library.layer,'sequential');assert.equal(env.library.threads,1);
    assert.equal(env.library.abi,'LP64');assert.match(env.library.version,/2026\.3-Product Build 20261215/);
    assert.match(env.dllSha256,/^[0-9A-F]{64}$/);
    assert(Number.isSafeInteger(env.frequency)&&env.frequency>0);
    if(meta)assert.deepEqual(env,meta);
    meta=env;
    for(const [i,r] of results.entries()){
      const j=i+118*(half-1),index=pass===1?j:235-j;
      const n=list[index],rotate=index>=200,skew=!!((index+pass-1)%2);
      assert.equal(r.n,n);assert.equal(r.rotate,rotate);
      assert.equal(r.seed,183091+n+(rotate?10000:0));
      assert.equal(r.count,rotate?Math.ceil(3145728/(n*n)):1);
      assert.deepEqual(r.phase,skew?[8,24,56]:[0,0,0]);
      if(r.status===1){
        assert(!('ticks' in r));fallback.push({n,rotate,skew});continue;
      }
      assert.equal(r.status,0);
      cases.push({n,rotate,skew,pass,err:r.err,values:8*n*r.count,...score(r)});
    }
  }
  const dimensions=[];
  for(const rotate of [false,true])for(const n of rotate?spec.rotating:spec.sizes){
    const pair=cases.filter(c=>c.n===n && c.rotate===rotate);
    if(pair.length!==2)continue;
    const a=pair.find(c=>!c.skew),s=pair.find(c=>c.skew);
    assert(a&&s);
    const d={n,rotate,kind:kind(n),aligned:a.ratio,offset:s.ratio};
    for(const k of ['ratio','control','outer','inner'])d[k]=Math.sqrt(a[k]*s[k]);
    dimensions.push(d);
  }
  return {meta,cases,dimensions,fallback};
}
const fmt=x=>+(100*(x-1)).toFixed(3);
function stats(rows,k='ratio'){
  const x=rows.map(r=>r[k]);
  if(!x.length)return null;
  const wins=x.filter(t=>t>1).length,ties=x.filter(t=>t===1).length;
  return {wins,ties,losses:x.length-wins-ties,pct:fmt(median(x))};
}
function summary(rows){
  if(!rows.length)return null;
  return {dims:rows.length,...stats(rows),both:rows.filter(r=>r.aligned>1&&r.offset>1).length,
    neither:rows.filter(r=>r.aligned<1&&r.offset<1).length,
    aligned:stats(rows,'aligned'),offset:stats(rows,'offset'),outer:stats(rows,'outer'),
    inner:stats(rows,'inner'),control:stats(rows,'control'),
    controlGap:fmt(median(rows.map(r=>Math.max(r.control,1/r.control))))};
}
if(require.main===module){
  const {meta,cases,dimensions,fallback}=check(process.argv[2]||__dirname+'/stage1-raw');
  if(process.argv.includes('--csv')){
    const keys=['n','rotate','kind','aligned','offset','ratio','outer','inner','control'];
    console.log(keys.join(','));
    for(const r of dimensions.sort((a,b)=>Number(a.rotate)-Number(b.rotate)||a.n-b.n))
      console.log(keys.map(k=>r[k]).join(','));
  }else{
    console.log(JSON.stringify({meta,fallback,cases:cases.length,timings:cases.length*64,
      values:cases.reduce((s,c)=>s+c.values,0),maxError:Math.max(...cases.map(c=>c.err))}));
    for(const rotate of [false,true]){
      const rows=dimensions.filter(r=>r.rotate===rotate);
      console.log(rotate?'rotating':'fixed',JSON.stringify(summary(rows)));
      if(!rotate){
        const pass=rows.length>0 && rows.filter(r=>r.ratio>1).length>rows.length/2 &&
          ['aligned','offset'].every(k=>median(rows.map(r=>r[k]))>1);
        console.log('Primary rule on complete dimensions',pass);
        const show=(label,g)=>console.log(label,JSON.stringify(stats(g)));
        for(const t of ['prime','oddComposite','even2','even4'])show(t,rows.filter(r=>r.kind===t));
        bands.slice(0,-1).forEach((lo,i)=>show(lo+'-'+(bands[i+1]-1),rows.filter(r=>r.n>=lo&&r.n<bands[i+1])));
        for(const p of [1,2])show('pass '+p,cases.filter(c=>!c.rotate&&c.pass===p));
      }
    }
  }
}
module.exports={score,check,stats,summary};
