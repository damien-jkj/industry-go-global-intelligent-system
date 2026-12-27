import assert from 'node:assert/strict'
import test from 'node:test'
import {routeQuestion,rankingSummary} from '../src/questionRoute.js'
import {countryBrief} from '../src/countryBrief.js'
import {tradeAnswer} from '../src/trade.js'
import db from '../src/tradeSnapshot.json' with {type:'json'}

test('home recommendation is distinct from an import lookup',()=>{
 assert.equal(routeQuestion('推荐 5 个欧洲市场，比较进口规模、增长潜力和中国供应基础'),'advice')
 assert.equal(routeQuestion('泰国2025年进口额是多少？'),'trade')
 assert.equal(routeQuestion('泰国进口额和税率、关税要求？'),'')
 assert.equal(routeQuestion('近两年市场规模和销量趋势如何？'),'')
})
test('registration datasets and follow-ups remain market-specific',()=>{
 assert.equal(routeQuestion('英国纯电车型排名','泰国'),'registration')
 assert.equal(routeQuestion('马来西亚呢？','泰国','registration'),'registration')
 assert.equal(routeQuestion('泰国 MG4 2025 年第一季度登记量','泰国','registration'),'')
 assert.equal(routeQuestion('那印尼呢？','泰国','trade'),'trade')
 const result=tradeAnswer(db.markets,'泰国','印尼进口额多少？')
 assert.deepEqual(result.trade.codes,['IDN'])
})
test('empty ranking surfaces limits, no model result',()=>{
 const r=rankingSummary({items:[],plan:{minimum:0,region:'亚洲',profile:'均衡',year:2025},eligible:0})
 assert.match(r.assessment.conclusion,/没有市场/)
 assert.equal(r.model_used,false)
})
test('brief excludes other markets and never reports a conflicting value',()=>{
 const market={country:'泰国',cells:[{conflict:true,value:999,verdict:'冲突',items:[{origin:'A',id:'TH-A'}]}]}
 const data={markets:[market],year:2025,fields:[['销量','辆']]}
 assert.equal(countryBrief(data,'印度尼西亚','标准模式'),null)
 const result=countryBrief(data,'泰国','标准模式')
 assert.match(result.text,/TH-A/)
 assert.doesNotMatch(result.text,/999/)
})
