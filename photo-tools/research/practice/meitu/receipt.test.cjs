'use strict'
const test=require('node:test')
const assert=require('node:assert/strict')
const {lines}=require('./stock.cjs')
const {boardDigest,totals,merge}=require('./receipt.cjs')
test('replayed pages can be checked twice but cannot fill in a missing operation',()=>{
 const one=boardDigest('a01',lines('boards/a01'))
 const p={checkedSteps:true,checks:[{cell:1}],...totals([one]),manifests:[one]}
 assert.equal(p.sheets,8);assert.equal(p.tiles,96)
 assert.deepEqual(merge([p,{...p,checkedSteps:false}]),p)
 assert.throws(()=>merge([{...p,checkedSteps:false}]))
 assert.throws(()=>merge([p,{...p,tiles:97}]))
 assert.throws(()=>merge([p,{...p,manifests:[{...one,ordered:'different'}]}]))
 assert.throws(()=>merge([p,{...p,checks:[{cell:1,other:'record'}]}]))
})
