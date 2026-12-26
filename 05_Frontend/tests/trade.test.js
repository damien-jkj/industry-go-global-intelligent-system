import test from 'node:test'
import assert from 'node:assert/strict'
import db from '../src/tradeSnapshot.json' with {type:'json'}
import {measure,rows,rank,baseline,signal,tradeAnswer} from '../src/trade.js'
test('missing, zero and conflicting values',()=>{
 for(const [v,expected] of [[null,null],[0,0],[51,null]])assert.equal(measure({2025:[50,v]},2025).share,expected)
 assert.equal(measure({2025:[0,0]},2025).share,null)
 assert.equal(measure({2023:[50,30],2025:[80,20]},2025).growth,null)
})
test('market growth and declining share',()=>{
 const r=measure({2024:[100,50],2025:[200,60]},2025)
 assert.equal(signal(r),'down')
 assert.equal(r.change,-20)
 assert.equal(r.cnDelta,10)
})
test('historical forecast ignores future records',()=>{
 const s=Object.fromEntries(Array.from({length:6},(_,i)=>[2018+i,[10,5]]))
 assert.equal(baseline(s,2022),null)
 assert.equal(baseline({...s,2024:[999,0]},2023).value,10)
})
test('ranking and chat use the same data',()=>{
 const filtered=tradeAnswer(db.markets,'泰国','2025年全球哪些市场进口增长且中国来源占比上升？')
 assert.match(filtered.assessment.conclusion,/覆盖 61 个市场/)
 const list=rank(rows(db.markets,2025),'total')
 assert.equal(list.length,119)
 assert.equal(list[0].code,'GBR')
 assert.match(tradeAnswer(db.markets,'泰国','全球进口额排名').assessment.conclusion,/英国 177.48/)
 assert.ok(tradeAnswer(db.markets,'泰国','2026年进口额').gaps)
})
