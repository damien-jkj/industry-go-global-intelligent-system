import {markets,batch,periods} from './brandCoverage.js'
import {compare} from './registrations.js'
import recent from './recentBrands.json'
import archive from './registrationHistory.json'
import data from './registrationMarket.json'
const fmt=n=>n.toLocaleString('en-US')
const pct=n=>n.toFixed(2)+'%'
const aliases={'比亚迪':'BYD','特斯拉':'TESLA','宝腾':'PROTON','宝马':'BMW','大众':'VOLKSWAGEN','小鹏':'XPENG','极氪':'ZEEKR','奔驰':'MERCEDES BENZ'}
const sources={
  ...Object.fromEntries(Object.entries(archive).map(([code,item])=>[item.name,[code,'EEA 历史汇总 · Greenpeace Investigativ','https://github.com/gpinvestigativ/EEA-CO2-emissions-passenger-cars']])),
  马来西亚:['MYS','马来西亚 JPJ · 车辆注册明细','https://data.gov.my/data-catalogue/registration_transactions_car'],
  英国:['GBR','英国交通部 · VEH0270',data.ukFile]
}
export function registrationAnswer(country,question,prior={}){
  const marketId=Object.keys(markets).find(k=>markets[k].name===country)
  if(marketId&&!question.includes('加州')){
    const years=question.match(/20\d{2}/g)||[]
    const y=years[0]||'2026'
    if((marketId!=='UK'||+y>=2026)&&(+y>=2025||!Object.hasOwn(sources,country))){
      const gap=text=>({model_used:false,gaps:[text]})
      const m=question.match(/(\d{1,2})\s*月|20\d\d-(\d{2})/)
      const quarter=question.match(/(?:Q|第?)([一二三四1-4])季度|Q([1-4])/i)
      const qn=quarter?.[1]||quarter?.[2]
      if(years.length>1||/同比|增长|预测|政策|去年|进口|半年|集中度|HHI|CR[35]|渗透率|环比|明年|上月|至|[–~]/i.test(question)||(/全年/.test(question)&&y==='2026'))
        return gap('仅支持单个已披露统计期内的品牌与车型比较。部分品牌未细分，无法可靠计算集中度或全年趋势。')
      const key=m?y+'-'+(m[1]||m[2]).padStart(2,'0'):qn?y+'-Q'+(Number(qn)||' 一二三四'.indexOf(qn)):years.length?y:periods(marketId)[0]
      const r=batch(marketId,key)
      if(!r)return gap(country+'没有该期品牌明细。最新可查 '+batch(marketId,periods(marketId)[0]).period+'。')
      const q=Object.entries(aliases).reduce((s,[cn,en])=>s.replaceAll(cn,en),question.toUpperCase())
      const selected=r.ranking.filter(x=>q.includes(x.brand.toUpperCase()))
      const missing=Object.entries(aliases).filter(([cn,en])=>question.includes(cn)&&!selected.some(x=>x.brand.toUpperCase()===en)).map(([cn])=>cn)
      if(!selected.length&&(/[A-Z]{2,}/.test(q.replace(/BEV|EV/g,''))||missing.length))return gap(country+' '+r.period+' 未匹配到指定品牌，未披露不能视为零。')
      const list=/车型/.test(question)?r.models.filter(x=>x.model&&(!selected.length||selected.some(b=>x.brand===b.brand))):selected.length?selected:r.ranking
      if(!list.length)return gap('该期没有对应车型明细，不能推断其数量为零。')
      return {model_used:false,assessment:{basis:'registration',conclusion:country+' '+r.period+' 纯电'+r.unit+'共 '+fmt(r.total)+' 辆。已披露记录中，'+list.slice(0,5).map(x=>x.brand+' '+(x.model||'')+' '+fmt(x.n)+' 辆（'+r.pct(x.n)+'）').join('、'),rationale:r.note,limitations:['各地销量与注册量口径有别。',...(missing.length?[missing.join('、')+' 未单列。']:[])],source_ids:['coverage']},evidence:[{id:'coverage',title:r.source,url:r.url}]}
    }
  }
  const entry=question.includes('加州')&&(!country||country==='美国')?recent['US-CA']:country==='新加坡'?recent.SGP:null
  if(entry){
    const {name,period,unit,note,source,url,rows,total}=entry
    const gap=text=>({model_used:false,gaps:[name+'仅提供 '+period+' 纯电'+unit+'。'+text]})
    if(/同比|增长|预测|全年|季度|半年|月|进口|去年|政策/.test(question)||[...question.matchAll(/20\d{2}/g)].some(m=>m[0]!=='2026'))return gap(note)
    if(name==='新加坡'&&/车型|销量/.test(question)||name==='美国加州'&&/注册量|渗透率/.test(question))return gap(note)
    const r=compare({'2026':[total||0,rows]},'2026')
    const q=Object.entries(aliases).reduce((s,[cn,en])=>s.replaceAll(cn,en),question.toUpperCase())
    const selected=r.ranking.filter(b=>q.includes(b.brand.toUpperCase()))
    if(!selected.length&&/[A-Z]{2,}/.test(q.replace(/HHI|CR3|CR5|BEV/g,'')))return gap('未匹配到该品牌。')
    const list=/车型/.test(q)?r.models.filter(m=>!selected.length||selected.some(b=>b.brand===m.brand)):selected.length?selected:r.ranking
    return {model_used:false,assessment:{basis:'registration',conclusion:name+' '+period+' 纯电'+unit+'共 '+fmt(r.ev)+' 辆。'+list.slice(0,5).map(x=>x.brand+' '+(x.model||'')+' '+fmt(x.n)+' 辆（'+pct(x.n/r.ev*100)+'）').join('、'),rationale:'品牌集中度 HHI '+r.hhi+'，前三品牌占 '+pct(r.cr3)+'。'+(total?'纯电注册占比 '+pct(r.penetration)+'。':''),limitations:[note],source_ids:['recent']},evidence:[{id:'recent',title:source,url}]}
  }
  if(!Object.hasOwn(sources,country))return {gaps:['请写明品牌注册页中支持的一个市场。'],model_used:false}
  const [code,title,url]=sources[country]
  const series=archive[code]?.series??data[code],latest=Object.keys(series).sort().at(-1)
  const years=question.match(/(?:19|20)\d{2}/g)||[]
  const year=years[0]||prior.year||latest.slice(0,4)
  const unavailable=msg=>({gaps:[msg],model_used:false})
  if(years.length>1||/月份|\d\s*月|季度|半年|去年|前年|今年|预测|税|政策|原因|建议|为什么|销量|进口|插混|燃油|价格|明年/.test(question))
    return unavailable('本地查询支持单个年份的纯电注册数据和上年同期对比。请指定一个年份，其他分析请关闭注册数据问答。')
  if(Object.keys(sources).some(c=>country!==c&&question.includes(c)))
    return unavailable('请每次只查询一个注册市场。')
  const r=compare(series,year)
  if(!r.keys.length||!r.ev)return unavailable(country+' '+year+' 年没有可分析的纯电注册记录。最新数据截至 '+latest+'。')
  const period=country+' '+year+(code==='MYS'&&r.keys.length<12?' 年 1–'+r.keys.length+' 月':' 年')
  const names=new Set(Object.values(series).flatMap(p=>p[1].map(x=>x[0])))
  const q=Object.entries(aliases).reduce((s,[cn,en])=>s.replaceAll(cn,' '+en+' '),question.toUpperCase())
  const matched=[...names].filter(name=>(' '+q.replace(/[^A-Z0-9]+/g,' ')+' ').includes(' '+name.toUpperCase()+' '))
  const general=/市场整体|全市场|哪个品牌|哪些品牌|品牌排名|品牌份额排名|集中度|HHI|CR[35]|增长来自|增长贡献/.test(q)
  const follow=/^(那|它|该品牌|这家|同比|车型|排名|份额|[12]\d{3})/.test(question.trim())
  const selected=matched.length?matched:follow&&!general?(prior.selected||[]):[]
  if(!matched.length&&/[A-Z]{2,}/.test(q.replace(/HHI|CR3|CR5|BEV/g,'')))
    return unavailable('未匹配到登记品牌，请使用决策实验室中的品牌名称。')
  if(!selected.length&&!general&&!/注册|渗透率|车型|增长|份额|同比|排名/.test(question))
    return unavailable('可查询纯电注册量、品牌份额、车型排名和市场集中度。请用登记品牌名，例如 BYD。')
  const ranks=selected.map(b=>r.ranking.findIndex(x=>x.brand===b))
  if(ranks.includes(-1))return unavailable(period+' 未找到 '+selected[ranks.indexOf(-1)]+' 的纯电注册记录。')
  const first=r.ranking[0]
  const conclusion=selected.length?rankText():period+'纯电注册 '+fmt(r.ev)+' 辆，占全部注册的 '+pct(r.penetration)+'。'+
    (r.growth==null?'':'同比'+(r.growth>=0?'增长':'下降')+pct(Math.abs(r.growth))+'。')+
    first.brand+' 居首，份额 '+pct(first.share)+'。'
  function rankText(){
    return period+'，'+ranks.map(i=>{
      const row=r.ranking[i],before=r.prev?.ranking.find(x=>x.brand===row.brand)
      const diff=before?row.n-before.n:null
      return row.brand+' 注册 '+fmt(row.n)+' 辆，份额 '+pct(row.share)+'，排名第 '+(i+1)+
        (diff==null?'（无可比同期记录）':diff===0?'，同比持平':'，同比'+(diff>0?'增加':'减少')+fmt(Math.abs(diff))+' 辆（'+pct(Math.abs(diff)/before.n*100)+'）')
    }).join('。')+'。'
  }
  const summary=['前三品牌份额 '+pct(r.cr3)+'，前五品牌份额 '+pct(r.cr5)+'，HHI 为 '+fmt(r.hhi)+'。']
  if(r.driver){
    const rest=r.ev-r.prev.ev-r.driver.delta
    summary.push('同比增量最大的是 '+r.driver.brand+'，增加 '+fmt(r.driver.delta)+' 辆，其他品牌合计净变化 '+fmt(rest)+' 辆。')
  }
  const top=selected.length||/车型/.test(question)
  const groups=selected.length?selected:[null]
  for(const b of groups){
    const list=top?r.models.filter(x=>!b||x.brand===b):r.ranking
    summary.push((b||'全市场')+(top?' 主要车型为 ':' 主要品牌为 ')+list.slice(0,5).map(x=>(top?(b?'':x.brand+' ')+x.model:x.brand)+' '+fmt(x.n)+' 辆').join('、')+'。')
  }
  return {model_used:false,registration:{year,selected},assessment:{basis:'registration',conclusion,rationale:summary.join(' '),
    limitations:[...(archive[code]?['历史档案，2019 年为初步数据，不能代表当前竞争格局。']:[]),'按登记品牌统计，份额分母为同期纯电注册量。注册不等于销售或进口。'],source_ids:[code]},
    evidence:[{id:code,title,url}]}
}
