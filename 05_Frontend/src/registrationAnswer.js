import {compare} from './registrations.js'
import data from './registrationMarket.json'
const fmt=n=>n.toLocaleString('en-US')
const pct=n=>n.toFixed(2)+'%'
const aliases={'比亚迪':'BYD','特斯拉':'TESLA','宝腾':'PROTON','宝马':'BMW','大众':'VOLKSWAGEN','小鹏':'XPENG','极氪':'ZEEKR','奔驰':'MERCEDES BENZ'}
const sources={
  马来西亚:['MYS','马来西亚 JPJ · 车辆注册明细','https://data.gov.my/data-catalogue/registration_transactions_car'],
  英国:['GBR','英国交通部 · VEH0270',data.ukFile]
}
export function registrationAnswer(country,question,prior={}){
  const [code,title,url]=sources[country]
  const series=data[code],latest=Object.keys(series).sort().at(-1)
  const years=question.match(/(?:19|20)\d{2}/g)||[]
  const year=years[0]||prior.year||latest.slice(0,4)
  const unavailable=msg=>({gaps:[msg],model_used:false})
  if(years.length>1||/月份|\d\s*月|季度|半年|去年|前年|今年|预测|税|政策|原因|建议|为什么|销量|进口|插混|燃油|价格|明年/.test(question))
    return unavailable('本地查询支持单个年份的纯电注册数据和上年同期对比。请指定一个年份，其他分析请关闭注册数据问答。')
  if(Object.keys(sources).some(c=>country!==c&&question.includes(c)))
    return unavailable('请在顶部选择对应市场后重新提问。')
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
    limitations:['按登记品牌统计，份额分母为同期纯电注册量。注册不等于销售或进口。'],source_ids:[code]},
    evidence:[{id:code,title,url}]}
}
