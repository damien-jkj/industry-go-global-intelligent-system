<script setup>
import {ref,computed,onMounted,watch} from 'vue'
import {loadSourceRecords} from './sourceLibrary'
const props=defineProps({country:String,industry:String})
const rows=ref([]),loading=ref(true),error=ref(''),selected=ref('')
async function load(){loading.value=true;error.value='';try{rows.value=await loadSourceRecords()}catch{error.value='市场资料读取失败，请检查后端后重试。'}finally{loading.value=false}}
onMounted(load)
const sources=computed(()=>rows.value.filter(r=>r.country===props.country&&r.industry===props.industry&&r.observations?.length))
const metrics=computed(()=>sources.value.flatMap(r=>r.observations.map((m,i)=>({...m,key:r.id+'-'+i,source:r}))))
const series=computed(()=>{
 const groups=new Map()
 for(const m of metrics.value){
  if(m.basis==='预测值')continue
  const key=[m.source.id,m.metric,m.unit,m.basis].join('|')
  if(!groups.has(key))groups.set(key,[])
  groups.get(key).push(m)
 }
 return [...groups].filter(([,points])=>points.length>=2).map(([key,points])=>({key,label:points[0].metric,points:points.sort((a,b)=>a.period.localeCompare(b.period))}))
})
watch(series,s=>{if(!s.some(x=>x.key===selected.value))selected.value=s[0]?.key||''},{immediate:true})
const current=computed(()=>series.value.find(s=>s.key===selected.value))
const maximum=computed(()=>Math.max(...(current.value?.points.map(m=>m.value)||[1]),1))
</script>
<template>
<section class="market-insights">
 <div class="section-title"><h2>市场行情与趋势</h2><small>统计资料快照 · 核对于 2026-11-29</small></div>
 <p v-if="!loading&&!error" class="market-context">{{country}} · {{industry}} · {{metrics.length}} 项指标 · {{sources.length}} 份来源</p>
 <p v-if="loading" role="status">正在读取市场指标…</p>
 <div v-else-if="error" role="alert">{{error}} <button class="text-button" @click="load">重试</button></div>
 <p v-else-if="!metrics.length" class="market-empty">当前国家与行业尚无已录入的量化指标，保留缺项。</p>
 <template v-else>
  <div class="metric-grid"><article v-for="m in metrics" :key="m.key" class="metric-card">
   <div class="metric-meta"><span>{{m.period}}</span><span :class="['metric-basis',{forecast:m.basis==='预测值'}]">{{m.basis}}</span></div>
   <h3>{{m.metric}}</h3><div class="metric-value"><small>{{m.qualifier}}</small>{{m.value}}<small>{{m.unit}}</small></div>
   <div class="metric-origin">{{m.source.publisher}}<br>{{m.source.reviewStatus}}</div>
   <a :href="m.source.url" target="_blank" rel="noopener noreferrer">来源原文 ↗</a>
  </article></div>
  <div v-if="current" class="panel market-series"><div class="section-title"><h3>同口径历史变化</h3><select v-model="selected" aria-label="选择历史趋势指标"><option v-for="s in series" :key="s.key" :value="s.key">{{s.label}}</option></select></div>
   <p>{{current.label}} · {{current.points[0].unit}} · {{current.points[0].basis}}</p>
   <div role="img" :aria-label="current.label+'历史数据，具体值见下方各期条目'">
    <div v-for="m in current.points" :key="m.key" class="market-bar-row"><span>{{m.period}}</span><div class="market-track"><div class="market-bar" :style="{width:(m.value/maximum*100)+'%'}"></div></div><strong>{{m.qualifier}}{{m.value}}</strong></div>
   </div><small>仅展示同一来源、指标、单位和数值类型的已录入时期；预测值不进入历史图。</small>
  </div>
  <p v-else class="market-empty">当前只有单期值或预测值，尚不足以绘制历史变化。</p>
  <details class="market-method"><summary>统计口径与出处</summary><article v-for="r in sources" :key="r.id"><h3>{{r.title}}</h3><p>{{r.scope}}</p><small>{{r.publisher}} · {{r.published}} · {{r.location}} · {{r.id}}</small><p>{{r.license}}</p></article></details>
 </template>
</section>
</template>
<style scoped>
.market-insights{margin:28px 0}.market-context{font-size:13px;color:#667780}.metric-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin:20px 0}.metric-card{padding:20px;border:1px solid #dfe3e7;border-radius:14px;background:white;min-width:0}.metric-meta{display:flex;justify-content:space-between;font-size:12px;color:#677580}.metric-basis{background:#eaf5f9;padding:3px 8px;border-radius:6px;color:#287e9c}.metric-basis.forecast{background:#fff3db;color:#916318}.metric-card h3{font-size:15px;margin:16px 0 10px;line-height:1.5}.metric-value{font-size:30px;font-weight:600;line-height:1.6;display:flex;gap:6px;align-items:baseline;flex-wrap:wrap}.metric-value small{font-size:13px;font-weight:400}.metric-origin{font-size:11px;color:#687581;line-height:1.8;margin:12px 0}.metric-card a{font-size:12px;color:#1483aa}.market-series p,.market-method p{font-size:13px;line-height:1.8}.market-series select{padding:8px;border:1px solid #dfe3e7;border-radius:8px;max-width:100%;background:white}.market-bar-row{display:grid;grid-template-columns:65px 1fr 85px;align-items:center;gap:14px;margin:16px 0;font-size:13px}.market-track{background:#f2f5f7;border-radius:4px;overflow:hidden}.market-bar{height:24px;background:#20a7d4;border-radius:4px}.market-series small{font-size:12px;color:#687581}.market-empty{padding:22px;border:1px dashed #dfe3e7;border-radius:12px;color:#687581;font-size:13px}.market-method{border:1px solid #dfe3e7;border-radius:12px;padding:18px;background:white}.market-method summary{cursor:pointer;font-size:14px}.market-method article{border-top:1px solid #eee;padding-top:10px;margin-top:16px}.market-method h3{font-size:14px}.market-method small{font-size:12px;color:#687581}@media(max-width:1000px){.metric-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:600px){.metric-grid{grid-template-columns:1fr}.market-bar-row{grid-template-columns:55px 1fr 70px;gap:8px}.market-series .section-title{flex-direction:column;align-items:stretch}}
</style>
