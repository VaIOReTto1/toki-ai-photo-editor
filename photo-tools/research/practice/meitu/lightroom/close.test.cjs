'use strict'
const test=require('node:test'),assert=require('node:assert/strict')
const {action,compose,validate}=require('./close.cjs')
const seen='示例里屋檐下的木门比暖墙暗，屋瓦还保持着层次。'
const expect='撤这一组也许能留住亮面的转折，门内可能同时变暗。'
const observed='实际看到墙面变化很小，主要差异落在木门轮廓上。'
const check='以后先核对木门和门洞的区别，墙上的反光能看清就不再提。'
const item=(same=false)=>({
 q:{id:'L001',pixels:'a'.repeat(64)},aligned:false,source:'占位',
 pick:'O',key:'M',log:{pixels:'b'.repeat(64),logs:[
     {group:'light',settings:{曝光:2,高光:-6},without:(same?'b':'a').repeat(64),marginal:{n:20,change:same?0:5,shift:same?0:2}}
 ]}
})
const plan=w=>action('a',['L001','1',seen,expect],w)
test('Reflections keep the distinction between the trial and the chosen original',()=>{
 const w=item(),a=plan(w)
 const b=action('b',['L001','有限',observed,check],w,a)
 const note=compose(w,a,b)
 assert.equal(note.pick,'O')
 assert.equal(note.key,'M')
 assert.equal(note.aligned,false)
 assert.equal(note.delta,-2)
 assert.equal(note.operation,'基础明暗（曝光+2、高光-6）')
 assert.throws(()=>action('a',['L001','2',seen,expect],w))
 assert.throws(()=>action('b',['L002','有限',observed,check],w,a))
 assert.throws(()=>action('b',['L001','清楚',observed,check],item(true),a))
 assert.doesNotThrow(()=>action('b',['L001','难辨',observed,check],item(true),a))
})
test('Every displayed original, trial and unaligned placeholder is bound to its digest',()=>{
 const w=item(),c='c'.repeat(64)
 const card=(title,pixels)=>({title:'L001 '+title,pixels,tile:c})
 const row=[card('Original',w.q.pixels),card('Trial M',w.log.pixels),card('O (no ref)',w.q.pixels)]
 const board={width:1650,height:586,sha:c,proof:Array.from({length:4},()=>structuredClone(row))}
 validate(Array(4).fill(w),'a',board)
 board.proof[2][2].pixels=c
 assert.throws(()=>validate(Array(4).fill(w),'a',board))
})
