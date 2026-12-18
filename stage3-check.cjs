'use strict';
// Standalone replay of both phases. No Python runtime, native DLL or MKL needed.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const read=(n,prefix=__dirname+'/stage3-')=>JSON.parse(fs.readFileSync(prefix+n+'.json','utf8'));
const grid=read('grid'), widths=[4,8,12,16,32], limits=[64,256,768,1536];
const plans=['fixed','unroll2','unroll8','shortRows','block64','block128'];
const median=xs=>{xs=[...xs].sort((a,b)=>a-b);return (xs[(xs.length-1)>>1]+xs[xs.length>>1])/2};
const pairs=xs=>Math.sqrt(xs[0]*xs[1]);
const stats=a=>a.length?{count:a.length,wins:a.filter(v=>v>1).length,ties:a.filter(v=>v===1).length,
  losses:a.filter(v=>v<1).length,median:median(a)}:null;
const perm=['012','021','102','120','201','210'];
const band=n=>limits.findIndex((lo,i)=>n>=lo&&n<limits[i+1]);
function replay(prefix,reader=read){
  const get=n=>reader(n,prefix);
  const profile=get('profile'),report=get('summary');
  const results={train:new Map(),test:new Map()};
  assert.equal(grid.train.length,18);assert.equal(grid.test.length,24);
  const sizes=[...grid.train,...grid.test];
  assert.equal(new Set(sizes).size,42);
  assert(!read('grid',__dirname+'/stage1-').sizes.some(n=>sizes.includes(n)));
  let frequency;
  for(const mode of ['train','test']){
    const train=mode==='train';
    const raw=[1,2].flatMap(i=>{
      const a=get(mode+'-'+i);
      assert.equal(a.mode,mode);assert.deepEqual(a.cpu,profile.cpu);
      frequency??=a.frequency;assert(frequency>0);assert.equal(a.frequency,frequency);
      assert.equal(a.results.length,grid[mode].length*5);
      if(!train){
        assert.equal(a.library.threads,1);assert.equal(a.library.layer,'sequential');
        assert.equal(a.library.abi,'LP64');
      }
      return a.results;
    });
    raw.forEach((r,idx)=>{
      const i=Math.floor(idx/10),j=Math.floor(idx%10/2),skew=(i+j+idx%2)%2;
      const w=widths[(i+j)%5],n=grid[mode][i*5%grid[mode].length];
      assert.equal(r.w,w);assert.equal(r.n,n);assert.equal(r.seed,703901+w*20000+n);
      assert.deepEqual(r.phase,skew?[8,24,56]:[0,0,0]);
      assert.equal(r.changed,!train&&profile.choices[w][band(n)]!=='fixed');
      assert(train?r.status===-1:[0,1].includes(r.status));
      assert(Number.isFinite(r.err)&&r.err>=0&&r.err<1e-11&&(!train||r.err===0));
      assert(Number.isInteger(r.reps)&&r.reps>=1&&r.reps<=8192&&!(r.reps&(r.reps-1)));
      assert.deepEqual([...r.order].sort((a,b)=>a-b),Array.from({length:12},(_,i)=>i));
      assert.equal(r.ticks.length,72);assert(r.ticks.every(t=>Number.isSafeInteger(t)&&t>0));
      const rounds=r.order.map((code,k)=>{
        let order;
        if(train){
          order=[0,1,2,3,4,5].map(m=>(m+code)%6);
          if(code>=6)order.reverse();
        }else{
          const trio=[...perm[code%6]].map(Number);
          order=trio.concat([...trio].reverse());
        }
        const totals=Array(6).fill(0);
        order.forEach((method,j)=>{totals[method]+=r.ticks[6*k+j]});
        return totals;
      });
      const ratio=(a,b)=>median(rounds.map(v=>v[a]/v[b]));
      const val=train?plans.map((_,m)=>ratio(0,m)):[ratio(0,1),ratio(2,1),ratio(2,0)];
      results[mode].set([w,n,skew].join('/'),{val,status:r.status});
    });
  }
  const data=(mode,w,n)=>[0,1].map(k=>results[mode].get([w,n,k].join('/')));
  const rows=[];
  for(const w of widths){
    for(let b=0;b<3;b++){
      const train=grid.train.filter(n=>band(n)===b);
      assert.equal(train.length,6);assert.equal(grid.test.filter(n=>band(n)===b).length,8);
      let best=1,pick=plans[0];
      for(let m=1;m<6;m++){
        const scores=train.map(n=>pairs(data('train',w,n).map(x=>x.val[m])));
        const value=median(scores),wins=scores.filter(v=>v>1).length;
        assert.deepEqual([value,wins],profile.training[w][b][plans[m]]);
        if(value>=1.02&&wins>=4&&value>best){best=value;pick=plans[m]}
      }
      assert.equal(pick,profile.choices[w][b]);
    }
    for(const n of grid.test){
      const choice=profile.choices[w][band(n)],x=data('test',w,n);
      const valid=x.every(r=>r.status===0);
      const [ratio,vsJit,fixedVsJit]=[0,1,2].map(i=>pairs(x.map(r=>r.val[i])));
      rows.push({w,n,choice,vsFixed:choice==='fixed'?1:ratio,control:choice==='fixed'?ratio:null,
        vsJit:valid?vsJit:null,fixedVsJit:valid?fixedVsJit:null,aligned:x[0].val[0],offset:x[1].val[0]});
    }
  }
  for(const key of ['all',...widths]){
    const a=rows.filter(r=>key==='all'||r.w===key);
    const field=k=>stats(a.map(r=>r[k]).filter(v=>v!==null));
    assert.deepEqual(report[key],{vsFixed:field('vsFixed'),
      changed:stats(a.filter(r=>r.choice!=='fixed').map(r=>r.vsFixed)),
      vsJit:field('vsJit'),fixedVsJit:field('fixedVsJit'),
      controlGap:stats(a.filter(r=>r.control!==null).map(r=>Math.max(r.control,1/r.control)))});
  }
  return rows;
}
if(require.main===module){
  const prefix=process.argv[2]&&process.argv[2]!=='--csv'?path.resolve(process.argv[2])+path.sep:__dirname+'/stage3-';
  const rows=replay(prefix);
  if(process.argv.includes('--csv')){
    const keys=Object.keys(rows[0]);console.log(keys.join(','));
    for(const r of rows)console.log(keys.map(k=>r[k]).join(','));
  }else{
    console.log('30,240 samples, 15 tuning decisions and 120 held-out scores verified.');
    console.table(read('summary',prefix).all);
  }
}
module.exports={read,replay};
