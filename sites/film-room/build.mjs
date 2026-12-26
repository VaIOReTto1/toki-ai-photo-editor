import fs from 'node:fs'
import {bundle} from './bundle.mjs'

if (!fs.existsSync('worker/publisher.json')) {
  throw new Error('This build requires the public verification key of your own desk. For offline checks run npm test.')
}
const {verify}=JSON.parse(fs.readFileSync('worker/publisher.json','utf8'))
const worker=bundle(verify)
fs.mkdirSync('dist/server',{recursive:true})
fs.cpSync('drizzle','dist/drizzle',{recursive:true})
fs.writeFileSync('dist/server/index.js',worker)
