<script setup>
import {computed,ref,onBeforeUnmount,nextTick} from 'vue'
import {countryNames} from './countries'
import {api} from './api'
import * as echarts from 'echarts/core'
import {BarChart} from 'echarts/charts'
echarts.use([BarChart])
const props=defineProps({mode:String,data:Object,admin:Boolean,changed:Boolean,scan:Object})
const emit=defineEmits(['point','reload'])
const question=ref('近五年各国电动汽车销量趋势如何？'),result=ref(null),error=ref('')
const dual=ref(false),iea=ref(true)
const running=ref(false),logs=ref([]),stop=ref(false),dirty=ref(false)
const tools=computed(()=>{
 const ids=[0,1,4,5]
 if(!dual.value&&props.data.fields.length>6)ids.push(6)
 if(!dual.value&&iea.value)ids.push(2)
 if(props.scan.countries.includes('马来西亚'))ids.push(3)
 const missing=k=>props.data.markets.filter(m=>(k!==3||m.country==='马来西亚')&&!m.cells[k]).length
 return ids.sort((a,b)=>missing(b)-missing(a))
})
let disposed=false,chart,observer
function clear(){observer?.disconnect();chart?.dispose();chart=null}
onBeforeUnmount(()=>{disposed=true;stop.value=true;clear()})
const gaps=computed(()=>tools.value.map(k=>({
 k,countries:props.data.markets.filter(m=>!m.cells[k]&&(k!==3||m.country==='马来西亚')).map(m=>m.country)
})).filter(x=>x.countries.length))
async function collect(onlyMissing=false){
 const plan=onlyMissing?gaps.value:tools.value.map(k=>({k,countries:k===3?['马来西亚']:[...props.scan.countries]}))
 const targetYear=props.data.year
 const verify=dual.value
 running.value=true;stop.value=false;logs.value=[]
 for(const {k,countries} of plan){
  if(stop.value||disposed||props.changed)break
  const row={label:(k===6?'UN Comtrade':k===2?'IEA':k===3?'JPJ':'OWID')+' · '+props.data.fields[k][0],text:'下载并校验中…'}
  logs.value.push(row)
  const current=logs.value.at(-1)
  try{
   const {data:r}=await api.post('/decision/statistics/'+k+(verify?'/verify':''),{countries,industry:props.scan.industry,...(onlyMissing?{target_year:targetYear}:{})},{timeout:60000+60000*Math.ceil(props.scan.countries.length/6)})
   current.text='新增 '+r.added+' 条 · 已有相同值 '+r.skipped+' 条 · 冲突 '+r.conflicts.length+' 条'
   if(r.absent?.length)current.text+=' · 来源未提供 '+r.absent.length+' 国'
   if(!r.added&&!r.skipped&&!r.conflicts.length&&!r.absent?.length)current.text='来源无可写入数据'
   current.conflicts=[...r.conflicts];if(r.absent?.length)current.conflicts.push('缺报或不覆盖 · '+r.absent.join('、'))
   if(verify && !r.checks?.length)current.conflicts.push('所选国家无完整年度数据，未调用模型')
   for(const a of r.checks||[]){
    current.conflicts.push(a.country+' · '+(a.warning||'')+(a.accepted?'双审通过':'暂缓写入')+' · '+a.reviews.map(x=>x.provider+'（'+(x.passed===null?'异常':x.passed?'通过':'存疑')+'）'+x.reason).join(' / '))
   }
   if(r.added)dirty.value=true
  }catch(e){if(e.response?.status===503){current.text=e.response.data.detail;break}current.text=e.response?.status===502?'下载或校验失败，未写入':'请求未确认，请重新扫描核对';if([401,403,404].includes(e.response?.status))break}
 }
 running.value=false
}
async function analyze(){
 clear();error.value='';result.value=null
 const q=question.value.trim()
 const k=/进口额|进口金额/.test(q)&&props.data.fields.length>6?6:/充电/.test(q)?2:/注册/.test(q)?3:/在用|保有/.test(q)?(/占|份额|比例|渗透/.test(q)?5:4):/渗透|占比|份额|比例/.test(q)?1:/销量|销售|卖出/.test(q)?0:null
 if(k===null){error.value='请指定销量、渗透率、保有量、注册量、进口额或充电接口。';return}
 const [name,unit]=props.data.fields[k]
 const named=[...countryNames,'印尼'].filter(c=>(c==='印度'?q.replaceAll('印度尼西亚',''):q).includes(c)).map(c=>c==='印尼'?'印度尼西亚':c)
 if(named.some(c=>!props.scan.countries.includes(c))){error.value='请先在上方选择提到的国家并重新扫描。';return}
 const markets=props.data.markets.filter(m=>!named.length||named.includes(m.country))
 const dates=[...q.matchAll(/20\d{2}/g)].map(m=>+m[0])
 const end=dates.at(-1)??(q.includes('去年')?new Date().getFullYear()-1:props.data.year)
 if(end>props.data.year||dates[0]>end){error.value='请检查起止年份或调高统计年度。';return}
 const n=q.match(/近\s*(\d+|三|五|十)\s*年/)?.[1]
 const start=dates.length>1?dates[0]:Math.max(2000,end-(({三:3,五:5,十:10}[n]||Number(n)||5)-1))
 const trend=!!n||dates.length>1||/趋势|走势|历年/.test(q)
 const growth=/增速|同比|增长率|增长最快/.test(q)
 const years=Array.from({length:trend?end-start+1:1},(_,i)=>trend?start+i:end)
 const list=markets.map(m=>{
  const history=m.history[k]
  const points=years.map(y=>{
   const p=history.find(x=>x.year===y),prev=history.find(x=>x.year===y-1)
   if(p?.value==null)return null
   if(!growth)return {value:p.value,p}
   if(prev?.value==null||prev.items[0].coverage!==p.items[0].coverage||(!prev.value&&unit!=='%'))return null
   return {value:+(unit==='%'?p.value-prev.value:100*(p.value/prev.value-1)).toFixed(2),p,prev}
  })
  return {country:m.country,points,last:points.at(-1)?.value}
 })
 const suffix=growth?(unit==='%'?'个百分点':'%'):unit
 const sorted=list.filter(m=>m.last!=null).sort((a,b)=>b.last-a.last)
 const missing=list.filter(m=>m.last==null).map(m=>m.country)
 const metric=name+(growth?(unit==='%'?'同比变化':'同比增速'):'')
 const leader=sorted.filter(m=>m.last===sorted[0].last).map(m=>m.country).join('、')
 const lowest=/最低|最少|最小|最慢/.test(q)
 if(lowest)sorted.reverse()
 const winner=lowest?sorted.filter(m=>m.last===sorted[0].last).map(m=>m.country).join('、'):leader
 let conclusion=sorted.length?end+' 年'+(sorted.length>1?'可比市场中，'+winner+'的'+metric+(lowest?'最低，为':'最高，为'):winner+'的'+metric+'为')+sorted[0].last.toLocaleString('zh-CN')+suffix+'。':'本年度没有可比值。'
 if(trend&&!growth&&years.length>1){
  const changes=sorted.filter(m=>m.points[0]&&m.points[0].p.items[0].coverage===m.points.at(-1).p.items[0].coverage)
   .map(m=>({country:m.country,delta:m.last-m.points[0].value})).sort((a,b)=>b.delta-a.delta)
  const best=changes[0]
  if(best&&best.delta>0)conclusion+='与 '+start+' 年相比，'+best.country+'增加 '+Number(best.delta.toFixed(3)).toLocaleString('zh-CN')+(unit==='%'?' 个百分点':' 辆')+'。'
 }
 if(growth&&unit!=='%'&&sorted.length)conclusion+='基期较小时增速可能较高，请同时核对绝对量。'
 if(!list.some(m=>m.points.some(Boolean))){error.value='没有足够的同口径数据，请调整年度或指标。同比需要连续两年数据。';return}
 result.value={title:(trend?years[0]+'–':'')+end+' 年 · '+metric,conclusion,missing,unit:suffix,rows:sorted}
 await nextTick()
 if(disposed)return
 const el=document.querySelector('.ev-agent-plot')
 chart=echarts.init(el,null,{renderer:'svg'})
 observer=new ResizeObserver(()=>chart?.resize());observer.observe(el)
 const cats=trend?years.map(String):sorted.map(m=>m.country)
 chart.setOption({color:['#12658b','#12977d','#dd7823','#6554a6','#ad4969','#7e913a'],tooltip:{trigger:'axis',renderMode:'richText'},legend:{show:trend,bottom:0,type:'scroll'},grid:{left:10,right:25,top:24,bottom:50,containLabel:true},xAxis:{type:'category',data:cats,axisLabel:{interval:trend?'auto':0,rotate:trend?0:25}},yAxis:{type:'value'},series:trend?list.map(m=>({name:m.country,type:'line',data:m.points.map(p=>p?.value??null)})):[{name:metric,type:'bar',barMaxWidth:50,data:sorted.map(m=>m.last)}]})
 chart.on('click',p=>{
  const m=trend?list[p.seriesIndex]:sorted[p.dataIndex]
  const v=trend?m.points[p.dataIndex]:m.points[0]
  if(v)emit('point',m.country,k,v.p,v.p.year)
 })
}
</script>
<template>
<section v-show="mode==='ask'" class="lab-agent">
<h3>可视化分析 Agent</h3>
<p>按当前扫描范围在本地识别指标和年份，自动选择图表。统计截止到 {{data.year}} 年。</p>
<form @submit.prevent="analyze"><input v-model="question" aria-label="图表问题" maxlength="160"><button :disabled="changed">生成分析</button></form>
<div class="examples"><button v-for="q in ['近五年各国电动汽车销量趋势如何？','哪个国家的销量同比增速最高？','比较各国新车渗透率','比较各国电动汽车保有量']" :key="q" :disabled="changed" @click="question=q;analyze()">{{q}}</button></div>
<p v-if="error" role="alert">{{error}}</p>
<div v-if="result"><h4>{{result.title}}（{{result.unit}}）</h4><b>{{result.conclusion}}</b>
<p v-if="result.missing.length">当年缺少可比数据，已排除{{result.missing.join('、')}}。</p></div>
<div class="ev-agent-plot" :style="{height:result?'300px':'0',overflow:'hidden'}"></div>
<details v-if="result"><summary>核对当年数据与同比基期</summary><p v-for="m in result.rows" :key="m.country">{{m.country}} {{m.last}}{{result.unit}}
<button v-for="p in [m.points.at(-1).prev,m.points.at(-1).p].filter(Boolean)" :key="p.year" @click="$emit('point',m.country,data.fields.findIndex(f=>result.title.includes(f[0])),p,p.year)">{{p.year}} 年来源 ↗</button></p></details>
</section>
<section v-if="admin" v-show="mode==='collect'" class="lab-agent">
<h3>统计数据采集 Agent</h3>
<p>优先检查缺项，更新所选国家自 2010 年以来的完整年度。OWID 提供销量、保有量及占比，马来西亚 JPJ 提供纯电注册量。新增值待人工复核，已有值保留。</p>
<label><input type="checkbox" v-model="dual" :disabled="running"> 双模型交叉验证（DeepSeek + 千问）</label>
<p v-if="dual">每张表每 6 国一批，每个有数据的批次向两家模型各发送一次所选国家的公开统计行及年度值，含已有年份，按量计费。任一方存疑或异常则暂缓该国该指标写入。双审通过后仍需人工复核。</p>
<p v-else>本地校验包含 UN Comtrade 2017–2025 年纯电乘用车进口额快照。双模型模式跳过快照和本地文件。</p>
<label v-if="!dual"><input type="checkbox" v-model="iea" :disabled="running"> 同步 IEA 公共充电点快照（2010–2025 年，覆盖 42 个市场）</label>
<p>按 {{data.year}} 年缺口补采，只请求有缺项的市场与指标。马来西亚以外的注册量暂无对应来源。仅查看人工复核资料时，请先切换到包含待复核资料再补采。</p>
<button :disabled="running||changed||!scan.include_pending||!gaps.length||!data.gapSync" @click="collect(true)">补采 {{gaps.reduce((n,g)=>n+g.countries.length,0)}} 个年度缺项</button>
<button :disabled="running||changed" @click="collect(false)">{{running?'采集中…':'检查并同步 '+tools.length+' 张表'}}</button>
<button v-if="running" :disabled="stop" @click="stop=true">完成当前表后停止</button>
<p v-for="r in logs" :key="r.label">{{r.label}} · {{r.text}}<span v-for="c in r.conflicts" :key="c"><br>{{c}}</span></p>
<button v-if="dirty&&!running" @click="$emit('reload')">重新扫描，查看新增数据</button>
</section>
</template>
<style scoped>
.lab-agent{border:1px solid #dce6ec;border-radius:16px;padding:22px;margin:18px 0;background:white;min-width:0}
h3{margin:0}p,summary{color:#536e81;font-size:14px;line-height:1.7}form,.examples{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0}input{flex:1;min-width:150px;padding:12px;border:1px solid #bdcfdb;border-radius:10px;font:inherit}button{cursor:pointer;border:none;padding:10px 14px;background:#126483;color:white;border-radius:9px;margin-right:4px}.examples button,details button{background:#edf6fa;color:#155d7d;font-size:13px}button:disabled{opacity:.55}summary{cursor:pointer}
</style>
