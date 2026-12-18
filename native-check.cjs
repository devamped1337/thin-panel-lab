'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const read = name => JSON.parse(fs.readFileSync(name, 'utf8').replace(/^\uFEFF/, ''));
const median = values => {
  const a = [...values].sort((x,y) => x-y);
  return (a[(a.length-1)>>1] + a[a.length>>1])/2;
};
const sizes = [64,128,256,504,512,1000,1024,1536];
const files = process.argv.slice(2);
const archive = !files.length;
if (archive) files.push('native-samples-1.json','native-samples-2.json','native-pairs.json','native-pairs-2.json');
const full = [], pairs = [], seeds = new Set();
const valid = x => Number.isFinite(x) && x > 0;
const notes = x => (100*(x-1)).toFixed(2)+'%';
const ratio = (rows,fn) => notes(median(rows.map(fn)));
const wins = (rows,fn) => rows.filter(fn).length;

function validate(run) {
  const lib = run.library;
  assert.equal(lib.threads,1);
  assert.equal(lib.layer,'sequential');
  assert.equal(lib.abi,'LP64');
  assert.match(lib.version,/2026\.3-Product Build 20261215/);
  assert.equal(run.unit,'ms per product');
  assert.deepEqual(run.checks,sizes);
  const paired = run.methods.length === 2;
  assert.deepEqual(run.methods,paired ? ['u4','intelJit'] :
    ['tuned','intelJit','u4','copy','u8','repeatU4']);
  if (!paired) assert.deepEqual(run.plans,read(__dirname+'/plans8.json'));
  assert.equal(run.results.length,28);
  const seed = run.results[0].seed;
  assert(Number.isSafeInteger(seed));
  for (const s of [seed,seed+101]) {
    assert(!seeds.has(s),'duplicate input seed');
    seeds.add(s);
  }
  const grid = sizes.map(n=>[n,false]).concat(sizes.slice(2).map(n=>[n,true]));
  for (const [i,r] of run.results.entries()) {
    assert.deepEqual([r.n,r.rotate],grid[i<14?i:27-i]);
    assert.equal(r.seed,i<14?seed:seed+101);
    assert.equal(r.count,r.rotate?Math.ceil(3145728/(r.n*r.n)):1);
    assert.equal(r.status,0);
    assert(Number.isInteger(r.reps) && r.reps>0 && r.reps<=4096 && !(r.reps&(r.reps-1)));
    assert.equal(r.ms.length,paired?48:6);
    for (const series of r.ms) {
      assert.equal(series.length,paired?4:24);
      assert(series.every(valid));
    }
    if (paired) {
      assert(Number.isFinite(r.err) && r.err>=0 && r.err<1e-11);
      assert.equal(r.order.length,48);
      const groups = [[],[],[],[]];
      for (const [j,code] of r.order.entries()) {
        assert(Number.isInteger(code) && code>=0 && code<=3);
        const [a,b,c,d] = r.ms[j];
        const innerOverOuter = (b+c)/(a+d);
        groups[code].push(code%2 ? 1/innerOverOuter : innerOverOuter);
      }
      assert(groups.every(g=>g.length===12));
      r.race = median(groups[0].concat(groups[1]));
      r.control = median(groups[2].concat(groups[3]));
      r.first = median(groups[0]);
      r.last = median(groups[1]);
    } else {
      assert(Number.isFinite(r.createMs) && r.createMs>=0);
      assert.equal(r.err.length,6);
      assert(r.err.every((e,i)=>Number.isFinite(e) && e>=0 && (i===1?e<1e-11:e===0)));
      assert.deepEqual(r.med,r.ms.map(median));
      r.pool = median(r.ms[2].concat(r.ms[5]));
    }
  }
  (paired?pairs:full).push(run.results);
}
for (const path of files) {
  const doc = read(path);
  (doc.runs ?? [doc]).forEach(validate);
}
if (archive) {
  assert.deepEqual(full.map(r=>r[0].seed),[41723,62106,83717,28440]);
  assert.deepEqual(pairs.map(r=>r[0].seed),[59031,71498]);
}
assert(full.length+pairs.length);
function show(label,rows) {
  const speed = i=>ratio(rows,r=>r.med[i]/r.med[2]);
  const beat = i=>wins(rows,r=>r.med[2]<r.med[i]);
  const both = wins(rows,r=>Math.max(r.med[2],r.med[5])<r.med[1]);
  const lost = wins(rows,r=>Math.min(r.med[2],r.med[5])>r.med[1]);
  console.log(label,rows.length,'JIT',speed(1),beat(1),'tuned',speed(0),beat(0),
    'copy',speed(3),beat(3),'u8',speed(4),beat(4),
    'repeat vs JIT',ratio(rows,r=>r.med[1]/r.med[5]),wins(rows,r=>r.med[5]<r.med[1]),
    'pooled vs JIT',ratio(rows,r=>r.med[1]/r.pool),wins(rows,r=>r.pool<r.med[1]),
    'both won/lost',both,lost,'repeat gap',ratio(rows,r=>Math.max(r.med[2]/r.med[5],r.med[5]/r.med[2])));
}
function head(label,rows) {
  console.log(label,rows.length,...['race','control','first','last'].flatMap(k=>
    [k,ratio(rows,r=>r[k]),wins(rows,r=>r[k]>1)]),
    'control gap',ratio(rows,r=>Math.max(r.control,1/r.control)));
}
for (const [runs,report] of [[full,show],[pairs,head]]) {
  if (!runs.length) continue;
  const all = runs.flat();
  console.log('Checked',all.length*all[0].ms.length*all[0].ms[0].length,'timings');
  report('all',all);
  if (runs.length>1) report('after first',runs.slice(1).flat());
  for (const run of runs) report('run '+run[0].seed,run);
  if (runs===pairs) for (const seed of new Set(all.map(r=>r.seed)))
    head('seed '+seed,all.filter(r=>r.seed===seed));
  for (const flag of [false,true]) report(flag?'rotating':'fixed',all.filter(r=>r.rotate===flag));
  for (const n of sizes) report('n='+n,all.filter(r=>r.n===n));
}
