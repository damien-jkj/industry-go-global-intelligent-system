import catalog from './globalMarkets.json'
import {ref,watch,reactive,provide} from 'vue'
import {api,backendMode} from './api'
import {scenarioText} from './forecastV2'
import {money,growthText} from './trade'

function briefing(study){
 const [lead,...others]=study.items
 if(!lead)return '可比样本不足，请放宽筛选条件。'
 const pct=x=>(x*100).toFixed(1)+'%'
 const lines=[`建议把首轮调研放在${lead.name}。按${study.plan.year}年的进口数据，${lead.name}的纯电乘用车进口额为${money(lead.total)}，近三年复合增速为${pct(lead.cagr)}，其中来自中国的进口额占当年总额的${pct(lead.share)}。`]
 if(others.length){
  const alternatives=[['total','进口规模',money],['cagr','三年复合增速',pct],['share','中国来源占比',pct]]
  let compared=false
  for(const [field,label,fmt] of alternatives){
   const other=others.reduce((a,b)=>a[field]>=b[field]?a:b)
   if(other[field]<=lead[field]||fmt(other[field])===fmt(lead[field]))continue
   lines.push(`如果企业更看重${label}，建议同时约谈${other.name}的经销商。这项指标上，${other.name}为${fmt(other[field])}，高于${lead.name}的${fmt(lead[field])}。两地应使用相同车型和报价询价，再比较经销商愿意承诺的首批订单量。`)
   compared=true
   break
  }
  if(!compared)lines.push(`可将综合排名第二的${others[0].name}作为对照。两地进口规模分别为${money(lead.total)}和${money(others[0].total)}，建议比较同一车型的渠道报价与售后投入，再决定试销地点。`)
 }
 const risk=lead.small_base?'早期进口规模较小，增速可能被低基数放大。应先核对增长是否来自持续订单。':lead.sensitive?`更换评估偏好后，${lead.name}的名次在第${lead.best}至第${lead.worst}之间变化。建议先明确规模与增长哪个更重要，再决定是否安排实地考察。`:lead.reliability?.months<12?`全年只有${lead.reliability.months}个月可核对，暂时无法确认采购是否集中在个别月份。`:'进口额可能包含转口贸易，不能直接推算当地零售需求。'
 lines.push(risk+'请当地合作方提供同期新车注册量和库存周转记录。若进口增长主要转化为库存，建议暂缓铺货。')
 return lines.join('\n\n')
}

export function setupWorkspace(user,tab,navigate){
 const briefScope=ref(null),study=ref(null)
 const repairPlan=ref(null),data=ref(null),library=ref([]),note=ref(null),problem=ref(''),question=ref(''),request=ref(null),filter=ref(null),focus=ref(null)
 const countryRequest=ref(null),reportType=ref('trade')
 function supportsCountry(code){return Object.hasOwn(catalog,code)}
 function openCountry(code,year){
  if(!supportsCountry(code))return
  countryRequest.value={country:catalog[code].name,year,code,from:tab.value}
  navigate('国别分析')
 }
 let epoch=0
 async function refresh(){
  const id=++epoch
  problem.value=''
  if(!backendMode){problem.value='离线模式仅提供本地快照。';return}
  await Promise.all([['trade/overview',data],['notebooks',library]].map(async ([path,target])=>{
   try{const response=await api.get('/decision/'+path);if(id===epoch)target.value=response.data}
   catch{if(id===epoch)problem.value='数据或报告服务未连接，请重启新版后端。'}
  }))
 }
 watch(user,u=>{
  countryRequest.value=null;reportType.value='trade'
  epoch++
  briefScope.value=null;study.value=null;repairPlan.value=null;data.value=null;library.value=[];note.value=null;question.value='';request.value=null;filter.value=null;focus.value=null
  if(u)refresh()
 })
 function ask(text,study=null,local=''){
  request.value={text,study,local}
  navigate('AI 智能问答')
 }
 function assess(plan){filter.value={...plan};navigate('评估')}
 function inspect(code,year){focus.value={code,year};navigate('决策实验室')}
 function draft(study,text='',title=''){
  reportType.value='trade'
  const parts=[],bars={}
  if(study){
   const p=study.plan
   title ||= p.year+' 年'+p.region+'纯电乘用车进口机会评估'
   parts.push(text?'研究解读':'调研建议',text||briefing(study),'','研究范围',p.year+' 年 · '+p.region+' · '+p.profile+'偏好 · '+study.eligible+' 个可比市场',
    '最低进口额 '+money(p.minimum)+[p.growing&&'进口增长',p.declining&&'进口下降',p.falling&&'中国份额下降',p.rising&&'中国份额上升',p.competition&&'来源集中度'].filter(Boolean).map(x=>' · '+x).join(''),
    '', '量化排名')
   for(const x of study.items){
    bars[x.name]=x.total
    parts.push(x.rank+'. '+x.name+'　'+x.score+' 分（偏好名次 '+x.best+'–'+x.worst+'）　'+x.segment+(x.small_base?' · 小基数':'')+(x.sensitive?' · 偏好敏感':'')+(x.pareto?' · 前沿':''),
     '进口 '+money(x.total)+' · 同比 '+growthText(x.growth)+' · 三年复合增速 '+growthText(x.cagr)+' · 中国来源 '+(100*x.share).toFixed(1)+'% · 来源 HHI '+(x.hhi??'缺报'))
    if(x.reliability)parts.push('数据质量 '+x.reliability.score+'/100 · 月度覆盖 '+x.reliability.months+'/12 '+(x.reliability.warnings||[]).join('、'))
    if(x.backtest)parts.push('2025 下半年回测 WAPE '+x.backtest.wape+'%，上月值基线 '+x.backtest.baseline+'%。')
   }
   parts.push('','评价方法','熵权 TOPSIS · '+Object.entries(study.weights).map(([k,v])=>k+' '+(100*v).toFixed(1)+'%').join(' / '),
    '各市场按进口规模和增速聚类。不同偏好下名次可能变化。进口额不能代替销量。','UN Comtrade · HS 870380 · '+study.version,'https://comtradeplus.un.org/')
  }
  if(study?.predictions)parts.push('',scenarioText(study))
  if(text&&!study)parts.push(text)
  briefScope.value=study?.items?.length?{plan:study.plan,version:study.version}:null
  note.value={title:title.slice(0,145),body:parts.join('\n').trim(),bars}
  navigate('出海分析报告')
 }
 async function open(id){
  const owner=user.value
  try{const r=await api.get('/decision/notebooks/'+id);if(owner===user.value){reportType.value='trade';briefScope.value=null;note.value={...r.data,id};navigate('出海分析报告')}}
  catch{if(owner===user.value)problem.value='报告读取失败，请检查当前登录状态。'}
 }
 const w=reactive({briefScope,study,countryRequest,reportType,supportsCountry,openCountry,repairPlan,data,library,note,question,problem,request,filter,focus,refresh,ask,assess,inspect,draft,open,navigate})
 provide('workspace',w)
 return w
}
