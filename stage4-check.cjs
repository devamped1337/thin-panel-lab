'use strict';
// Independent replay. Only Node.js and the archived measurements are needed.
const fs=require('node:fs'), assert=require('node:assert/strict');
const read=k=>JSON.parse(fs.readFileSync(__dirname+'/stage4-'+k+'.json','utf8'));
const grid=require('./stage3-grid.json');
const widths=[4,8,12,16,32];
const choices=['direct','u2','u8','short','block64','block128','block256','alternate'];
const band=n=>n<256?0:n<768?1:2;
const median=values=>{
  const a=values.slice().sort((x,y)=>x-y);
  return (a[(a.length-1)>>1]+a[a.length>>1])/2;
};
const close=(x,y)=>assert(Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x-y)<1e-12);
const pair=(x,y)=>x===null||y===null?null:Math.sqrt(x*y);

function verify(get=read){
  const profile=get('profile'), summary=get('summary'), all={};
  assert.equal(new Set(grid.train.concat(grid.test)).size,42);
  for(const mode of ['train','test','repeat']){
    const train=mode==='train',repeat=mode==='repeat',count=train?8:5,slots=train?8:10;
    const sizes=[...(train?grid.train:grid.test)];
    if(repeat)sizes.reverse();
    const rows=[];
    for(let h=1;h<=(train?3:4);h++){
      const file=get(mode+'-'+h);
      assert.equal(file.mode,mode);assert.deepEqual(file.cpu,profile.cpu);
      assert.equal(file.results.length,60);assert(file.frequency>0);
      if(!train){
        assert.equal(file.library.threads,1);assert.equal(file.library.layer,'sequential');
        assert.equal(file.library.abi,'LP64');
      }
      rows.push(...file.results);
    }
    rows.forEach((r,i)=>{
      const turn=Math.floor(i/10),j=Math.floor(i%10/2);
      const n=sizes[turn*5%sizes.length],w=widths[(turn+j)%5],p=(turn+j+i+Number(repeat))%2;
      assert.equal(r.n,n);assert.equal(r.w,w);
      assert.equal(r.seed,910403+20000*w+n+3100000*Number(repeat));
      assert.deepEqual(r.phase,(repeat?[[28,32,52],[0,44,0]]:[[0,0,0],[4,12,28]])[p]);
      assert.equal(r.changed,!train&&profile.choices[w][band(n)][p]!=='direct');
      assert(train?r.status===-1:[0,1].includes(r.status));
      assert.equal(r.errors.length,count);assert(r.errors.every(e=>Number.isFinite(e)&&e>=0&&e<1e-5));
      assert(train?new Set(r.errors).size===1:r.errors[0]===r.errors[1]&&r.errors[4]===0);
      assert(Number.isInteger(r.reps)&&r.reps>0&&r.reps<=8192&&!(r.reps&(r.reps-1)));
      assert.deepEqual([...r.order].sort((a,b)=>a-b),Array.from({length:2*count},(_,k)=>k));
      assert.equal(r.ticks.length,slots*2*count);assert(r.ticks.every(t=>Number.isSafeInteger(t)&&t>0));
      const rounds=r.order.map((code,b)=>Array.from({length:count},(_,m)=>{
        const position=(m+count-code%count)%count;
        const i=code<count?position:count-1-position;
        return r.ticks[b*slots+i]+(train?0:r.ticks[b*slots+slots-1-i]);
      }));
      const ratio=(x,y)=>median(rounds.map(t=>t[x]/t[y]));
      const better=y=>r.status?ratio(3,y):Math.min(ratio(2,y),ratio(3,y));
      all[[mode,w,n,p]]=train?choices.map((_,k)=>ratio(0,k)):
        {intel:better(1),jit:r.status?null:ratio(2,1),sgemm:ratio(3,1),
         direct:r.changed?ratio(0,1):1,fp64:ratio(4,1),directVsIntel:better(0),fixedRaw:ratio(0,1)};
    });
  }
  for(const w of widths)for(let b=0;b<3;b++)for(let p=0;p<=1;p++){
    const sizes=grid.train.filter(n=>band(n)===b);
    assert.equal(sizes.length,6);
    let best=1,name='direct';
    for(let m=1;m<8;m++){
      const scores=sizes.map(n=>all[['train',w,n,p]][m]);
      const value=median(scores),wins=scores.filter(x=>x>1).length;
      assert.deepEqual(profile.training[w][b][p][choices[m]],[value,wins]);
      if(value>=1.03&&wins>=5&&value>best){name=choices[m];best=value}
    }
    assert.equal(profile.choices[w][b][p],name);
  }
  const rows=[];
  for(const w of widths)for(const n of grid.test){
    const [aligned,offset]=profile.choices[w][band(n)];
    const row={w,n,aligned,offset,changed:aligned!=='direct'||offset!=='direct'};
    for(const mode of ['test','repeat']){
      const [a,b]=[0,1].map(p=>all[[mode,w,n,p]]);
      row[mode+'Aligned']=a.intel;row[mode+'Offset']=b.intel;
      row[mode+'FixedAligned']=a.fixedRaw;row[mode+'FixedOffset']=b.fixedRaw;
      for(const k of ['intel','jit','sgemm','direct','fp64','directVsIntel']){
        row[mode+'_'+k]=pair(a[k],b[k]);
        if(mode==='repeat')row[k]=pair(row['test_'+k],row['repeat_'+k]);
      }
    }
    rows.push(row);
  }
  for(const w of [...widths,'all']){
    const a=rows.filter(r=>w==='all'||r.w===w);
    for(const k of ['intel','jit','sgemm','direct','fp64','directVsIntel','test_intel','repeat_intel','changed']){
      const x=a.filter(r=>k!=='changed'||r.changed).map(r=>k==='changed'?r.direct:r[k]).filter(v=>v!==null);
      const s=summary[w][k];
      if(!x.length){assert.equal(s,null);continue}
      assert.equal(s.count,x.length);assert.equal(s.wins,x.filter(v=>v>1).length);
      assert.equal(s.losses,x.filter(v=>v<1).length);assert.equal(s.ties,x.filter(v=>v===1).length);
      close(s.median,median(x));
    }
    assert.equal(summary[w].bothRuns,a.filter(r=>r.test_intel>1&&r.repeat_intel>1).length);
    const gaps=[];
    for(const r of a)for(const p of ['Aligned','Offset'])if(r[p.toLowerCase()]==='direct'){
      for(const m of ['test','repeat']){
        const v=r[m+'Fixed'+p];gaps.push(Math.max(v,1/v)-1);
      }
    }
    if(gaps.length)close(summary[w].nullMedianGap,median(gaps));
    else assert.equal(summary[w].nullMedianGap,null);
  }
  const [header,...csv]=fs.readFileSync(__dirname+'/stage4-scores.csv','utf8').trim().split(/\r?\n/);
  const fields=header.split(',');
  assert.equal(csv.length,120);assert.deepEqual([...fields].sort(),Object.keys(rows[0]).sort());
  csv.forEach((line,i)=>{
    const cells=line.split(',');assert.equal(cells.length,fields.length);
    fields.forEach((key,j)=>{
      const value=rows[i][key];
      if(typeof value==='number')close(value,Number(cells[j]));
      else assert.equal(cells[j].toLowerCase(),String(value??'').toLowerCase());
    });
  });
  return rows;
}
if(require.main===module){
  verify();
  for(const alter of [r=>r.ticks[0]=0,r=>r.order.fill(0),r=>r.errors[0]=1,r=>r.phase[1]=8,r=>r.w=24]){
    assert.throws(()=>verify(k=>{const a=read(k);if(k==='train-1')alter(a.results[0]);return a;}),{code:'ERR_ASSERTION'});
  }
  console.log('71,040 timing samples, 30 decisions, 120 combined scores and five rejection tests verified.');
}
module.exports={verify};
