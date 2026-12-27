export const years=Array.from({length:9},(_,i)=>2017+i)
export const money=v=>v==null?'—':(Math.abs(v)>=1e8?(v/1e8).toFixed(2)+' 亿':Math.abs(v)>=1e4?(v/1e4).toFixed(2)+' 万':v.toFixed(2))+'美元'
export const growthText=value=>Number.isFinite(value)?(value>0?'+':'')+(value*100).toFixed(1)+'%':'—'
export const percent=v=>v==null?'—':v.toFixed(2)+'%'
const minus=(x,y)=>x==null||y==null?null:x-y
const ratio=(x,y)=>x==null||!y?null:100*x/y
export function measure(series,year){
  const [total=null,raw=null]=series[year]||[]
  const [prev,prevCN]=series[year-1]||[]
  const cn=raw!=null&&total!=null&&raw<=total?raw:null
  const share=ratio(cn,total),delta=minus(total,prev)
  const change=minus(share,prevCN<=prev?ratio(prevCN,prev):null)
  const base=series[year-3]?.[0]
  const cagr=base>0&&total!=null?100*((total/base)**(1/3)-1):null
  return {total,cn,share,delta,change,cagr,growth:ratio(delta,prev),cnDelta:minus(cn,prevCN<=prev?prevCN:null)}
}
export function baseline(series,year){
  const v=Array.from({length:6},(_,i)=>series[year-5+i]?.[0])
  if(v.some(x=>x==null)||!v.slice(-3).some(Boolean))return null
  const sum=a=>a.reduce((s,x)=>s+x,0)
  return [['上年值',a=>a.at(-1)],['三年均值',a=>sum(a.slice(-3))/3]].map(([name,fn])=>{
    const errors=[3,4,5].map(i=>Math.abs(fn(v.slice(0,i))-v[i]))
    return {name,value:fn(v),wape:100*sum(errors)/sum(v.slice(-3))}
  }).sort((a,b)=>a.wape-b.wape)[0]
}
export function signal(r){
  if(r.delta>0&&r.change>0)return 'up'
  if(r.delta>0&&r.change<0)return 'down'
  if(r.delta<0&&r.change>0)return 'counter'
  return ''
}
export function rows(markets,year){
  return Object.entries(markets).map(([code,[name,region,x,y,series]])=>({code,name,region,x,y,series,...measure(series,year)}))
}
export function rank(list,key){
  return list.filter(r=>r[key]!=null).sort((a,b)=>b[key]-a[key]||a.code.localeCompare(b.code))
}
export function insight(r,year){
  if(r.total==null)return r.name+' '+year+' 年未报告进口总额，无法计算份额。'
  let s=r.name+' '+year+' 年进口 '+money(r.total)+(r.growth==null?'':'，同比'+(r.growth<0?'下降':'增长')+percent(Math.abs(r.growth)))+'。'
  if(r.share==null)return s+'中国来源占比暂无可比数据。'
  s+='其中来自中国的进口额为 '+money(r.cn)+'，占 '+percent(r.share)+'。'
  if(r.change!=null)s+='占比较上年'+(r.change<0?'下降':'上升')+Math.abs(r.change).toFixed(2)+' 个百分点。'
  if(r.delta>0&&r.cnDelta<0)s+='整体进口增加，但从中国进口的金额下降。'
  return s
}
export function tradeAnswer(markets,country,q,prior){
  q=q.replaceAll('印尼','印度尼西亚')
  const dates=q.match(/(?:19|20)\d\d/g)||[]
  const year=Number(dates[0]||prior?.year||2025)
  const gaps=msg=>({model_used:false,gaps:[msg]})
  if(!years.includes(year)||dates.length>1||/季度|月|半年|预测|明年|今年|去年|辆|关税|销量|品牌|注册|出口额|价格|为什么/.test(q))
    return gaps('请选择 2017—2025 中的单个年份，查询进口额、同比或中国来源占比。')
  const list=rows(markets,year)
  const named=list.filter(r=>(q.includes(r.name)&&!list.some(t=>t.name!==r.name&&t.name.includes(r.name)&&q.includes(t.name)))||new RegExp('\\b'+r.code+'\\b','i').test(q))
  const global=/全球|哪些市场|哪些国家/.test(q)
  const key=/占比|份额/.test(q)?'share':/增量|增加最多/.test(q)?'delta':/增速|增长率/.test(q)?'growth':/来自中国|从中国|中国来源/.test(q)?'cn':'total'
  const labels={total:'进口总额',cn:'中国来源进口额',delta:'进口额增量',growth:'进口额增速',share:'中国来源占比'}
  const growth=/进口(?:额)?(?:同比)?(?:增长|上升|增加)/.test(q)
  const declining=/进口(?:额)?(?:同比)?(?:下降|减少)/.test(q)
  const risingShare=/(占比|份额)(?:同比)?(上升|增加|提高|增长)/.test(q)
  const fallingShare=/(占比|份额)(?:同比)?(下降|减少|降低)/.test(q)
  const conditions=[growth&&'进口增长',declining&&'进口下降',risingShare&&'中国来源占比上升',fallingShare&&'中国来源占比下降'].filter(Boolean)
  const eligible=global?list.filter(r=>(!growth||r.delta>0)&&(!declining||r.delta<0)&&(!risingShare||r.change>0)&&(!fallingShare||r.change<0)):list
  const sorted=rank(eligible,key)
  const chosen=named.length?named:list.filter(r=>prior?.codes?.length?prior.codes.includes(r.code):r.name===country)
  if(!global&&!chosen.length)return gaps('当前市场没有覆盖。可查询全球进口额排名。')
  if(!global&&chosen.length===1&&chosen[0].total==null)return gaps(insight(chosen[0],year))
  if(global&&!sorted.length)return gaps('缺少可比年度，请选择其他年份。')
  const result=global?sorted.slice(0,5):chosen
  const conclusion=global?year+' 年'+(conditions.length?'筛选「'+conditions.join('、')+'」，':'')+'按'+labels[key]+'排序，覆盖 '+sorted.length+' 个市场。排名靠前的有 '+result.map(r=>r.name+' '+(['growth','share'].includes(key)?percent(r[key]):money(r[key]))).join('、')+'。':result.map(r=>insight(r,year)).join(' ')
  return {model_used:false,trade:{year,codes:global?[]:chosen.map(r=>r.code)},assessment:{basis:'trade',conclusion,
    rationale:global?'按进口方报告值降序排列。缺报不按零处理，较小的基数可能放大增速。':result.map(r=>r[key]==null?r.name+' 缺少可比数据':r.name+' 的'+labels[key]+'在 '+sorted.length+' 个可比市场中排名第 '+(sorted.indexOf(r)+1)).join('。'),
    limitations:['HS 870380，按当年美元计。进口额包含价格和数量变化，中国来源不等于中国品牌。'],source_ids:['trade']},
    evidence:[{id:'trade',title:'UN Comtrade · HS 870380',url:'https://comtradeplus.un.org/'}]}
}
