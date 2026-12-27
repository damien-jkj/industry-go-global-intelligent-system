<script setup>
import {watch,inject} from 'vue'
import {countryBrief} from './countryBrief'
const workspace=inject('workspace')
import {modeNames} from './reviewLabels'
import {ref,computed,onMounted,onBeforeUnmount,nextTick} from 'vue'
import * as echarts from 'echarts/core'
import {LineChart} from 'echarts/charts'
import {TooltipComponent,GridComponent,LegendComponent} from 'echarts/components'
import {SVGRenderer} from 'echarts/renderers'
import {api} from './api'
import AgentRun from './AgentRun.vue'
import AnalysisAgent from './AnalysisAgent.vue'
const agentRun=ref(null),running=ref(false)
echarts.use([LineChart,TooltipComponent,GridComponent,LegendComponent,SVGRenderer])
const props=defineProps({target:String,maintenance:Boolean,scan:Object,admin:Boolean,changed:Boolean})
defineEmits(['source','refresh'])
const year=defineModel('marketYear',{default:()=>new Date().getFullYear()-1})
const data=ref(null),scale=ref(50),plot=ref(),busy=ref(false),error=ref(''),notice=ref(''),selected=ref(null)
let chart,observer,disposed=false
const params=()=>({industry:props.scan.industry,countries:props.scan.countries,review_mode:props.scan.review_mode,year:year.value,scale:scale.value})
const brief=computed(()=>countryBrief(data.value,props.target,modeNames[props.scan.review_mode]))
const cells=computed(()=>data.value?.markets.flatMap(m=>m.cells).filter(Boolean)||[])
const plan=computed(()=>data.value?.plan||[])
const fmt=v=>v==null?'—':v.toLocaleString('zh-CN')
const field=ref(0)

