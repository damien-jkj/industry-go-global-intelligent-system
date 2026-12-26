<script setup>
import {inject,ref,onMounted,onDeactivated,onBeforeUnmount} from 'vue'
import {api} from './api'
const w=inject('workspace')
const plan=w.repairPlan||{year:2025,region:'全球',profile:'均衡',minimum:10000000,limit:5}
const history=ref([]),queue=ref(null),active=ref(''),busy=ref(false),message=ref('')
const field=t=>t.partner===156?'中国来源进口额':'全球进口额'
async function refresh(){
 const [a,b]=await Promise.all([api.post('/decision/agents/plan',plan),api.get('/decision/agents/history')])
 queue.value=a.data;history.value=b.data;active.value=a.data.tasks[0]?.key||''
}
const budget=ref(3), automatic=ref(false), stopped=ref(false)
let wake
function stop(){
 if(!automatic.value)return
 stopped.value=true
 message.value='已取消后续请求，等待本轮结束'
 wake?.()
}
onDeactivated(stop)
onBeforeUnmount(stop)
async function cycle(){
 if(busy.value)return
 busy.value=automatic.value=true
 stopped.value=false
 const tried=new Set()
 let empty=0,total=0,reason='已达请求上限'
 try{
  await refresh()
  const initial=queue.value.before.eligible
  for(let i=0;i<budget.value&&!stopped.value;i++){
   const task=queue.value.tasks.find(t=>!t.checked&&!tried.has(t.key))
   if(!task){reason='没有未检查的任务';break}
   active.value=task.key
   if(i || history.value.length){
    const wait=i?16000:Math.max(0,16000-(Date.now()-history.value[0].created*1000))
    if(wait>0){
     message.value='等待接口冷却，下一张表 '+task.key
     await new Promise(resolve=>{
      const timer=setTimeout(resolve,Math.min(wait,16000))
      wake=()=>{clearTimeout(timer);resolve()}
     })
     wake=null
    }
   }
   if(stopped.value)break
   tried.add(task.key)
   message.value='第 '+(i+1)+' 轮 · 正在核验 '+task.key
   const {data}=await api.post('/decision/agents/run',{plan,version:queue.value.version,batch:task.key},{timeout:35000})
   total+=data.added.length
   empty=data.added.length?0:empty+1
   await refresh()
   if(empty>=2){reason='连续两轮无新增';break}
   if(data.after.eligible>initial){reason='可比市场增加，请查看新排名';break}
  }
  message.value=(stopped.value?'已停止':reason)+' · 共请求 '+tried.size+' 张表，新增 '+total+' 条'
 }catch(e){
  const detail=e.response?.data?.detail
  message.value='自动补采中断 · '+(typeof detail==='string'?detail:'请刷新记录确认最后一轮结果')
  await refresh().catch(()=>{})
 }finally{
  if(total)await w.refresh().catch(()=>{message.value+=' · 请刷新数据'})
  busy.value=automatic.value=false
 }
}
async function run(send=false){
 if(busy.value)return
 busy.value=true;message.value=''
 try{
  if(send){
   const {data}=await api.post('/decision/agents/run',{plan,version:queue.value.version,batch:active.value})
   message.value='新增 '+data.added.length+' 条记录，剩余 '+data.after.gaps+' 个缺口。'
   await w.refresh()
  }
  await refresh()
 }catch(e){
  const msg=e.response?.data?.detail
  message.value=typeof msg==='string'?msg:'无法确认任务结果，请刷新记录。'
  if(send)await refresh().catch(()=>{})
 }finally{busy.value=false}
}
onMounted(()=>run())
</script>
<template>
<main class="coord">
 <h1>智能体协作</h1>
 <p>{{plan.year}} 年 · {{plan.region}} · {{plan.profile}}偏好 · HS 870380 进口金额</p>
 <div v-if="queue" class="chain">
  <section><small>01　市场决策</small><h2>{{queue.before.eligible}} 个可比市场</h2>检查近四年进口额、近两年中国来源和所选年度的月度数据。</section>
  <section><small>02　数据采集</small><h2>{{queue.before.gaps}} 个缺失值</h2>优先补齐只差一项年度数据的市场。每次同步一张 UN Comtrade 表。</section>
  <section><small>03　数据质量</small><h2>校验后复评</h2>核对报告方、统计口径与总额。保留已有值，未报不填零。</section>
 </div>
 <section v-if="queue">
  <h2>补采任务</h2>
  <div class="line">
   <select v-if="queue.tasks.length" v-model="active" aria-label="补采表" :disabled="busy">
    <option v-for="t in queue.tasks" :key="t.key" :value="t.key">{{t.period}} · {{field(t)}} · {{t.codes.length}} 个市场{{t.checked?' · 近一天无新增':''}}</option>
   </select>
   <button v-if="active" class="primary-run" :disabled="busy" @click="run(true)">补采并复评</button>
   <button :disabled="busy" @click="run()">刷新记录</button>
   <button :disabled="busy" @click="w.assess(plan)">查看当前评估 →</button>
  </div>
  <div class="line" v-if="active||automatic" style="margin-top:12px">
   <select aria-label="自动补采上限" v-model="budget" :disabled="busy"><option v-for="n in [2,3,5]" :value="n">最多 {{n}} 张表</option></select>
   <button v-if="!automatic" :disabled="busy" @click="cycle">自动补采并复评</button>
   <button v-else :disabled="stopped" @click="stop">停止后续补采</button>
  </div>
  <p>自动模式按缺口优先级选表。新增可比市场、连续两轮无新增或接口异常时停止。离开本页将取消后续请求。</p>
  <details v-if="active"><summary>查看待核查市场</summary>{{queue.tasks.find(t=>t.key===active)?.codes.map(c=>w.data?.markets[c]?.[0]||c).join('、')}}</details>
  <p>只请求公开统计接口，无模型调用。数据源未发布时可能没有新增。补采改变数据版本后，旧版预测将暂停展示。</p>
 </section>
 <p role="status">{{busy&&!automatic?'处理中，请等待本轮结束…':message}}</p>
 <h2>最近协作记录</h2>
 <p v-if="!history.length">暂无任务记录</p>
 <section v-for="r in history" :key="r.id">
  <b>{{r.state}}　{{r.plan.region}} · {{r.batch.split('-')[0]}} · {{r.batch.endsWith('-156')?'中国来源':'全球来源'}}</b>
  <p>{{new Date(r.created*1000).toLocaleString()}}　{{r.owner}}</p>
  <div v-for="event in r.events">{{event}}</div>
  <strong v-if="r.after">可比市场 {{r.before.eligible}} → {{r.after.eligible}}　缺口 {{r.before.gaps}} → {{r.after.gaps}}</strong>
  <details><summary>查看来源和复评结果</summary>
   <a :href="r.url" target="_blank" rel="noopener noreferrer">UN Comtrade 原始查询 ↗</a>
   <p>补采前　{{r.before.top.join('、')||'无排名'}}</p>
   <p v-if="r.after">复评后　{{r.after.top.join('、')||'无排名'}}</p>
   <p v-if="r.added?.length">新增　{{r.added.join('、')}}</p>
   <div v-for="(reason,code) in r.rejected">{{code}} · {{reason}}</div>
  </details>
 </section>
</main>
</template>
<style scoped>
.coord{padding:clamp(16px,4vw,48px);max-width:1220px;margin:auto;color:#17394b;font-size:14px;line-height:1.8;overflow-wrap:anywhere}
.coord h1{font-size:28px;line-height:1.3;margin:0}.coord h2{font-size:18px;margin:6px 0 10px;color:#133a49}
.chain{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr))}
.coord section{padding:20px;border:1px solid #dee9eb;border-radius:14px;background:white;margin:0 0 14px;min-width:0;color:#516b76}
.coord small,.coord strong,.coord a{color:#077675}.coord summary{cursor:pointer;margin-top:10px}
.line{display:flex;flex-wrap:wrap;gap:9px}.line>*{max-width:100%;padding:10px 14px;border:1px solid #cbdbdf;background:white;border-radius:9px;color:#193946;font:inherit}
.line .primary-run{background:#08677b;color:white}.line button:disabled{opacity:.5}
</style>
