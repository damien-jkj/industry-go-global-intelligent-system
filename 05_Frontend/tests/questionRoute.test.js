import assert from 'node:assert/strict'
import test from 'node:test'
import {routeQuestion,registrationCountry,rankingSummary} from '../src/questionRoute.js'
import coverage from '../src/brandCoverage.json' with {type:'json'}
import archive from '../src/registrationHistory.json' with {type:'json'}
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

test('brand coverage includes recent markets and preserves Thai DLT lookup',()=>{
 for(const [q,name] of [['新加坡 2026 年比亚迪和特斯拉的品牌份额如何？','新加坡'],['美国加州 2026 年纯电车型排名','美国'],['加州纯电车型排名','美国'],['德国 2023 年注册量','德国']]){
  assert.equal(routeQuestion(q,'英国'),'registration')
  assert.equal(registrationCountry(q,'英国'),name)
 }
 assert.equal(routeQuestion('德国呢？','','registration'),'registration')
 assert.equal(registrationCountry('2024 年呢？','英国'),'英国')
 assert.equal(registrationCountry('英国和德国品牌份额','法国'),'')
 assert.equal(routeQuestion('泰国 MG4 2025 年第一季度登记量','英国'),'')
 assert.equal(routeQuestion('新加坡品牌份额和关税','英国'),'')
})
test('market entry recommendations use the ranking path',()=>{
 assert.equal(routeQuestion('哪些欧洲国家值得进入？'),'advice')
 assert.equal(routeQuestion('选出五个增长快的市场'),'advice')
 assert.equal(routeQuestion('优先进入哪些市场？需要什么认证？'),'')
})

test('auto-routing covers available brand snapshots only',()=>{
 for(const {name} of [...Object.values(coverage),...Object.values(archive)]){
  assert.equal(routeQuestion(name+'纯电车型排名'),'registration',name)
 }
 assert.equal(routeQuestion('印尼纯电车型排名','英国'),'')
 assert.equal(routeQuestion('印尼呢？','英国','registration'),'')
})
