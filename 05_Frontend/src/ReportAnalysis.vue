<script setup>
import {ref,onMounted,onUnmounted} from 'vue'
import {api} from './api'

const props=defineProps({report:{type:Object,required:true}})
const input=props.report.inputs
const url='/reports/'+props.report.series+'/'+props.report.version+'/analysis'
const titles={summary:'执行摘要',market:'市场判断',policy:'政策核查',business_fit:'企业条件与进入策略',negotiation:'报价与谈判安排',action:'下一步建议'}
const state=ref('loading'), analysis=ref(null), model=ref(''), error=ref('')
const note=ref(false), prices=ref(false), sending=ref(false)
let timer, closed=false
const messages={
 MODEL_NOT_CONFIGURED:'模型未配置，请联系管理员。',
 NO_REPORT_EVIDENCE:'本版缺少可引用的市场指标或政策线索。请先补充资料，再生成新版。',
 MODEL_EVIDENCE_INVALID:'本次解读未通过内容或引用检查，未保存。',
 MODEL_TIMEOUT:'模型请求超时，服务商可能仍会计费。',
 MODEL_RATE_LIMITED:'服务暂时限流，请稍后再试。',
 MODEL_AUTH_FAILED:'模型服务认证失败，请联系管理员。'
}
async function check(generate=false){
 if(sending.value)return
 clearTimeout(timer)
 sending.value=true
 error.value=''
 try{
  const {data}=generate?await api.post(url,{confirmed:true,include_note:note.value,include_prices:prices.value},{timeout:135000}):await api.get(url)
  state.value=data.state
  analysis.value=data.analysis
  model.value=data.model
  if(data.state==='pending'&&!closed)timer=setTimeout(()=>check(),3000)
 }catch(e){
  const code=e.response?.data?.detail?.code
  error.value=messages[code]||'暂时无法取得解读，请先检查是否已有结果。'
  state.value='error'
 }finally{sending.value=false}
}
function download(){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify(analysis.value,null,2)],{type:'application/json'}))
 a.download=props.report.title+'-第'+props.report.version+'版-AI解读.json'
 a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
onMounted(()=>check())
onUnmounted(()=>{closed=true;clearTimeout(timer)})
</script>
<template>
 <section class="interpret" :class="{tools:!analysis}" aria-label="AI 解读">
  <template v-if="analysis">
   <div class="heading"><strong>AI 解读 · 第 {{analysis.version}} 版</strong>
    <button class="tools" type="button" @click="download">导出解读 JSON</button></div>
   <p class="muted">{{analysis.model}} · {{new Date(analysis.created).toLocaleString('zh-CN')}} · {{analysis.shared.length?'已使用'+analysis.shared.map(k=>k==='pricing'?'报价条件':'企业说明').join('、'):'未使用企业说明或报价'}}。请对照原文核实推断。</p>
   <div v-for="(item,name) in analysis.sections" :key="name" class="finding">
    <b>{{titles[name]}}</b>
    <div v-if="item.warnings?.length" class="review">
     <strong>引用需复核</strong>
     <p v-for="warning in item.warnings" :key="warning">{{warning}}</p>
    </div>
    <template v-for="id in item.refs" :key="'basis-'+id">
     <p v-if="analysis.evidence[id].kind==='market'" class="basis">
      {{analysis.evidence[id].label}}　<strong>{{analysis.evidence[id].detail}}</strong>
     </p>
     <p v-else-if="analysis.evidence[id].kind==='policy'" class="basis">
      待核查政策 · {{analysis.evidence[id].label}}
     </p>
     <p v-else-if="analysis.evidence[id].kind==='enterprise'" class="basis">
      根据{{analysis.evidence[id].label}} · 企业自述
     </p>
    </template>
    <p>{{item.text}}</p>
    <details v-for="id in item.refs.filter(k=>analysis.evidence[k].kind!=='enterprise')" :key="id">
     <summary>查看依据 · {{analysis.evidence[id].label}}</summary>
     <p v-if="analysis.evidence[id].kind!=='market'">{{analysis.evidence[id].detail}}</p>
     <div v-for="s in analysis.evidence[id].refs" :key="s.id">
      <a v-if="/^https?:\/\//i.test(s.url)" :href="s.url" target="_blank" rel="noopener noreferrer">{{s.title||s.id}} ↗</a>
      <span v-else>{{s.title||s.id}}</span> · v{{s.version}} · {{s.reviewStatus}}
     </div>
    </details>
   </div>
  </template>
  <template v-else>
   <div class="heading"><strong>AI 解读 · 可选</strong>
    <button type="button" v-if="['disabled','error'].includes(state)" :disabled="sending" @click="check()">刷新状态</button></div>
   <p v-if="error" role="alert">{{error}} 原报告仍可查看和导出。</p>
   <p v-else-if="state==='disabled'" class="muted">当前未启用模型。下方报告可正常查看和导出。</p>
   <p v-else-if="state==='loading'" role="status">正在检查已保存的解读…</p>
   <p v-else-if="state==='pending'||sending" role="status">正在生成本版解读，可稍后回来查看。</p>
   <p v-else-if="state==='empty'" class="muted">{{messages.NO_REPORT_EVIDENCE}}</p>
   <details v-else>
    <summary>查看发送范围，选择是否生成</summary>
    <p>将第 {{report.version}} 版的目标市场、商品、业务方式、年度、进口月、资料模式及可引用的指标和政策摘要发送给外部模型 {{model}}。可能产生费用。解读将保存在本版，回看不会再次请求模型。</p>
    <label v-if="input.business_note"><input type="checkbox" v-model="note">同时发送本版企业说明</label>
    <label v-if="input.buyer_ceiling||input.seller_floor"><input type="checkbox" v-model="prices">同时发送本版报价、币种、交付口径及价差</label>
    <p class="muted">仅发送本版勾选的企业信息及其是否有变化，不发送旧版内容。同一版只生成一次解读，修改条件或发送范围请先生成新版。</p>
    <button type="button" class="confirm" :disabled="sending" @click="check(true)">确认发送并生成 AI 解读</button>
   </details>
  </template>
 </section>
</template>
<style scoped>
.interpret{margin:18px 0;padding:16px 20px;border:1px solid #c5dce3;border-radius:10px;background:#f7fbfc;color:#193c4c}
.heading{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px}
.muted,details{font-size:14px;color:#425f70}
.review{background:#fff4df;color:#754312;border-left:3px solid #b4771d;padding:8px 12px;margin:8px 0;font-size:14px}
.interpret .basis{font-size:14px;color:#265e69;margin:6px 0}
.finding{border-top:1px solid #dce7ed;padding:12px 0;break-inside:avoid}
.interpret p{margin:6px 0}
summary{color:#076a69;cursor:pointer;padding:5px 0}
.interpret label{display:flex;align-items:center;gap:8px;padding:5px 0}
.interpret input[type=checkbox]{width:18px;height:18px;accent-color:#076a69}
.interpret button.confirm{background:#076a69;color:white;padding:10px 14px;border-radius:6px}
</style>
