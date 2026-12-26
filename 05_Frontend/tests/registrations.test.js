import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {summarize,compare} from '../src/registrations.js'
const data=JSON.parse(readFileSync(new URL('../src/registrationMarket.json',import.meta.url)))
test('aggregate across models before computing concentration',()=>{
  const a=summarize([[100,[['A','a',15],['A','b',10],['B','c',25]]]])
  assert.equal(a.hhi,5000)
  assert.equal(a.penetration,50)
  assert.equal(a.cr3,100)
  assert.equal(summarize([[100,[]]]).hhi,null)
})
test('partial year compares identical months and accounts for departing brands',()=>{
  const s={'2024-01':[50,[['B','b',10]]],'2024-02':[50,[['B','b',50]]],'2025-01':[60,[['A','a',15]]]}
  const a=compare(s,2025)
  assert.equal(a.growth,50)
  assert.equal(a.driver.delta,15)
  assert.equal(compare(s,2024).prev,null)
})
test('official registration snapshots',()=>{
  assert.equal(compare(data.MYS,2025).ev,44813)
  assert.equal(compare(data.GBR,2025).ev,473225)
  for(const s of [data.MYS,data.GBR])for(const key of Object.keys(s)){
    const a=summarize([s[key]])
    assert.ok(a.ev<=a.total)
    if(a.ev)assert.ok(Math.abs(a.ranking.reduce((v,r)=>v+r.share,0)-100)<1e-7)
  }
})
