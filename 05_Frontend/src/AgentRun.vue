<script setup>
import {ref,computed,onMounted,onBeforeUnmount,watch} from 'vue'
import {api} from './api'
const emit=defineEmits(['running'])
const job=ref(null),error=ref(''),stopping=ref(false),waiting=ref(false)
const active=computed(()=>waiting.value||['running','stopping'].includes(job.value?.status))
watch(active,v=>emit('running',v))
const states={running:'检索中',stopping:'正在停止',completed:'已结束',partial:'部分完成',failed:'失败',stopped:'已停止'}
let timer,sequence=0,target=''
async function refresh(){
 const id=++sequence
 clearTimeout(timer)
 try{
  const {data}=await api.get('/academic/jobs',{timeout:9000})
  if(id!==sequence)return
  const found=data.items.find(j=>target?j.id===target:j.body.params?.agent_targets)
  job.value=found||null
  error.value=!found&&target?'未找到任务，请到资料更新中心查看记录。':''
  if(found)target=found.id
 }catch{if(id===sequence)error.value='无法读取任务状态，请刷新。'}
 finally{
  if(id===sequence){
   waiting.value=false
   if(active.value)timer=setTimeout(refresh,3000)
  }
 }
}
function track(id){target=id;waiting.value=true;job.value=null;refresh()}
async function stop(){
 stopping.value=true
 try{await api.post('/academic/jobs/'+target+'/stop');await refresh()}
 catch{error.value='停止请求未确认，请刷新状态。'}
 finally{stopping.value=false}
}
defineExpose({track})
onMounted(refresh)
onBeforeUnmount(()=>{++sequence;clearTimeout(timer)})
</script>
<template>
<div class="agent">
 <header><b>最近一次补采 · {{job?states[job.status]:'暂无记录'}}</b>
 <button @click="refresh">刷新</button>
 <button v-if="job?.status==='running'" :disabled="stopping" @click="stop">停止任务</button></header>
 <p role="status" v-if="error">{{error}}</p>
 <p>每项先按指标和年份检索，没有新增时换词再查一次。仅使用检索规则，不调用付费模型。</p>
 <template v-if="job">
 <p>{{new Date(job.created*1000).toLocaleString('zh-CN')}} · 新增 {{job.body.counts.added}} 篇 · 重复 {{job.body.counts.duplicates}} 篇 · 过滤 {{job.body.counts.irrelevant}} 篇</p>
 <article v-for="(s,i) in job.body.steps" :key="i">
 <strong>{{i+1}}. {{s.country}} · {{s.year}} 年{{s.metric}}</strong>
 <p>{{s.reason}} · {{s.retry?'扩展检索':'首轮检索'}} · 新增 {{s.added}} 篇</p>
 <span>{{!active&&s.decision==='正在检索'?'本轮中断':s.decision}}</span>
 <details><summary>检索词与候选标题</summary><p>{{s.query}}</p><ul><li v-for="t in s.titles" :key="t">{{t}}</li></ul></details>
 </article>
 <p v-for="note in job.body.notes" :key="note">{{note}}</p>
 <p v-if="job.body.counts.added">请到资料更新中心核对候选论文。指标覆盖率将在结构化数据入库并重新扫描后更新。</p>
 </template>
</div>
</template>
<style scoped>
.agent{padding:18px;background:#f4f8fb;border-radius:12px;margin:14px 0;overflow-wrap:anywhere}
header{display:flex;align-items:center;gap:10px;flex-wrap:wrap}header b{margin-right:auto}button,summary{cursor:pointer;color:#126187}button{border:1px solid #cbdde7;border-radius:8px;padding:6px 10px;background:white}
article{border-top:1px solid #d8e6ed;padding:14px 0;font-size:14px}p,summary{font-size:14px;line-height:1.65;margin:7px 0}span{color:#116c60}
</style>
