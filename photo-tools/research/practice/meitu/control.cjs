'use strict'
// In the held-out comparison both arms may return O. A pair with identical pixels is never judged twice.
const assert=require('node:assert/strict')
function reserveTests(wave) {
 assert.equal(wave,'reserve')
 return {'reserve-QB':'QB','reserve-QO':'QO','reserve-QM':'QM',
         'reserve-QS':'QS','reserve-SU':'SU','reserve-BO':'BO'}
}
function combine(revised,control,wave='reserve'){
 assert(wave==='reserve'||wave==='fresh')
 for (const k of ['id','wave','cell','group'])assert.equal(revised[k],control[k])
 assert.equal(revised.wave,wave)
 assert.deepEqual(revised.key.O,control.key.O)
 const remap={O:'O',M:'D',N:'E'}
 const key={...revised.key,D:control.key.M,E:control.key.N,U:control.key.S,B:control.key.Q}
 const label={S:revised.S,Q:revised.Q,U:remap[control.S],B:remap[control.Q]}
 for(const k of ['S','Q','U','B'])assert.deepEqual(key[k],key[label[k]])
 return {...revised,key,label}
}
function layout(choices,sourceKey){
 if(choices.label&&choices.label[sourceKey])return choices.label[sourceKey]
 if(sourceKey==='S')return choices.S
 if(sourceKey==='Q')return choices.Q
 return sourceKey
}
module.exports={reserveTests,combine,layout}