const mode=props.maintenance?'collect':'ask'
const ordered=computed(()=>[...data.value.markets].sort((a,b)=>Number(b.country===props.target)-Number(a.country===props.target)))
watch(()=>props.target,async()=>{clear();await nextTick();if(data.value&&!props.maintenance)draw()})
const points=m=>m.history?.[field.value]??(field.value===0?m.series:[])
async function switchField(k){
 clear()
 field.value=k
 await nextTick()
 draw()
}
function draw(){
 const years=data.value.markets.flatMap(m=>points(m).map(p=>p.year))
 if(!years.length||!plot.value)return
 const labels=Array.from({length:year.value-Math.min(...years)+1},(_,i)=>Math.min(...years)+i)
 chart=echarts.init(plot.value,null,{renderer:'svg'})
 observer=new ResizeObserver(()=>chart?.resize());observer.observe(plot.value)
 const value=m=>points(m).find(p=>p.year===year.value)?.value??-1
 const sorted=[...data.value.markets].sort((a,b)=>Number(b.country===props.target)-Number(a.country===props.target)||value(b)-value(a))
 const visible=Object.fromEntries(sorted.map((m,i)=>[m.country,i<8]))
 chart.setOption({color:['#136693','#079685','#dc782e','#7059b5','#bd486c','#758833'],tooltip:{trigger:'axis',renderMode:'richText'},legend:{bottom:0,type:'scroll',selected:visible},grid:{left:8,right:24,top:24,bottom:54,containLabel:true},xAxis:{type:'category',data:labels.map(String),boundaryGap:false},yAxis:{type:'value',splitLine:{lineStyle:{color:'#edf1f5'}}},series:sorted.map(m=>({name:m.country,type:'line',symbolSize:7,data:labels.map(y=>points(m).find(p=>p.year===y)?.value??null)}))})
 chart.on('click',p=>show(p.seriesName,field.value,points(data.value.markets.find(m=>m.country===p.seriesName)).find(v=>v.year===+p.name),p.name))
}
function show(country,k,cell,y=year.value){selected.value={country,k,cell,y}}
function clear(){observer?.disconnect();chart?.dispose();chart=null}
async function load(){
 clear();busy.value=true;error.value='';data.value=null;selected.value=null
 try{const res=await api.post('/decision/research',params());if(disposed)return;data.value=res.data;await nextTick();if(!props.maintenance)draw()}
 catch{error.value='分析加载失败，请确认后端已更新并重新登录。'}
 finally{busy.value=false}
}
async function collect(p){
 busy.value=true;notice.value=''
 try{const res=await api.post('/decision/collect',{...params(),country:p.country,field:p.field});agentRun.value?.track(res.data.job_id)}
 catch(e){notice.value=e.response?.status===409?e.response.data.detail:'提交失败，请检查管理员权限及后端状态。'}
 finally{busy.value=false}
}
onMounted(load);onBeforeUnmount(()=>{disposed=true;clear()})
</script>
<template>
<div class="ev-study">
 <header><h2>{{maintenance?'年度资料缺口':'市场趋势'}}</h2>
 <label v-if="data&&!maintenance">指标 <select aria-label="趋势指标" :value="field" @change="switchField(Number($event.target.value))">
 <option v-for="([name],i) in data.fields" :key="name" :value="i">{{name}}</option></select></label><label>统计年度 <select v-model="year" @change="load" :disabled="busy"><option v-for="y in data?.years||[year]" :key="y" :value="y">{{y}}</option></select></label></header>
 <p v-if="error">{{error}} <button @click="load">重试</button></p><p v-if="busy&&!data">正在核对年度指标…</p>
 <template v-if="data">

 <template v-if="!maintenance">
 <p v-if="!cells.length&&!scan.include_pending">当前范围没有已复核年度值。可切换标准模式后重新扫描。</p>

 <section class="trend-box">
  <div class="trend-row">
   <div class="values">
    <h3>{{data.year}} 年 · {{data.fields[field][0]}}</h3><small>单位为{{data.fields[field][1]}}，点击数值查看来源</small>
    <div class="value-list">
     <div v-for="m in ordered" :key="m.country">
      <b>{{m.country}}</b>
      <button v-if="m.cells[field]" @click="show(m.country,field,m.cells[field])">{{m.cells[field].conflict?'需核对':fmt(m.cells[field].value)}}</button>
      <span v-else>暂无数据</span>
     </div>
    </div>
   </div>
   <div style="min-width:0">
 <div v-if="data.markets.some(m=>points(m).length)" ref="plot" style="height:310px"></div>
 <p v-else>没有可展示的年度数据。请检查年份和资料范围，或由管理员在「数据维护」中同步年度统计。</p>

   </div>
  </div>
  <small v-if="scan.review_mode==='explore'">包含待复核资料。</small>
 <small v-if="data.markets.length>8">默认显示所选年度该指标目标市场和其他排名靠前的市场，最多 8 个，可通过图例调整。扫描统计仍覆盖全部所选市场。</small><small>{{field===6?'HS 870380 进口金额按当年美元计，不能替代销量。':field===2?'公共快慢充接口总数，同一站可有多个接口。':field===3?'仅统计纯电乘用车新注册量。':'纯电与插混合计。保有量统计在用汽车，销量统计当年新车。'}}点击数据点查看来源，点击图例切换国家。缺失年份不连线。</small></section>

 </template>
 <div class="chart-tools" v-if="!maintenance">
 <button class="brief" v-if="brief" :disabled="changed||busy" @click="workspace.draft(null,brief.text,brief.title)">整理{{target}}市场简报 →</button>
 <details  class="research-fold"><summary>针对图表提问</summary>
 <AnalysisAgent :mode="mode" v-if="data.markets[0]?.history" :scan="scan" :admin="admin" :data="data" :changed="changed" @point="show" @reload="$emit('refresh')"/>

 </details>
 <details class="ranking-panel"><summary>市场排名与偏好设置</summary><section><p>按当年销量和同比增速比较。小市场的低基数可能放大增速，排名未考虑成本、准入或投资回报。</p>
 <label>规模 {{scale}}% <input aria-label="销量规模偏好" type="range" min="0" max="100" step="5" v-model.number="scale" :disabled="busy" @change="load"> 增长 {{100-scale}}%</label>
 <p v-if="data.weights.length">熵权与偏好合并后的权重为 {{data.weights.map(w=>(w*100).toFixed(1)+'%').join(' / ')}}。条形长度表示 TOPSIS 相对贴近度（0–100）。</p>
 <div class="rank" v-for="r in data.ranking" :key="r.country"><b>{{r.country}}</b><div><i :style="{width:r.score+'%'}"></i></div><strong>{{r.score}}</strong><span>{{fmt(r.raw[0])}} 辆 · {{r.raw[1]}}%</span></div>
 <p v-if="!data.ranking.length">需要至少两个市场有连续两年可比销量、正数基期，且所选指标存在差异。</p>
 <div v-if="data.sensitivity?.length" class="sensitivity">
 <h4>推荐结果对偏好有多敏感？</h4>
 <p>按 5 个百分点逐档调整规模偏好，比较各档排名第一的市场。点击区间查看该档结果。</p>
 <button v-for="s in data.sensitivity" :key="s.start" :disabled="busy" :aria-pressed="scale>=s.start&&scale<=s.end" @click="scale=s.start;load()">
  规模 {{s.start}}{{s.end===s.start?'':'–'+s.end}}% · {{s.leaders.join('、')}}</button></div>
 <small>缺少可比销量的市场不参与排名。调整国家范围后，分数会随之变化。</small></section></details>
 </div>
 <AnalysisAgent :mode="mode" v-if="maintenance && data.markets[0]?.history" :scan="scan" :admin="admin" :data="data" :changed="changed" @point="show" @reload="$emit('refresh')"/>
 </template>
 <slot name="analysis"/>
 <details class="research-fold"><summary>数据来源、覆盖范围与扫描方法</summary>
 <template v-if="data">
 <p>{{scan.countries.length}} 个市场 · {{modeNames[scan.review_mode]}} · {{cells.length}} / {{data.markets.length*data.fields.length}} 项有数据 · {{cells.filter(c=>c.conflict).length}} 项需核对</p>
 <section><p>点击数值查看原始记录。相同发布机构合并计数，差异超过较大值的 5% 或覆盖范围不一致时暂停采用。</p>
 <div style="overflow:auto"><table><thead><tr><th>市场</th><th v-for="f in data.fields" :key="f[0]">{{f[0]}}（{{f[1]}}）</th></tr></thead>
 <tbody><tr v-for="m in data.markets" :key="m.country"><th>{{m.country}}</th><td v-for="(c,k) in m.cells" :key="k"><button v-if="c" :class="{warn:c.conflict}" @click="show(m.country,k,c)">{{c.conflict?'需核对':fmt(c.value)}}{{c.items.every(i=>i.qualifier)?' *':''}}</button><span v-else>—</span></td></tr></tbody></table></div>
 <small>— 缺少年度值　* 近似值　充电接口、注册量按各自口径展示。</small></section>
 <details><summary>多数据源交叉验证 · {{cells.filter(c=>c.verdict==='多源一致').length}} 项一致</summary>
 <p>同国、同年、同指标统一单位后，以原始发布机构归并，IEA 与 OWID 合计一票。各机构代表值的极差除以最大值，超过 5% 或统计范围不同时暂停汇总。未注明范围或精确来源不足时保留待核标记。</p>
 <template v-for="m in data.markets" :key="m.country"><div v-for="(cell,k) in m.cells" :key="k">
 <button v-if="cell" @click="show(m.country,k,cell)">{{m.country}} · {{data.fields[k][0]}} · {{cell.verdict}} · {{cell.count}} 个来源{{cell.spread!=null?' · 差异 '+cell.spread+'%':''}}</button>
 </div></template></details>

 </template>
 <slot name="coverage"/>
 </details>
 <template v-if="data">
 <section v-if="maintenance"><h3>{{admin?'论文补采 Agent':'待补充资料'}}</h3><p>优先核对冲突，再补齐缺失年份，最后补充独立来源。Crossref 仅检索论文线索，每次最多 15 篇，需复核后再提取指标。</p>
 <button v-if="admin&&plan.length" :disabled="busy||changed||running" @click="collect({})">按优先级补采前 {{Math.min(3,plan.length)}} 项</button>
 <AgentRun v-if="admin" ref="agentRun" @running="running=$event"/>
 <p v-if="notice" role="status">{{notice}}</p>
 <details><summary>{{plan.length}} 项待处理</summary>
 <div v-for="p in plan" :key="p.country+p.field" class="task"><b>{{p.country}}</b><span>{{data.fields[p.field][0]}}</span><small>{{p.reason}}</small><button v-if="admin" :disabled="busy||changed||running" @click="collect(p)">检索论文</button></div></details></section>
 <div v-if="selected" class="veil" @click.self="selected=null"><section role="dialog" aria-label="核对指标"><button style="float:right" @click="selected=null">关闭</button><h3>{{selected.country}} · {{selected.y}}</h3><p>{{data.fields[selected.k][0]}} · {{selected.cell.count}} 个来源机构 · {{selected.cell.verdict}}</p>
 <div v-for="i in selected.cell.items" :key="i.id"><p>{{i.origin}}<span v-if="i.quality!=null"> · 数据质量 {{i.quality}}/100（来源 {{i.qualityPoints.source}}，一致性 {{i.qualityPoints.agreement}}，完整性 {{i.qualityPoints.completeness}}，时效 {{i.qualityPoints.freshness}}，合理性 {{i.qualityPoints.validity}}，追溯 {{i.qualityPoints.traceability}}）</span><span v-if="i.trust"> · 参考评分 {{i.trust.score}}（{{i.trust.grade}} 级，有效权重 {{i.trust.coverage}}%）{{i.trust.blocks.join('、')}}</span> · {{i.qualifier}}{{fmt(i.value)}} {{data.fields[selected.k][1]}} · {{i.coverage||"范围未注明"}} · {{i.status}} {{selected.cell.outliers.includes(i.id)?' · MAD 异常值':''}}</p><button @click="selected=null;$emit('source',i.id)">{{i.id}} ↗</button></div></section></div>
 </template>
