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
test('historical EEA series are isolated and reconcile',()=>{
 const archive=JSON.parse(readFileSync(new URL('../src/registrationHistory.json',import.meta.url)))
 assert.equal(Object.keys(archive).length,29)
 let sum=0
 for(const [code,{series}] of Object.entries(archive)){
  assert.ok(!data[code])
  for(const year of Object.keys(series)){
   const r=compare(series,year)
   assert.ok(+year>=2012&&+year<=2019&&r.ev>0&&r.ev<=r.total)
   assert.ok(Math.abs(r.ranking.reduce((n,b)=>n+b.share,0)-100)<1e-6)
   sum+=r.ev
  }
 }
 assert.equal(sum,691501)
})
test('2026 partial periods remain distinct by geography and measure',()=>{
 const d=JSON.parse(readFileSync(new URL('../src/recentBrands.json',import.meta.url)))
 const sg=summarize([[d.SGP.total,d.SGP.rows]])
 assert.equal(sg.ev,31305)
 assert.equal(sg.total,49717)
 assert.equal(sg.ranking[0].n,11024)
 assert.ok(sg.models.every(x=>!x.model))
 const ca=summarize([[0,d['US-CA'].rows]])
 assert.equal(ca.ev,202362)
 assert.equal(ca.penetration,null)
 assert.equal(d['US-CA'].unit,'销量')
})
test('published BEV detail reconciles with its own denominator',()=>{
 const markets=JSON.parse(readFileSync(new URL('../src/brandCoverage.json',import.meta.url)))
 assert.equal(Object.keys(markets).length,21)
 for(const {series} of Object.values(markets)){
  assert.ok(Object.keys(series).some(p=>p.startsWith('2026')))
  for(const {rows,total,source} of Object.values(series)){
   assert.ok(source && rows.every(([b,m,n])=>b&&b!=='other'&&Number.isInteger(n)&&n>0))
   assert.ok(rows.reduce((s,r)=>s+r[2],0)<=total)
  }
 }
 assert.equal(markets.BR.series['2026-11'].total,22561)
 assert.equal(markets.TH.series['2026'].total,199992)
})

test('normalize numeric and missing model names for tables and cross-period aggregation',()=>{
  const result=summarize([[8,[['A',3,2],['A','3',3],['B',null,1],['B',0,2]]]])
  assert.deepEqual(result.models.map(r=>[r.brand,r.model,r.n]),[['A','3',5],['B','0',2],['B','',1]])
  assert.equal(result.ev,8)
})
