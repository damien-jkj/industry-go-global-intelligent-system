import catalog from './globalMarkets.json'
import {ref,watch,reactive,provide} from 'vue'
import {api,backendMode} from './api'
import {money} from './trade'

export function setupWorkspace(user,tab,navigate){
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
  repairPlan.value=null;data.value=null;library.value=[];note.value=null;question.value='';request.value=null;filter.value=null;focus.value=null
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
   parts.push('研究范围',p.year+' 年 · '+p.region+' · '+p.profile+'偏好 · '+study.eligible+' 个可比市场',
    '最低进口额 '+money(p.minimum)+[p.growing&&'进口增长',p.declining&&'进口下降',p.falling&&'中国份额下降',p.rising&&'中国份额上升',p.competition&&'来源集中度'].filter(Boolean).map(x=>' · '+x).join(''),
    '', '调研建议',study.items.length?'按当前条件优先核查'+study.items[0].name+'的来源结构与需求持续性。排名用于确定调研顺序，不能直接推断盈利。':'可比样本不足。','', '量化排名')
   for(const x of study.items){
    bars[x.name]=x.total
    parts.push(x.rank+'. '+x.name+'　'+x.score+' 分（偏好名次 '+x.best+'–'+x.worst+'）　'+x.segment+(x.small_base?' · 小基数':'')+(x.sensitive?' · 偏好敏感':'')+(x.pareto?' · 前沿':''),
     '进口 '+money(x.total)+' · 三年复合增速 '+(100*x.cagr).toFixed(1)+'% · 中国来源 '+(100*x.share).toFixed(1)+'% · 来源 HHI '+(x.hhi??'缺报'))
    if(x.reliability)parts.push('数据质量 '+x.reliability.score+'/100 · 月度覆盖 '+x.reliability.months+'/12 '+(x.reliability.warnings||[]).join('、'))
    if(x.backtest)parts.push('2025 下半年回测 WAPE '+x.backtest.wape+'%，上月值基线 '+x.backtest.baseline+'%。')
   }
   parts.push('','评价方法','熵权 TOPSIS · '+Object.entries(study.weights).map(([k,v])=>k+' '+(100*v).toFixed(1)+'%').join(' / '),
    '各市场按进口规模和增速聚类。不同偏好下名次可能变化。进口额不能代替销量。','UN Comtrade · HS 870380 · '+study.version,'https://comtradeplus.un.org/')
  }
  if(text)parts.push('',text)
  note.value={title:title.slice(0,145),body:parts.join('\n').trim(),bars}
  navigate('出海分析报告')
 }
 async function open(id){
  const owner=user.value
  try{const r=await api.get('/decision/notebooks/'+id);if(owner===user.value){reportType.value='trade';note.value={...r.data,id};navigate('出海分析报告')}}
  catch{problem.value='报告读取失败，请检查当前登录状态。'}
 }
 const w=reactive({countryRequest,reportType,supportsCountry,openCountry,repairPlan,data,library,note,question,problem,request,filter,focus,refresh,ask,assess,inspect,draft,open,navigate})
 provide('workspace',w)
 return w
}
