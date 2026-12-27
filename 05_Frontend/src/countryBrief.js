// Build a research note from the exact market/year shown in the chart.
export function countryBrief(data,country,mode){
 const market=data?.markets.find(m=>m.country===country)
 if(!market)return null
 const lines=[],sources=new Set()
 const number=n=>n.toLocaleString('zh-CN',{maximumFractionDigits:4})
 market.cells.forEach((cell,i)=>{
  if(!cell)return
  const [name,unit]=data.fields[i]
  const prior=market.history?.[i]?.find(p=>p.year===data.year-1)
  let text=name+'　'+(cell.conflict||cell.value==null?'口径待核对':number(cell.value)+unit)
  if(!cell.conflict&&cell.value!=null&&prior?.value!=null&&!prior.conflict){
   text+='（上年 '+number(prior.value)+unit+'）'
   for(const r of prior.items)sources.add(r.origin+' · '+r.id)
  }
  lines.push(text+'　'+cell.verdict)
  for(const r of cell.items)sources.add(r.origin+' · '+r.id)
 })
 if(!lines.length)return null
 return {title:country+' '+data.year+' 年新能源汽车市场简报',
  text:[country+' · '+data.year+' 年 · '+mode,'','市场指标',...lines,'',
  '统计口径','各项指标按来源统计范围列示。整车销量、进口额与新车注册量不能互相替代。','',
  '来源与资料编号',...sources].join('\n')}
}
