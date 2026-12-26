import {readFileSync} from 'node:fs'
import {generateKeyPairSync} from 'node:crypto'
import {createPublicKey} from 'node:crypto'
const read = path => readFileSync(new URL(path,import.meta.url),'utf8')

export function bundle(verify) {
  const raw=Buffer.from(verify,'base64')
  if(raw.length!==65 || raw[0]!==4) throw new Error('Expected a P-256 verification key')
  createPublicKey({key:{kty:'EC',crv:'P-256',x:raw.subarray(1,33).toString('base64url'),
    y:raw.subarray(33).toString('base64url')},format:'jwk'})
  const assets=['index.html','app.js','style.css','login.html','login.js']
  const pages=Object.fromEntries(assets.map(name=>['/'+name,read('web/'+name)]))
  return [
    'const deskPublic='+JSON.stringify(verify)+';',
    read('worker/publisher.js'),
    'const pages='+JSON.stringify(pages)+';',
    read('worker/queue.js'),
    read('worker/index.js')
  ].join('\n')
}

// For the in-memory tests only. No deployment files or site secrets are read.
export async function offline(key) {
  if (!key) {
    const {publicKey}=generateKeyPairSync('ec',{namedCurve:'prime256v1'})
    const {x,y}=publicKey.export({format:'jwk'})
    key=Buffer.concat([Buffer.of(4),Buffer.from(x,'base64url'),Buffer.from(y,'base64url')]).toString('base64')
  }
  return (await import('data:text/javascript;base64,'+Buffer.from(bundle(key)).toString('base64'))).default
}
