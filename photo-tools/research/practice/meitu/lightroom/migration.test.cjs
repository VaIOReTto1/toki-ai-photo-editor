'use strict'
const test=require('node:test'),assert=require('node:assert/strict')
const {verify,roster,paragraph}=require('./migration.cjs')
const {lines,file}=require('./stock.cjs')
test('No extra case or pixel substitution on the six-way reading sheets',()=>{
 const list=roster()
 assert.equal(list.length,99)
 assert(!list.some(({q})=>q.id==='L035'))
 const target=list.slice(0,3),board=lines('migration-displays')[0].audit
 assert.doesNotThrow(()=>verify(target,board))
 for(const change of [
   v=>v.proof[0].reverse(),
   v=>{v.proof[1][2].pixels=target[0].q.pixels},
   v=>{v.proof[4][0].tile=''},
   v=>v.proof.pop()
 ]){
   const bad=structuredClone(board)
   change(bad)
   assert.throws(()=>verify(target,bad))
 }
 const notes=JSON.parse(file('migration.json'))
 assert.equal(paragraph(list,notes),file('migration.md'))
 notes[list[1].q.id]=''
 assert.throws(()=>paragraph(list,notes))
})