</div>
</template>
<style scoped>
.brief{background:white;color:#126380;border:1px solid #ccdae2;border-radius:8px;padding:9px 14px;cursor:pointer;margin-bottom:12px}
.brief:disabled{color:#789;cursor:default}
.ev-study{color:#183449;min-width:0}.ev-study header,.task,.rank,.ev-study label{display:flex;align-items:center;gap:14px;flex-wrap:wrap}.ev-study header,.task{justify-content:space-between}.ev-study h2,.ev-study h3{margin:0;letter-spacing:0}.ev-study h3{font-size:19px}.ev-study section{border:1px solid #dfe7eb;padding:22px;border-radius:16px;margin:18px 0;background:white;min-width:0}.ev-study p,.ev-study small{color:#587083;line-height:1.75;font-size:14px}.ev-study select,.ev-study button{padding:7px 10px;border-radius:8px;background:#eaf5fa;color:#106486;border:0;cursor:pointer}.ev-study .warn{background:#fff0d9;color:#934500}.rank,.task{padding:12px 0;border-bottom:1px solid #edf1f3;font-size:14px}.rank b,.task b{width:84px}.rank div{flex:1;background:#eaf1f4;border-radius:8px;min-width:75px}.rank i{display:block;background:#147a96;border-radius:8px;height:12px}.rank span{width:175px;text-align:right}.ev-study table{width:100%;text-align:center;font-size:14px;min-width:580px}.ev-study td,.ev-study th{padding:10px 5px;border-bottom:1px solid #edf1f3}.ev-study summary{cursor:pointer}.veil{position:fixed;inset:0;background:#10273966;z-index:2200;display:grid;place-items:center}.veil section{width:min(520px,90vw);max-height:80vh;overflow:auto}.ev-study button:disabled{opacity:.5;cursor:default}
.sensitivity{padding:16px 0}.sensitivity h4{margin:0}.sensitivity button{margin:0 8px 8px 0}.sensitivity button[aria-pressed=true]{color:white;background:#156483}
.ranking-panel{margin-top:18px}.ev-study summary{cursor:pointer;font-weight:600;padding:10px 0}

.ev-study header{position:static;display:flex;justify-content:flex-end;background:none;border:0;height:auto;padding:0;gap:20px}
.ev-study header h2{margin-right:auto;font-size:20px}
.ev-study .trend-row{display:grid;grid-template-columns:minmax(250px,30%) minmax(0,1fr);gap:20px}
.ev-study .values{border-right:1px solid #dfe7eb;padding:15px 18px 0 0}
.ev-study .value-list{max-height:220px;overflow:auto;margin-top:12px}
.value-list>div{display:flex;align-items:center;justify-content:space-between;border-top:1px solid #e4ecef;padding:12px 0;gap:8px}
.ev-study .value-list button{background:#ecf5f8;color:#075d7b;font-size:18px;font-weight:650;font-variant-numeric:tabular-nums;padding:7px 10px;border:0}
.ev-study .value-list button:hover{text-decoration:underline}
.ev-study .research-fold,.ev-study .ranking-panel{background:white;border:1px solid #dce6eb;border-radius:12px;padding:5px 18px;margin:10px 0}
.ev-study .trend-box{margin:14px 0}
.chart-tools{display:flex;flex-wrap:wrap;gap:10px}
.ev-study .chart-tools details{flex:1;margin:0;min-width:0}
.ev-study .chart-tools details[open]{flex:1 1 100%}
</style>
