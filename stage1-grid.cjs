'use strict';
const {createHash} = require('node:crypto');
const assert = require('node:assert/strict');
const bands = [65,192,384,640,1024,1536];
const excluded = new Set([68,80,128,132,144,256,260,272,285,504,512,516,1000,1008,1024,1028]);
function kind(n) {
  if (!(n%2)) return n%4 ? 'even2' : 'even4';
  for (let d=3; d*d<=n; d+=2) if (!(n%d)) return 'oddComposite';
  return 'prime';
}
const hash = (tag,n) => createHash('sha256').update('thin-stage1-v1/'+tag+'/'+n).digest('hex');
const byHash = tag => (a,b) => hash(tag,a)<hash(tag,b) ? -1 : hash(tag,a)>hash(tag,b) ? 1 : 0;
function grid() {
  const sizes=[], rotating=[];
  for (let i=0;i<5;i++) {
    for (const type of ['prime','oddComposite','even2','even4']) {
      const pool=[];
      for(let n=bands[i];n<bands[i+1];n++)
        if(!excluded.has(n) && kind(n)===type) pool.push(n);
      assert(pool.length>=10);
      pool.sort(byHash('sample'));
      sizes.push(...pool.slice(0,10));
      if(i>=2) rotating.push(...pool.slice(0,3));
    }
  }
  return {sizes:sizes.sort(byHash('order')),rotating:rotating.sort(byHash('rotate'))};
}
module.exports={grid,kind,bands};
if(require.main===module) console.log(JSON.stringify(grid()));
