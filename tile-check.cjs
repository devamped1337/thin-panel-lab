'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const file = process.argv[2] || require('node:path').join(__dirname, 'tile-samples.json');
const data = JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
const runs = data.runs ?? [data];
const seeds = [31415, 57642];
const sizes = [128, 256, 504, 512, 1000, 1024];
const pitches = [1000,1008,1016,1020,1022,1023,1024,1025,1026,1028,1032,1040,1048];
const methods = ['direct4','direct128','pair','packed2','row','t8','t16','t32','t64','sums','pack2','sums+t32'];
const batch = ['direct4','pack2+packed2','sums+t16','fused+t16'];
let directRounds = 0, allRounds = 0;
let samples = 0, cases = 0, wins = 0, worst = 0, sweeps = 0, maxErr = 0;
const tileGain = [], overhead = [], pitchGain = [];
function verify(raw, med, cols, rounds) {
  assert.equal(raw.length, cols);
  assert.equal(med.length, cols);
  return raw.map((xs,i) => {
    assert.equal(xs.length, rounds);
    assert(xs.every(x => Number.isFinite(x) && x > 0));
    samples += rounds;
    const s = [...xs].sort((a,b) => a-b);
    const m = (s[(rounds-1)>>1] + s[rounds>>1])/2;
    assert(Number.isFinite(med[i]) && Math.abs(m-med[i]) <= 1e-12*m, 'median mismatch');
    return m;
  });
}
function unique(rows, expected, key) {
  assert.deepEqual(rows.map(key).sort(), expected.sort(), 'missing or repeated case');
}
function range(xs) {
  return [Math.min(...xs), Math.max(...xs)].map(x => x.toFixed(2)).join(' to ');
}
if (data.runs) {
  assert.equal(runs.length, 2);
  assert(Array.isArray(runs[1].reuse));
}
for (const run of runs) {
  assert.equal(run.unit,'ms');
  assert.deepEqual(run.methods,methods);
  unique(run.results, seeds.flatMap(s=>sizes.map(n=>[s,n])), r=>[r.seed,r.n]);
  for (const r of run.results) {
    assert(Number.isFinite(r.rel) && r.rel >= 0 && r.rel < 1e-11);
    maxErr = Math.max(maxErr,r.rel);
    assert.equal(r.reps.length,methods.length);
    assert(r.reps.every(x=>Number.isInteger(x) && x>0 && x<=8192 && (x&(x-1))===0));
    const m = verify(r.ms,r.med,methods.length,12);
    if (r.n === 1024) {
      tileGain.push(m[4]/m[6]);
      overhead.push(m[6]/m[0]);
    }
  }
  unique(run.sweeps,[...seeds],r=>r.seed);
  for (const r of run.sweeps) {
    assert.deepEqual(r.pitches,pitches);
    const a = verify(r.row,r.rowMed,13,13);
    const b = verify(r.tile,r.tileMed,13,13);
    const k = pitches.indexOf(1024);
    pitchGain.push(a[k]/b[k]);
    sweeps++;
    if (a[k] > Math.max(...a.filter((_,i)=>i!==k))) worst++;
  }
  if (run.reuse !== undefined) {
    assert.deepEqual(run.batchMethods,batch);
    unique(run.reuse,seeds.flatMap(s=>[512,1024].flatMap(n=>[1,8,32].map(k=>[s,n,k]))),
           r=>[r.seed,r.n,r.count]);
    console.log('n seed panels direct4 pack+apply sums+apply fused+apply (ms per batch) fused wins vs packing');
    for (const r of run.reuse) {
      const m = verify(r.ms,r.med,4,8);
      cases++;
      if (m[0] < Math.min(...m.slice(1))) wins++;
      const faster = r.ms[3].filter((x,i)=>x<r.ms[1][i]).length;
      directRounds += r.ms[0].filter((x,i)=>x<Math.min(...r.ms.slice(1).map(xs=>xs[i]))).length;
      allRounds += r.ms[0].length;
      console.log(r.n,r.seed,r.count,...m.map(x=>x.toFixed(4)),faster+'/8');
    }
  }
}
console.log('Validated',samples,'timings. Maximum reported grid relative error',maxErr);
console.log('n=1024 row/t16',range(tileGain),'t16/direct4',range(overhead));
console.log('Worst unblocked pitch was 1024 in',worst,'of',sweeps,'sweeps. At this pitch row/t32',range(pitchGain));
if (cases) console.log('Direct4 won',wins,'of',cases,'batch cases and',directRounds,'of',allRounds,'rounds.');
