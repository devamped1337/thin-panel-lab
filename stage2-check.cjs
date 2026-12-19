'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {score,stats,summary}=require('./stage1-check.cjs');
const {grid,kind,bands}=require('./stage1-grid.cjs');
const spec=grid();
assert.deepEqual(spec,require('./stage1-grid.json'));
const list=spec.sizes.concat(spec.rotating);
const widths=[4,12,16,32];
const root=__dirname+'/stage2-raw';
const median=x=>{
  const a=[...x].sort((a,b)=>a-b);
  return (a[(a.length-1)>>1]+a[a.length>>1])/2;
};

function check(w,prefix=root,read=name=>JSON.parse(fs.readFileSync(name,'utf8'))){
  assert(widths.includes(w));
  let meta;
  const cases=[],dimensions=[],mixed=[];
  for(const pass of [1,2])for(const half of [1,2]){
    const {width,pass:p,half:h,results,...env}=read([prefix,w,pass,half].join('-')+'.json');
    assert.equal(width,w);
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
      assert.equal(r.seed,290731+20000*w+n+(rotate?10000:0));
      assert.equal(r.count,rotate?Math.ceil(3145728/(n*n)):1);
      assert.deepEqual(r.phase,skew?[8,24,56]:[0,0,0]);
      assert.equal(r.w,w);
      assert([0,1].includes(r.status));
      cases.push({n,rotate,skew,pass,status:r.status,err:r.err,values:w*n*r.count,...score(r)});
    }
  }
  for(const rotate of [false,true])for(const n of rotate?spec.rotating:spec.sizes){
    const pair=cases.filter(c=>c.n===n && c.rotate===rotate);
    assert.equal(pair.length,2);
    const a=pair.find(c=>!c.skew),s=pair.find(c=>c.skew);
    assert(a&&s);
    if(a.status!==s.status){mixed.push({w,n,rotate});continue;}
    const d={w,n,rotate,kind:kind(n),baseline:a.status?'dgemm':'jit',aligned:a.ratio,offset:s.ratio};
    for(const k of ['ratio','control','outer','inner'])d[k]=Math.sqrt(a[k]*s[k]);
    dimensions.push(d);
  }
  return {meta,cases,dimensions,mixed};
}
function passes(rows){
  const fixed=rows.filter(x=>!x.rotate&&x.baseline==='jit');
  return fixed.filter(r=>r.ratio>1).length>100 &&
    ['aligned','offset'].every(k=>median(fixed.map(r=>r[k]))>1);
}
function csv(rows){
  const keys=['w','n','rotate','baseline','kind','aligned','offset','ratio','outer','inner','control'];
  const sorted=[...rows].sort((a,b)=>a.w-b.w||Number(a.rotate)-Number(b.rotate)||a.n-b.n);
  return [keys.join(','),...sorted.map(r=>keys.map(k=>r[k]).join(','))].join('\n')+'\n';
}
if(require.main===module){
  const args=process.argv.slice(2);
  const prefix=args.find(x=>!x.startsWith('--'))||root;
  const all=[];
  for(const w of widths){
    const {meta,cases,dimensions,mixed}=check(w,prefix);
    all.push(...dimensions);
    if(args.includes('--csv')){
      assert.equal(mixed.length,0,'Cannot combine two baselines in a single score');
      continue;
    }
    console.log(JSON.stringify({w,meta,cases:cases.length,timings:cases.length*64,
      fallbacks:cases.filter(c=>c.status===1).length,mixed,passes:passes(dimensions),
      values:cases.reduce((s,c)=>s+c.values,0),maxError:Math.max(...cases.map(c=>c.err))}));
    for(const baseline of ['jit','dgemm'])for(const rotate of [false,true]){
      const rows=dimensions.filter(r=>r.rotate===rotate&&r.baseline===baseline);
      if(!rows.length)continue;
      console.log(w,baseline,rotate?'rotating':'fixed',JSON.stringify(summary(rows)));
      if(!rotate&&args.includes('--detail')){
        const show=(label,g)=>console.log(w,label,JSON.stringify(stats(g)));
        for(const t of ['prime','oddComposite','even2','even4'])show(t,rows.filter(r=>r.kind===t));
        bands.slice(0,-1).forEach((lo,i)=>show(lo+'-'+(bands[i+1]-1),rows.filter(r=>r.n>=lo&&r.n<bands[i+1])));
        for(const p of [1,2])show('pass '+p,cases.filter(c=>!c.rotate&&c.pass===p&&c.status===Number(baseline==='dgemm')));
      }
    }
  }
  if(args.includes('--csv'))process.stdout.write(csv(all));
}
module.exports={check,passes,csv,widths,root};
