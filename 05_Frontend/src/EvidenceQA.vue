<script setup>
import {inject,onActivated,watch} from 'vue'
import {routeQuestion,registrationCountry,rankingSummary,recoverRanking,previousRanking} from './questionRoute'
import {tradeAnswer,money,growthText} from './trade'
const w=inject('workspace')

import LookupRetail from './LookupRetail.vue'
import EvidenceMode from './EvidenceMode.vue'
import {reviewLabel} from './reviewLabels'
import {computed,nextTick,onBeforeUnmount,onMounted,ref,shallowRef} from 'vue'
import {SlidersHorizontal,ArrowUp,BookOpen,Check,ChevronDown,Copy,MessageSquare,Plus,RefreshCw,Search,Square,Sparkles,X} from 'lucide-vue-next'
import {countryNames} from './countries'
import {api,askQuestion} from './api'
import ResearchDetails from './ResearchDetails.vue'
import QAGuidance from './QAGuidance.vue'
import AIJudgment from './AIJudgment.vue'

let sequence=0
const uid=()=>`${Date.now()}-${++sequence}`
const makeChat=(country='',industry='新能源汽车',reviewMode='standard')=>({id:uid(),country,industry,reviewMode,title:'新对话',draft:'',turns:[]})
const chats=ref([makeChat()]),activeId=ref(chats.value[0].id),request=shallowRef(null),status=ref(null),feed=ref(null),input=ref(null),copied=ref(''),showHistory=ref(false)
const current=computed(()=>chats.value.find(c=>c.id===activeId.value)),busy=computed(()=>!!request.value)
const settingsOpen=ref(false)
const settingsButton=ref(null)
const topicNames={trade:'全球进口数据',registration:'品牌与车型数据',advice:'市场排名解读'}
const topic=computed(()=>current.value.local||'')
const tradeAI=computed(()=>status.value?.enabled&&status.value?.key_configured)
function selectTopic(value){
 if(busy.value)return
 const draft=current.value.draft
 if(current.value.turns.length)newChat(current.value.country)
 current.value.fromPage=false
 current.value.local=value
 current.value.study=null
 current.value.draft=draft
}
function takeRequest(){
 if(!w.request||busy.value)return
 settingsOpen.value=false
 const {text,study,local}=w.request
 newChat()
 const matches=countryNames.filter(c=>text.replaceAll('印尼','印度尼西亚').includes(c))
 const unique=matches.filter(c=>!matches.some(other=>other!==c&&other.includes(c)))
 const country=unique.length===1?unique[0]:''
 Object.assign(current.value,{country,draft:text,study,fromPage:true,local:local||(study?'advice':'')})
 w.request=null
 resizeInput()
}
onActivated(takeRequest)
watch(busy,running=>{if(!running)takeRequest()})
const examples=computed(()=>topic.value==='trade'?['全球哪些市场进口额最高？','英国和德国的中国来源占比如何？','泰国纯电乘用车进口额同比变化如何？']:topic.value==='registration'?['英国 2025 年哪个品牌贡献了最多增长？','马来西亚比亚迪和特斯拉的注册量与份额如何？','新加坡 2026 年比亚迪和特斯拉的品牌份额如何？','美国加州 2026 年纯电车型排名']:topic.value==='advice'?['推荐 5 个欧洲市场，比较进口规模和增长风险。']:!current.value.country?[
 '推荐 5 个欧洲市场，比较进口规模和增长潜力',
 '近两年电动乘用车销量趋势如何？',
 '泰国和印尼的市场规模相差多少？',
 '进入泰国需要哪些认证？'
]:[
 '近两年市场规模和销量趋势如何？',
 '泰国和印尼的电动乘用车销量相差多少？',
 current.value.country==='泰国'?'MG4 和 AION UT 分别卖多少钱？':current.value.country==='印度尼西亚'?'比亚迪海豚各版本的售价是多少？':'公共充电接口有多少？',
 current.value.reviewMode==='explore'?'整车如何上牌？需要哪些检测？':'供需缺口有多大？'
])
const planning=ref(true), semantic=ref(true), preferAI=ref(true), checking=ref(true)
const canAnalyze=computed(()=>status.value?.qa_available)
function explore(turn){
 if(busy.value)return
 newChat(turn.result.markets?.length===1?turn.result.markets[0]:current.value.country,current.value.industry,'explore')
 suggest(turn.question)
}
function analyze(turn){
 if(busy.value||!canAnalyze.value)return
 if(!window.confirm('将问题、最近最多 3 轮对话和匹配资料发送给 DeepSeek，可能产生 API 费用。请避免提交敏感信息。继续本次研判？'))return
 const chat=current.value
 const next={id:uid(),question:turn.question,country:turn.result.markets[0],strategy:'assisted',state:'pending',result:null,error:''}
 const index=chat.turns.indexOf(turn)
 next.contextEnd=index
 chat.turns.push(next)
 run(chat,next,index)
}
const errorMessages={STALE_SNAPSHOT:'请更新市场评估后再试。',NO_STANDARD_EVIDENCE:'标准模式下未找到匹配的目标国资料，未调用模型。可切换探索模式查看待核验资料。',NO_REVIEWED_EVIDENCE:'没有匹配的目标国人工复核资料，本轮未调用模型。可调整问题或取消仅用已人工复核资料。',MODEL_NOT_CONFIGURED:'模型未配置，请在后端配置密钥并启用模型。',MODEL_TIMEOUT:'回答超时了，可以缩小问题范围后重试。',MODEL_CONNECTION_FAILED:'模型服务连接中断，请检查后端网络或代理。',MODEL_AUTH_FAILED:'模型服务认证失败，请核对后端密钥与权限。',MODEL_RATE_LIMITED:'模型服务限流或额度受限，请稍后重试。',MODEL_CONFIG_INVALID:'模型请求配置有误，请核对模型名称和参数。',MODEL_UPSTREAM_ERROR:'模型服务暂时异常，请稍后重试。',MODEL_OUTPUT_TRUNCATED:'回答超出长度限制，可以缩小范围后重试。',MODEL_RESPONSE_INVALID:'模型返回格式异常，本轮回答未展示。',MODEL_EVIDENCE_INVALID:'回答未通过引用校验，本轮内容未展示。'}
async function check(){checking.value=true;try{status.value=(await api.get('/model/status')).data}catch{status.value=null}finally{checking.value=false}}
function scrollBottom(){nextTick(()=>{if(feed.value)feed.value.scrollTo({top:current.value.turns.length?feed.value.scrollHeight:0,behavior:current.value.turns.length?'smooth':'instant'})})}
function scrollToTurn(id){nextTick(()=>{const el=feed.value?.querySelector(`[data-turn-id="${id}"]`);if(el)feed.value.scrollTo({top:el.getBoundingClientRect().top-feed.value.getBoundingClientRect().top+feed.value.scrollTop-22,behavior:'smooth'})})}
function resizeInput(){nextTick(()=>{if(input.value){input.value.style.height='auto';input.value.style.height=Math.min(input.value.scrollHeight,160)+'px'}})}
function newChat(country='',industry=current.value.industry,reviewMode=current.value.reviewMode){if(busy.value)return;const c=makeChat(country,industry,reviewMode);chats.value.unshift(c);activeId.value=c.id;showHistory.value=false;scrollBottom();nextTick(()=>input.value?.focus())}
function switchChat(id){if(busy.value)return;activeId.value=id;showHistory.value=false;resizeInput();scrollBottom()}
function changeScope(key,value){value=value||'';if(busy.value||current.value[key]===value)return;const c=current.value;if(c.turns.length){newChat(key==='country'?value:c.country,key==='industry'?value:c.industry,key==='reviewMode'?value:c.reviewMode);current.value.draft=c.draft;resizeInput()}else c[key]=value}
function source(turn,id){return turn.result?.evidence?.find(r=>r.id===id)}
function safeUrl(url){try{const u=new URL(url);return ['https:','http:'].includes(u.protocol)?u.href:undefined}catch{return undefined}}
function tableItems(result){
 if(result.annual_metrics?.length)return result.annual_metrics
 const items=(result.direct_answers||[]).filter(i=>i.measurement)
 return items.length>1?items:[]
}
function paragraphs(result){
 const table=tableItems(result).length
 return (result.direct_answers||[]).filter(i=>!i.retail && !(table && i.measurement))
}
function visibleNotes(result){
 const notes=result.gaps||[]
 return result.related?.length ? notes.filter(note=>!note.startsWith('没有找到能直接回答这个问题的资料')) : notes
}
function answerText(result,includeReading=false){return [result.notice,result.scope_note,result.assessment?.conclusion,result.rankingText,...(result.question_answers||[]).map(a=>a.question+'\n'+a.text),result.assessment?.rationale,...(result.assessment?.limitations||[]),...(result.recommendations||[]).map(i=>i.text+'：'+i.rationale),result.general_advice,...(result.direct_answers||[]).map(i=>i.text),...(result.analogies||[]).map(i=>i.text),...(includeReading?result.annual_metrics||[]:[]).map(i=>i.text),...visibleNotes(result),...(includeReading && result.registrations ? [result.registrations.summary||result.answer,result.registrations.credit,result.registrations.source,result.registrations.license] : []),...(includeReading && result.lookup_guide ? ['查找建议（非直接依据） '+result.lookup_guide.text,...result.lookup_guide.links.map(l=>l.label+' '+(safeUrl(l.url)||''))] : []),...(includeReading && result.related||[]).map(r=>'相关资料（仅供阅读） '+r.title+' '+(safeUrl(r.url)||''))].filter(Boolean).join('\n\n')}
function historyBefore(chat,index){return chat.turns.slice(0,index).filter(t=>t.state==='done').slice(-3).flatMap(t=>[{role:'user',content:t.question.slice(0,2000)},{role:'assistant',content:answerText(t.result).slice(0,2000)||'本轮没有足够依据形成结论。'}])}
async function run(chat,turn,index){
 const active={controller:new AbortController(),chat,turn};request.value=active;turn.state='pending';turn.error='';scrollBottom()
 try{
  if(turn.local==='advice'){
   if(turn.strategy==='ranking'){
    const {data}=await api.post('/decision/trade/research',{...turn.study?.plan,question:turn.question,use_model:false},{signal:active.controller.signal})
    if(request.value!==active)return
    if(turn.study?.version && turn.study.version!==data.version){
     turn.state='error'
     turn.error='贸易数据已更新，请重新评估后再解读排名。'
     return
    }
    turn.result=rankingSummary(data)
    if(turn.continuation)turn.result.notice='当前使用本地排名。要获取下一步建议，请启用智能分析后再追问。'
    turn.state='done'
    return
   }
   const run_id=uid()
   const signal=active.controller.signal
   turn.phase='正在提交研究需求'
   const timer=setInterval(async()=>{
    try{
     const {data}=await api.get('/decision/progress/'+run_id,{signal,timeout:1800})
     if(data.stage&&request.value===active)turn.phase=data.stage
    }catch{/* Progress is optional on multi-worker servers. */}
   },2200)
   let data
   try{
    const response=await api.post('/decision/trade/advice',{run_id,question:turn.question,scope:turn.study?.plan,version:turn.study?.version},{timeout:260000,signal})
    data=response.data
   }catch(error){
    data=recoverRanking(error.response?.data?.detail,turn.study?.version)
    if(!data)throw error
   }finally{clearInterval(timer)}
   if(request.value!==active)return
   if(turn.continuation && data.model_used && !data.recommendations?.length){
    data.notice='本轮没有生成具体行动建议，以下保留候选市场比较。'
   }
   turn.result=data
   turn.state='done'
   return
  }
  if(turn.local==='trade'){
   const db=w.data||(await import('./tradeSnapshot.json')).default
   if(request.value!==active)return
   turn.result=tradeAnswer(w.data?.markets||db.markets,turn.country,turn.question,chat.turns[index-1]?.result?.trade)
   turn.state='done'
   return
  }
  if(turn.local){
   const {registrationAnswer}=await import('./registrationAnswer')
   if(request.value!==active)return
   const prior=chat.turns[index-1]
   if(!turn.country){turn.state='error';turn.error='品牌与车型数据每次查询一个市场。请在问题中写明一个国家或地区，例如新加坡或美国加州。';return}
   turn.result=registrationAnswer(turn.country,turn.question,prior?.state==='done'&&prior.country===turn.country?prior.result?.registration:undefined)
   turn.state='done'
   return
  }
  const {data}=await askQuestion({planning:!!turn.planning,semantic:!!status.value?.semantic_available && semantic.value,strategy:turn.strategy||'lookup',review_mode:chat.reviewMode,country:turn.country||chat.country,industry:chat.industry,question:turn.question,history:historyBefore(chat,index)},{signal:active.controller.signal,timeout:turn.planning?155000:135000});if(request.value===active){turn.result=data;turn.state='done'}}
 catch(e){if(request.value!==active)return;turn.state='error';const detail=e.response?.data?.detail;turn.error=e.response?.status===401?'登录已失效，请重新登录。':errorMessages[detail?.code]||(e.response?.status===422&&turn.local==='advice'?'请使用 2020–2025 年，推荐 1–20 个市场，问题不超过 500 字。':'')||(e.code==='ECONNABORTED'?'等待回答超时，请检查后端后重试。':!e.response?'无法连接后端，请确认服务正在运行。':'回答生成失败，请稍后重试。');if(detail?.request_id)turn.error+=` 错误编号：${detail.request_id}`}
 finally{if(request.value===active){request.value=null;scrollToTurn(turn.id);nextTick(()=>input.value?.focus({preventScroll:true}))}}
}
function submit(){const chat=current.value,q=chat.draft.trim();if(!q||busy.value||checking.value)return
 settingsOpen.value=false
 if(chat.fromPage && chat.turns.length){chat.local='';chat.study=null;chat.fromPage=false}
 const priorStudy=previousRanking(q,chat.turns.at(-1))
 const local=priorStudy?'advice':routeQuestion(q,chat.country,chat.turns.at(-1)?.local,topic.value)
 const rankingOnly=local==='advice'&&(!tradeAI.value||!preferAI.value)
 if(local==='advice'&&!rankingOnly&&!window.confirm('将问题和贸易评估资料发送至模型，需求解析与研判可能分别计费。继续吗？'))return
 const country=local==='registration'?registrationCountry(q,chat.turns.at(-1)?.local==='registration'?chat.turns.at(-1).country:chat.country):chat.country
 const turn={country,local,study:priorStudy||chat.study,continuation:!!priorStudy,id:uid(),question:q,planning:!!(canAnalyze.value&&preferAI.value&&planning.value),strategy:rankingOnly?'ranking':local|| (canAnalyze.value&&preferAI.value?'assisted':'lookup'),state:'pending',result:null,error:''};chat.turns.push(turn);if(chat.turns.length===1)chat.title=q.slice(0,28);chat.draft='';resizeInput();run(chat,turn,chat.turns.length-1)}
function retry(turn){if(busy.value)return;if(['assisted','advice'].includes(turn.strategy)&&!window.confirm('重新请求 DeepSeek 可能产生 API 费用，继续吗？'))return;run(current.value,turn,turn.contextEnd??current.value.turns.indexOf(turn))}
function stop(){const active=request.value;if(!active)return;request.value=null;active.turn.state='cancelled';active.controller.abort();scrollBottom()}
function onKey(e){if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();submit()}}
function suggest(q){current.value.draft=q;resizeInput();nextTick(()=>input.value?.focus())}
async function copy(turn){try{await navigator.clipboard.writeText(answerText(turn.result,true));copied.value=turn.id;setTimeout(()=>{if(copied.value===turn.id)copied.value=''},2000)}catch{turn.copyError='复制失败，请选择回答文字手动复制。'}}
function callLabel([plan,analysis]){
 const mode=analysis.thinking_confirmed?'已确认思考模式':analysis.thinking_requested?'已请求思考，接口未确认':'接口未确认思考'
 return analysis.model+' · 需求解析与市场解读已完成 · '+mode
}
function writeReport(turn){
 const result=turn.result
 const sources=(result.evidence||[]).map(x=>[x.title,safeUrl(x.url)].filter(Boolean).join(' ')).join('\n')
 const source=turn.study&&turn.study.version===result.study?.version?turn.study:result.study
 if(!source){
  w.draft(undefined,[turn.question,answerText(result,true),sources].filter(Boolean).join('\n\n'),turn.question.slice(0,65))
  return
 }
 const a=result.assessment||{}
 const action=result.recommendations?.[0]
 const draft=[result.model_attempted&&!result.model_used&&'本次仅采用本地量化排名。',a.conclusion&&'## 初步判断\n'+a.conclusion,
   ...(result.question_answers||[]).map(pair=>'## '+pair.question+'\n'+pair.text),
   a.rationale&&'## 选择理由\n'+a.rationale,
   action&&'## 优先核查\n'+action.text+(action.rationale?'\n'+action.rationale:''),
   (a.limitations?.length||result.gaps?.length)&&'## 决策边界\n'+[...(a.limitations||[]),...(result.gaps||[])].slice(0,2).join('\n'),
   sources&&'## 资料来源\n'+sources].filter(Boolean).join('\n\n')
 w.draft(source,draft||'当前资料不足以形成市场建议。',(source?.plan?.region||turn.country||'目标市场')+'纯电乘用车市场研究')
}
onMounted(check);onBeforeUnmount(stop)
</script>

<template>
<section class="evidence-chat" aria-label="智能问答对话工作区">
 <button v-if="showHistory" class="chat-history-backdrop" aria-label="关闭对话列表" @click="showHistory=false"/><aside id="qa-conversation-list" class="chat-history" :class="{open:showHistory}" @keydown.esc="showHistory=false"><div class="history-heading"><strong>最近对话</strong><button class="chat-icon" aria-label="收起对话列表" @click="showHistory=false"><X :size="18"/></button></div>
  <button class="new-chat" :disabled="busy" @click="settingsOpen=false;newChat()"><Plus :size="17"/>新建对话</button>
  <p class="history-label">本次会话</p>
  <nav aria-label="最近对话"><button v-for="chat in chats" :key="chat.id" :class="{active:chat.id===activeId}" :disabled="busy" @click="switchChat(chat.id)"><MessageSquare :size="15"/><span>{{chat.title}}</span></button></nav>
  <div class="history-note"><BookOpen :size="17"/><p>结论有据，来源可查。</p><small>对话仅在当前页面保存。刷新或退出后清除。</small></div>
 </aside>
 <div class="chat-main">
  <header class="chat-header">
   <div class="chat-brand"><button class="history-toggle" aria-label="展开对话列表" :aria-expanded="showHistory" aria-controls="qa-conversation-list" title="最近对话" @click="showHistory=!showHistory"><MessageSquare :size="19"/></button><strong>AI 研究助手</strong></div>
   <div class="active-scope">
   <button v-if="topic" @click="settingsOpen=!settingsOpen">{{topicNames[topic]}}</button>
   <el-select v-else filterable clearable placeholder="不限市场" :model-value="current.country"  aria-label="问答目标国家" :disabled="busy" @update:model-value="v=>changeScope('country',v)"><el-option v-for="c in countryNames" :key="c" :label="c" :value="c"/></el-select>
   <button ref="settingsButton" aria-controls="qa-settings" :aria-expanded="settingsOpen" class="settings-button" @click="settingsOpen=!settingsOpen"><SlidersHorizontal :size="16"/>设置</button>
   </div>
   <div id="qa-settings" v-show="settingsOpen" class="chat-scope" @keydown.esc="settingsOpen=false;settingsButton.focus()">
   <label for="qa-route">问题类型</label>
   <select id="qa-route" class="qa-topic" aria-label="问题类型" :value="topic" @change="selectTopic($event.target.value)" :disabled="busy">
    <option value="">自动识别问题</option><option value="trade">全球进口数据</option>
    <option value="registration">品牌与车型数据</option><option value="advice">市场排名解读</option>
   </select>
   <template v-if="!topic">
   <label v-if="canAnalyze">回答方式
    <select v-model="preferAI" aria-label="回答方式" :disabled="busy||checking">
     <option :value="true">智能分析 · DeepSeek</option>
     <option :value="false">资料直查 · 免费</option>
    </select>
   </label>
   <label v-if="canAnalyze&&preferAI"><input type="checkbox" v-model="planning" :disabled="busy">复杂问题智能补查</label>
   <EvidenceMode :model-value="current.reviewMode" :disabled="busy" @update:model-value="v=>changeScope('reviewMode',v)"/>
   <label v-if="status?.semantic_available" class="semantic-toggle" title="只查当前资料范围，按语义和关键词补充阅读线索，不调用付费模型">
    <input v-model="semantic" type="checkbox" :disabled="busy">语义补查
   </label>
   <small v-if="canAnalyze&&preferAI">每次提问最多调用 {{planning?2:1}} 次模型，最多发送最近三轮对话。</small>
   <span class="connection-state"  :class="{ready:canAnalyze}"><i/>{{checking?'正在读取服务状态':canAnalyze?(preferAI?'DeepSeek 智能分析':'资料直查'):status?'资料直查 · 模型未启用':'状态读取失败 · 资料直查'}}</span>
   </template>
   <span v-else>选择“自动识别问题”可恢复国别问答。</span>
  </div>
   <div class="chat-header-actions"><button class="chat-icon" :disabled="busy" title="刷新模型状态" aria-label="刷新模型状态" @click="check"><RefreshCw :size="16"/></button><button class="mobile-new chat-icon" :disabled="busy" aria-label="新建对话" @click="settingsOpen=false;newChat()"><Plus :size="19"/></button></div>
  </header>
  <div ref="feed" class="chat-feed" role="log" aria-label="对话消息" :aria-busy="busy">
   <div v-if="!current.turns.length" class="chat-welcome"><div class="welcome-symbol"><Sparkles :size="28"/></div><p>有依据地探索新市场</p><h1>今天想研究什么？</h1><span>{{topic?topicNames[topic]:'可在问题中写明国家或地区'}} · {{current.industry}}</span><div class="chat-suggestions"><button v-for="q in examples" :key="q" @click="suggest(q)">{{q}}<ArrowUp :size="16"/></button></div></div>
   <div v-else class="chat-transcript">
    <article v-for="(turn,index) in current.turns" :key="turn.id" :data-turn-id="turn.id" class="chat-turn">
     <div class="chat-user"><span class="chat-sr">你：</span><p>{{turn.question}}<small v-if="turn.strategy==='assisted'"> · 智能分析模式</small></p></div>
     <div class="chat-assistant"><div class="assistant-avatar" aria-hidden="true">远</div><div class="assistant-body">
      <div v-if="turn.state==='pending'" class="chat-thinking" role="status"><Search :size="16"/><span>{{turn.phase||'正在检索依据与组织回答'}}</span><i/><i/><i/></div>
      <div v-else-if="turn.state==='cancelled'" class="chat-interrupted"><p>已停止等待本轮回答。</p><small>模型端请求可能继续处理，本轮不计入追问上下文。</small><button v-if="index===current.turns.length-1" class="chat-action" :disabled="busy" @click="retry(turn)"><RefreshCw :size="14"/>重新生成</button></div>
      <div v-else-if="turn.state==='error'" class="chat-failure" role="alert"><p>{{turn.error}}</p><button v-if="index===current.turns.length-1" class="chat-action" :disabled="busy" @click="retry(turn)"><RefreshCw :size="14"/>重试本轮</button></div>
      <template v-else-if="turn.result">
       <p v-if="turn.result.unreviewed_source_ids?.length" role="note" style="color:#895311">本次引用中有 {{turn.result.unreviewed_source_ids.length}} 份资料未经人工复核，请对照原文。</p>
       <p v-if="turn.result.notice" class="lookup-notice" role="status">{{turn.result.notice}}</p>
       <p v-if="turn.result.scope_note" class="lookup-notice">{{turn.result.scope_note}}</p>
       <AIJudgment :result="turn.result">
        <div v-if="turn.result.study?.items.length" class="lookup-table ranking-table" tabindex="0" role="region" aria-label="候选市场对比">
         <table>
          <caption>纯电乘用车进口 · 按综合评分排序</caption>
          <thead><tr><th scope="col">市场</th><th scope="col">{{turn.result.study.plan.year}} 年进口额</th><th scope="col">同比</th><th scope="col">三年复合增速</th><th scope="col">中国来源占比</th></tr></thead>
          <tbody><tr v-for="row in turn.result.study.items" :key="row.code">
           <th scope="row">{{row.rank}}. {{row.name}}</th><td>{{money(row.total)}}</td>
           <td>{{growthText(row.growth)}}</td><td>{{growthText(row.cagr)}}</td>
           <td>{{Number.isFinite(row.share)?(row.share*100).toFixed(1)+'%':'—'}}</td>
          </tr></tbody>
         </table>
        </div>
       </AIJudgment>
       <details v-if="turn.result.study" class="chat-detail">
        <summary>查看计算依据与工具结果</summary>
        <p>数据版本 {{turn.result.version.slice(0,12)}} · UN Comtrade · 熵权 TOPSIS · 聚类 · 偏好敏感性</p>
        <p v-for="r in turn.result.study.items" :key="r.code">{{r.name}}　{{r.score}} 分 · {{r.segment}} {{r.small_base?' · 小基数':''}} {{r.sensitive?' · 排名对偏好敏感':''}}
         <span v-if="r.months"> · 月度覆盖 {{r.months.filter(n=>n!=null).length}} / 12</span>
         <span v-if="r.origins"> · 进口来源 {{r.origins.map(x=>x.name).join('、')||'无完整分布'}}</span>
         <span v-if="turn.result.tools.includes('forecast')">{{r.backtest?' · 历史回测 WAPE '+r.backtest.wape+'%（基线 '+r.backtest.baseline+'%）':' · 缺少回测记录'}}</span>
        </p>
       </details>

       <div v-if="turn.result.general_advice" class="chat-answer-section"><h2>通用分析</h2><small>未检索到可引用依据，以下内容基于模型知识。</small><p>{{turn.result.general_advice}}</p></div>
       <div v-if="tableItems(turn.result).length" class="lookup-table" tabindex="0" role="region" aria-label="年度指标对照">
        <table><thead><tr><th>市场</th><th>指标与来源</th><th>年度数值</th><th v-if="tableItems(turn.result).some(i=>i.measurement.change)">同比变化</th></tr></thead>
        <tbody><tr v-for="item in tableItems(turn.result)" :key="item.text">
         <th scope="row">{{item.measurement.market}}</th>
         <td><a v-for="id in item.source_ids" :key="id" :title="source(turn,id)?.title" :href="safeUrl(source(turn,id)?.url)" target="_blank" rel="noopener noreferrer">{{item.measurement.metric}} ↗</a></td>
         <td><div v-for="v in item.measurement.values" :key="v.year"><small>{{v.year}} 年</small> <strong>{{v.amount}}</strong></div></td>
         <td v-if="tableItems(turn.result).some(i=>i.measurement.change)">{{item.measurement.change||'—'}}</td>
        </tr></tbody></table>
       </div>
       <component v-if="turn.result.direct_answers?.length && (paragraphs(turn.result).length || turn.result.direct_answers.some(i=>i.retail))" :is="turn.result.assessment?'details':'div'" :class="turn.result.assessment?'chat-detail':'chat-answer-section'">
        <summary v-if="turn.result.assessment"><BookOpen :size="14"/>{{turn.result.study?'各市场的优势与风险':'展开逐条依据与引用'}}<ChevronDown :size="14"/></summary>
        <h2 v-else-if="!tableItems(turn.result).length">依据支持的回答</h2>
       <LookupRetail v-for="entry in turn.result.direct_answers.filter(i=>i.retail)" :key="entry.source_ids[0]" :page="source(turn,entry.source_ids[0])"/>
       <div v-for="(item,n) in paragraphs(turn.result)" :key="n" class="answer-paragraph">
        <div v-if="item.topic" class="retrieved-topic"><strong>{{item.topic}}</strong><small v-if="item.via">根据「{{item.via}}」资料补查</small></div>
        <p>{{item.text}}</p><div class="citation-row"><a v-for="id in item.source_ids" :key="id" :href="safeUrl(source(turn,id)?.url)" target="_blank" rel="noopener noreferrer" :title="`${source(turn,id)?.title||id} · ${source(turn,id)?.reviewStatus||''}`"><BookOpen :size="12"/>{{source(turn,id)?.title||id}}<span>↗</span></a></div></div></component>
       <div v-if="turn.result.analogies?.length" class="chat-answer-section"><h2>跨国与综合研究参考</h2><small>同主题参考，不作为目标国法规或税率依据。</small><div v-for="(item,n) in turn.result.analogies" :key="n" class="answer-paragraph"><p>{{item.text}}</p><div class="citation-row"><a v-for="id in item.source_ids" :key="id" :href="safeUrl(source(turn,id)?.url)" target="_blank" rel="noopener noreferrer">{{source(turn,id)?.country}} · {{source(turn,id)?.title||id}} ↗</a></div></div></div>
       <div v-if="visibleNotes(turn.result).length" class="chat-answer-section chat-gaps"><h2>{{turn.result.calls?callLabel(turn.result.calls):turn.result.model_used?'仍需核查':'口径与限制'}}</h2><ul><li v-for="(gap,n) in visibleNotes(turn.result)" :key="n">{{gap}}</li></ul></div>
       <p v-if="!turn.result.scope_note&&!turn.result.registrations&&!turn.result.assessment&&!turn.result.recommendations?.length&&!turn.result.general_advice&&!turn.result.direct_answers?.length&&!turn.result.analogies?.length&&!turn.result.gaps?.length" class="chat-empty-answer">本轮尚无足够依据支持结论，可以补充产品、年份或缩小问题范围。</p>
       <section v-if="turn.result.registrations" class="next-lookup registration-data" aria-label="泰国新车登记量">
        <h3>{{turn.result.registrations.summary?'相关指标 · ':''}}{{turn.result.registrations.latest?'最近有记录的月份 · ':''}}{{turn.result.registrations.summary||turn.result.answer}}</h3>
        <div class="month-grid">
         <div v-for="row in turn.result.registrations.rows" :key="row.period">
          <small>{{row.period}}</small><strong>{{row.units==null?'未收录':row.units.toLocaleString('zh-CN')+' 辆'}}</strong>
         </div>
        </div>
        <small>泰国全国 · 公开整理版，未人工复核 · 按车型筛选并汇总</small>
        <a :href="safeUrl(turn.result.registrations.source)" target="_blank" rel="noopener noreferrer">{{turn.result.registrations.credit}} ↗</a>
        <a :href="safeUrl(turn.result.registrations.license)" target="_blank" rel="noopener noreferrer">CC BY 4.0</a>
       </section>
       <section v-if="turn.result.lookup_guide" class="next-lookup" aria-label="查找建议">
        <h3>接下来可以怎么查</h3>
        <p>{{turn.result.lookup_guide.text}}</p>
        <a v-for="link in turn.result.lookup_guide.links" :key="link.url" :href="safeUrl(link.url)" target="_blank" rel="noopener noreferrer">{{link.label}} ↗</a>
        <small v-if="turn.result.lookup_guide.links.length">外部查询入口，未自动读取本次所需的数据。</small>
        <div v-if="turn.result.lookup_guide.prompts.length">
          <small>继续查库 · 点击填入提问框</small>
          <button v-for="prompt in turn.result.lookup_guide.prompts" :key="prompt" type="button" :disabled="busy" @click="suggest(prompt)">{{prompt}}</button>
        </div>
       </section>
       <section v-if="turn.result.related?.length" class="semantic-reading" aria-label="语义补查结果">
         <h3>{{turn.result.direct_answers?.length?'可能相关的资料':'找到相关资料，尚无直接结论'}}</h3>
         <small>根据语义和关键词匹配，供阅读原文，未作为直接结论的依据。</small>
         <article v-for="r in turn.result.related" :key="r.id">
           <a :href="safeUrl(r.url)" target="_blank" rel="noopener noreferrer">{{r.title}} ↗</a>
           <small>{{r.country}} · {{r.publisher}} · {{reviewLabel(r)}}</small>
           <p>{{r.summary}}</p>
         </article>
       </section>
       <p v-if="turn.result.query_preprocessing?.semantic_status==='unavailable'" class="lookup-notice">语义补查暂不可用，已保留资料直查结果。</p>
       <details v-if="turn.result.query_preprocessing" class="chat-detail chat-preprocessing"><summary><Search :size="14"/>检索过程 <span>本地资料库</span><ChevronDown :size="14"/></summary>
        <p v-if="turn.result.query_preprocessing.semantic_status==='hybrid'">本地语义补查 · 新增 {{turn.result.related?.length||0}} 条阅读线索</p>
        <p v-if="turn.result.query_preprocessing.expanded_terms?.length">补充检索词　{{turn.result.query_preprocessing.expanded_terms.join('、')}}</p>
        <p v-if="turn.result.query_preprocessing.plan">智能补查 · {{turn.result.query_preprocessing.plan.status==='failed'?'规划未完成，沿用本地检索':turn.result.query_preprocessing.plan.added.join('、')||'没有新增依据'}}</p>
        <ol v-if="turn.result.query_preprocessing.retrieval_steps?.length" class="retrieval-steps">
         <li v-for="(step,n) in turn.result.query_preprocessing.retrieval_steps" :key="n">
          <span>{{step.country}} · {{step.topic}}</span>
          <small>{{step.via?step.via+' → ':''}}{{step.stage}}</small>
         </li>
        </ol>
        <p v-else>识别主题：{{turn.result.query_preprocessing.topics.join('、')||'未识别明确主题'}}</p><p v-if="turn.result.query_preprocessing.keywords.length">检索关键词：{{turn.result.query_preprocessing.keywords.join('、')}}</p><p v-if="turn.result.query_preprocessing.years.length">提问年份：{{turn.result.query_preprocessing.years.join('、')}}（不代表资料数据期）</p><p v-if="turn.result.query_preprocessing.term_expansions.length">术语扩展：{{turn.result.query_preprocessing.term_expansions.map(t=>t.term+' → '+t.search_term).join('；')}}</p><small>{{turn.result.query_preprocessing.used_history?'本轮为短追问，检索参考了上一轮问题主题。':'按本轮问题识别检索主题。'}} 原始提问保留用于回答，预处理不额外调用模型。</small></details>
       <details v-if="turn.result.tips?.length" class="chat-detail chat-tips"><summary><Sparkles :size="14"/>温馨提示 <span>{{turn.result.tips.length}} 项</span><ChevronDown :size="14"/></summary><QAGuidance :tips="turn.result.tips" :sources="turn.result.evidence||[]" requested/></details>
       <details v-if="turn.result.evidence?.length" class="chat-detail chat-sources"><summary><BookOpen :size="14"/>来源与资料版本 <span>{{turn.result.evidence.length}} 条</span><ChevronDown :size="14"/></summary><article v-for="r in turn.result.evidence" :key="r.id"><a :href="safeUrl(r.url)" target="_blank" rel="noopener noreferrer">{{r.title}} ↗</a><small>{{r.id}} · {{r.country}} · 版本 {{r.version||1}} · {{reviewLabel(r)}}</small><p>{{r.period}}</p><p>{{r.scope}}</p><p v-if="r.summary">{{r.summary}}</p><template v-for="ref in r.references||[]" :key="ref.url"><a v-if="ref.url!==r.url" :href="safeUrl(ref.url)" target="_blank" rel="noopener noreferrer">{{ref.title}} ↗</a></template><ResearchDetails :record="r"/></article></details>
       <div v-if="index===current.turns.length-1" class="lookup-actions">
        <button v-if="!turn.continuation && turn.result.study?.items.length && tradeAI && preferAI && !turn.result.recommendations?.length" :disabled="busy" @click="suggest('针对这批候选市场，下一步怎么做？')">下一步怎么做？</button>
        <button v-if="turn.result.suggest_explore" :disabled="busy" @click="explore(turn)">在探索模式重新提问 ↗</button>
        <small v-if="canAnalyze && turn.result.markets?.length===1 && turn.result.evidence?.length>5">研判一次最多使用 5 份资料。可选一个主题继续提问。</small>
        <button v-if="canAnalyze && !turn.result.registrations && !turn.result.unsupported_breakdown && !turn.result.exact_code && turn.strategy!=='assisted' && turn.result.evidence?.length<=5 && (turn.result.evidence?.length || !turn.result.query_preprocessing?.retrieval_steps?.length) && turn.result.markets?.length===1" :disabled="busy" @click="analyze(turn)">用 DeepSeek 进一步研判 · {{turn.result.markets[0]}}</button>
        <button v-if="turn.result.direct_answers?.length && turn.result.markets?.length===1 && ['泰国','印度尼西亚'].includes(turn.result.markets[0])" :disabled="busy" @click="suggest(turn.result.markets[0]==='泰国'?'那印尼呢？':'那泰国呢？')">{{turn.result.markets[0]==='泰国'?'那印尼呢？':'那泰国呢？'}}</button>
       </div>
       <div class="chat-answer-footer"><button v-if="turn.result.assessment || turn.result.direct_answers?.length || turn.result.registrations?.rows?.length" class="chat-action" @click="writeReport(turn)">生成研究报告 →</button><button class="chat-action" @click="copy(turn)"><Check v-if="copied===turn.id" :size="14"/><Copy v-else :size="14"/>{{copied===turn.id?'已复制':'复制'}}</button><button v-if="index===current.turns.length-1" class="chat-action" :disabled="busy" @click="retry(turn)"><RefreshCw :size="14"/>重新生成</button><small>{{turn.result.calls?callLabel(turn.result.calls):turn.result.model_used?'模型已生成 · 已核对引用编号':turn.result.model_attempted?'模型未返回可用结果':'资料直查 · 未调用模型'}}<template v-if="turn.result.model_usage?.total_tokens"> · {{turn.result.model_usage.total_tokens.toLocaleString()}} tokens</template></small></div><small v-if="turn.copyError" role="status">{{turn.copyError}}</small>
      </template>
     </div></div>
    </article>
   </div>
  </div>
  <div class="chat-composer-wrap"><form class="chat-composer" @submit.prevent="submit"><label class="chat-sr" for="chat-question">输入出海问题</label><textarea id="chat-question" ref="input" v-model="current.draft" rows="1" :maxlength="topic==='advice'?500:2000" placeholder="向远航提问，或继续追问…" :disabled="busy" @input="resizeInput" @keydown="onKey"/><div class="composer-bottom"><span>{{busy?'正在生成回答…':'Enter 发送 · Shift + Enter 换行'}}</span><button v-if="busy" type="button" class="chat-send chat-stop" aria-label="停止等待" title="停止等待本次回答" @click="stop"><Square :size="16" fill="currentColor"/></button><button v-else type="submit" class="chat-send" :disabled="checking||!current.draft.trim()" aria-label="发送消息"><ArrowUp :size="19"/></button></div></form><div class="chat-footnote">
   <template v-if="!topic">
   {{checking?'正在检查模型配置…':canAnalyze&&preferAI?'问题、近期对话及匹配资料可能发送至 DeepSeek 并计费，请勿输入敏感信息。':'资料直查 · 不调用付费模型'}}
   </template>
   <span v-else-if="topic==='advice'">
    <template v-if="current.study">沿用 {{current.study.plan.year}} 年 · {{current.study.plan.region}} · {{current.study.plan.profile}}偏好。</template>
    {{tradeAI&&preferAI?'需求解析与模型解读可能计费。':'将根据贸易数据免费计算排名。'}}
   </span>
   <span v-else>仅查询本地快照，不调用模型。请在问题中注明国家和年份。</span>
  </div></div>
 </div>
</section>
</template>

<style scoped>
/* Chat workspace fills the available canvas. */
.evidence-chat{display:grid;grid-template-columns:224px minmax(0,1fr);height:calc(100dvh - 170px);min-height:460px;max-height:none;margin:0;overflow:hidden;background:#fff;color:#26343e;border:0;border-radius:0;font-size:15px}
.evidence-chat button{font-family:inherit;cursor:pointer;transition:background .16s,color .16s,border-color .16s}
.evidence-chat button:disabled{cursor:not-allowed;opacity:.45}
.evidence-chat .chat-history{position:relative;width:auto;height:auto;z-index:auto;display:flex;flex-direction:column;min-height:0;background:#f7f8fa;border-right:1px solid #edf0f2;padding:26px 16px 18px}
.evidence-chat .chat-history span{display:inline}
.new-chat{display:flex;align-items:center;justify-content:center;gap:10px;padding:14px 12px;margin:0 0 30px;border:1px solid #263e49;border-radius:12px;background:#263e49;color:white;font-size:14px;font-weight:550}
.new-chat:hover{background:#355662}
.history-label{margin:0 10px 12px;font-size:12px;color:#7c8993}
.chat-history nav{flex:1;overflow:auto}
.chat-history nav button{display:flex;align-items:center;gap:10px;width:100%;margin:0 0 6px;padding:13px 12px;border:0;border-radius:10px;background:none;color:#61717d;text-align:left;font-size:13px;line-height:1.6}
.chat-history nav button span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.chat-history nav button svg{flex-shrink:0}
.chat-history nav button.active{background:#e8eef1;color:#294653;font-weight:550}
.history-note{padding:18px 8px 0;border-top:1px solid #e3e9ed;color:#758691}
.history-note p{font-size:12px;line-height:1.8;margin:10px 0 8px;color:#5b6e7c}
.history-note small{display:block;font-size:11px;line-height:1.9;color:#88959f}
.chat-main{display:flex;flex-direction:column;position:relative;min-width:0;min-height:0}
.chat-header{height:auto;min-height:73px;display:flex;align-items:center;justify-content:space-between;flex-shrink:0;gap:16px;padding:20px 36px 14px;border-bottom:0}
.chat-brand{display:flex;align-items:center;gap:14px;min-width:0}
.chat-brand strong{font-size:21px;font-weight:700;white-space:nowrap;letter-spacing:-.5px}
.chat-brand strong span{font-size:19px;font-weight:450;margin-left:9px}
.chat-model{padding:0 0 0 14px;border-left:1px solid #e2e7eb;border-radius:0;background:none;color:#7b8993;font-size:12px}
.chat-header-actions{display:flex;gap:8px}
.chat-icon,.history-toggle{display:flex;align-items:center;justify-content:center;width:36px;height:36px;border:0;border-radius:9px;background:none;color:#72828d}
.chat-icon:hover,.history-toggle:hover{background:#f1f5f6;color:#284f61}
.history-toggle,.mobile-new{display:none}
.chat-scope{display:flex;flex-wrap:wrap;align-items:center;gap:10px;padding:0 36px 17px;border-bottom:1px solid #f0f3f5;flex-shrink:0}
.chat-scope :deep(.el-select){width:160px}
.chat-scope :deep(.el-select__wrapper){min-height:37px;border-radius:9px;box-shadow:0 0 0 1px #e2e8ec inset;background:#fff;font-size:14px}
.connection-state{display:flex;align-items:center;gap:7px;margin-left:auto;font-size:12px;white-space:nowrap;color:#7c8c96}
.connection-state i{width:6px;height:6px;border-radius:50%;background:#aab7bf}
.connection-state.ready i{background:#438c78}
.chat-feed{flex:1;min-height:0;overflow-y:auto;overscroll-behavior:contain;scroll-behavior:smooth;scrollbar-width:thin;scrollbar-color:#c9d3da transparent}
.chat-welcome{display:flex;flex-direction:column;align-items:center;justify-content:center;max-width:840px;min-height:100%;margin:auto;padding:35px 32px 28px}
.welcome-symbol{display:grid;place-items:center;width:62px;height:62px;margin-bottom:19px;border-radius:21px;background:#eaf3f3;color:#3a7c81}
.chat-welcome>p{margin:0 0 10px;color:#6d8591;font-size:13px;letter-spacing:1px}
.chat-welcome h1{margin:0 0 14px!important;color:#263740;font-size:36px!important;font-weight:600;line-height:1.45;letter-spacing:-1px}
.chat-welcome>span{font-size:13px;color:#7b8e99}
.chat-suggestions{display:grid;grid-template-columns:1fr 1fr;gap:13px;width:100%;margin-top:34px}
.chat-suggestions button{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:91px;padding:21px 23px;border:1px solid #e1e8ec;border-radius:15px;background:#fff;color:#465c6b;font-size:14px;line-height:1.9;text-align:left}
.chat-suggestions button:hover{background:#f4f8f9;border-color:#b6cbd4;color:#234d61}
.chat-suggestions svg{flex-shrink:0;color:#8ba1ae}
.chat-transcript{max-width:950px;margin:auto;padding:34px 42px 8px}
.chat-turn{margin-bottom:40px}
.chat-user{display:flex;justify-content:flex-end;margin:0 0 29px 56px}
.chat-user p{max-width:88%;margin:0;padding:15px 21px;border-radius:20px 20px 5px 20px;background:#eff3f5;color:#273e4c;font-size:16px;line-height:1.9;white-space:pre-wrap;overflow-wrap:anywhere}
.chat-assistant{display:flex;align-items:flex-start;gap:17px}
.assistant-avatar{display:grid;place-items:center;flex-shrink:0;width:34px;height:34px;margin-top:2px;border-radius:12px;background:#284c58;color:white;font-size:15px}
.assistant-body{min-width:0;flex:1}
.chat-answer-section{margin:0 0 27px}
.chat-answer-section h2{margin:2px 0 13px;color:#243d4c;font-size:17px;font-weight:650;line-height:1.8}
.assistant-body p,.assistant-body li{color:#354956;font-size:16px;line-height:1.95;white-space:pre-wrap;overflow-wrap:anywhere}
.assistant-body p{margin:9px 0 14px}
.assistant-body small{font-size:12px;line-height:1.85;color:#7e8e99}
.answer-paragraph{margin-bottom:21px}
.citation-row{display:flex;flex-wrap:wrap;gap:7px}
.citation-row a{display:inline-flex;align-items:center;gap:6px;max-width:100%;padding:5px 9px;border-radius:6px;background:#f0f6f8;color:#456e83;font-size:12px;line-height:1.7;text-decoration:none;overflow-wrap:anywhere}
.citation-row svg{flex-shrink:0}
.citation-row a:hover{background:#e5f0f4;text-decoration:underline}
.chat-gaps{padding-top:19px;border-top:1px solid #e8eef1}
.chat-gaps ul{margin:7px 0;padding-left:21px}
.chat-gaps li{margin:6px 0;color:#617786;font-size:14px}
.chat-detail{margin-top:10px;border-top:1px solid #e8eef1}
.chat-detail>summary{display:flex;align-items:center;gap:8px;padding:16px 0;list-style:none;cursor:pointer;color:#536e7e;font-size:13px}
.chat-detail>summary::-webkit-details-marker{display:none}
.chat-detail>summary>span{margin-left:3px;color:#91a0aa;font-size:11px}
.chat-detail>summary>svg:last-child{margin-left:auto}
.chat-detail[open]>summary>svg:last-child{transform:rotate(180deg)}
.chat-tips :deep(.qa-guidance){margin:0 0 16px;padding:20px 22px}
.chat-tips :deep(.qa-guidance p){font-size:14px}
.chat-tips :deep(.qa-guidance strong){font-size:14px}
.chat-tips :deep(.qa-tip-labels b),.chat-tips :deep(.qa-generated-tip a){font-size:12px}
.chat-sources article{padding:14px 0 19px;border-bottom:1px solid #e8eef1}
.chat-sources a{color:#467b96;font-size:14px;overflow-wrap:anywhere}
.chat-sources small{display:block;margin-top:8px}
.chat-sources p{font-size:13px;line-height:1.85;color:#728796}
.chat-answer-footer{display:flex;align-items:center;flex-wrap:wrap;gap:17px;margin:17px 0}
.chat-action{display:inline-flex;align-items:center;gap:6px;border:0;background:none;padding:6px 0;color:#758b99;font-size:12px}
.chat-action:hover{color:#24536b}
.chat-answer-footer>small{margin-left:auto;font-size:11px}
.chat-thinking{display:flex;align-items:center;gap:7px;padding:7px 0;color:#6a8595;font-size:14px}
.chat-thinking>svg{margin-right:4px}
.chat-thinking i{width:4px;height:4px;border-radius:50%;background:#7594a4;animation:chat-pulse 1.4s infinite}
.chat-thinking i:nth-last-child(2){animation-delay:.2s}
.chat-thinking i:last-child{animation-delay:.4s}
.chat-interrupted p,.chat-failure p{color:#8b684f;font-size:14px}
.chat-interrupted small{display:block}
.chat-composer-wrap{flex-shrink:0;padding:14px 40px 18px;background:#fff}
.chat-composer{max-width:850px;margin:auto;padding:19px 21px 12px;border:1px solid #d4dfe5;border-radius:22px;background:#fff;box-shadow:0 7px 30px #29465308}
.chat-composer:focus-within{border-color:#8dabbc;box-shadow:0 7px 30px #2946530d}
.chat-composer textarea{display:block;width:100%;min-height:33px;max-height:160px;padding:0;margin:0;overflow-y:auto;border:0;outline:0;resize:none;background:transparent;font:inherit;font-size:16px;line-height:1.85;color:#2b4352}
.chat-composer textarea::placeholder{color:#8b9ca8}
.composer-bottom{display:flex;align-items:center;justify-content:space-between;margin-top:12px}
.composer-bottom>span{color:#8a9ca8;font-size:11px}
.chat-send{display:grid;place-items:center;width:38px;height:38px;border:0;border-radius:50%;background:#294e60;color:#fff}
.chat-send:hover{background:#36667b}
.chat-send:disabled{background:#e1e8ed;color:#fff;opacity:1}
.chat-stop{background:#516d7a}
.chat-footnote{margin:12px 0 0;text-align:center;font-size:11px;line-height:1.7;color:#8b9aa5}
.chat-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
@keyframes chat-pulse{0%,80%,100%{opacity:.25}40%{opacity:1}}
@media(prefers-reduced-motion:reduce){.chat-thinking i{animation:none}.chat-feed{scroll-behavior:auto}}
@media(max-height:850px) and (min-width:901px){.chat-welcome{padding-top:10px;padding-bottom:10px}.welcome-symbol{width:40px;height:40px;border-radius:14px;margin-bottom:10px}.chat-welcome>p{display:none}.chat-welcome h1{font-size:31px!important;margin-bottom:8px!important}.chat-suggestions{margin-top:20px;gap:9px}.chat-suggestions button{min-height:64px;padding:12px 16px}.chat-header{min-height:63px;padding-top:14px;padding-bottom:10px}.chat-scope{padding-bottom:12px}.chat-composer-wrap{padding-top:10px;padding-bottom:13px}.chat-composer{padding-top:14px}}
@media(max-width:1150px) and (min-width:901px){.evidence-chat{grid-template-columns:185px minmax(0,1fr)}.evidence-chat .chat-history{padding:23px 12px 17px}.chat-brand strong{font-size:19px}.chat-brand strong span{font-size:17px}.chat-model{display:none}.chat-header,.chat-scope{padding-left:26px;padding-right:26px}.chat-welcome{padding-left:27px;padding-right:27px}.chat-welcome h1{font-size:32px!important}.chat-suggestions button{padding:17px 19px;font-size:13px}.chat-transcript{padding-left:27px;padding-right:27px}.chat-composer-wrap{padding-left:27px;padding-right:27px}.history-note{padding-left:5px;padding-right:5px}.history-note p{font-size:11px}}
@media(max-width:900px){.evidence-chat{display:block;position:relative;height:calc(100dvh - 164px);min-height:440px}.chat-main{height:100%}.evidence-chat .chat-history{display:none;position:absolute;top:65px;bottom:0;left:0;width:240px;z-index:5;box-shadow:12px 0 30px #243d4c18}.evidence-chat .chat-history.open{display:flex}.history-toggle,.mobile-new{display:flex}.chat-brand{gap:7px}.chat-brand strong{font-size:19px}.chat-brand strong span{font-size:17px;margin-left:7px}.chat-model{display:none}.chat-header{min-height:65px;padding:13px 17px 9px}.chat-scope{padding:0 23px 14px;gap:8px;flex-wrap:wrap}.chat-scope :deep(.el-select){width:141px}.chat-scope :deep(.el-select__wrapper){min-height:35px;font-size:13px}.connection-state{font-size:11px}.chat-transcript{padding:26px 24px 8px}.chat-assistant{gap:11px}.assistant-avatar{width:29px;height:29px;font-size:13px}.chat-user{margin-left:32px}.chat-user p{font-size:15px}.assistant-body p,.assistant-body li{font-size:15px}.chat-composer-wrap{padding:11px 24px 14px}.chat-composer{padding:17px 18px 11px;border-radius:19px}.chat-composer textarea{font-size:15px}.chat-footnote{font-size:10px}.chat-welcome{padding:24px 28px}.chat-welcome h1{font-size:30px!important}.chat-suggestions{margin-top:26px}.chat-suggestions button{font-size:13px;padding:17px 18px}.chat-answer-footer>small{font-size:10px}}
@media(max-width:600px){.chat-header{padding-left:10px;padding-right:10px}.chat-brand strong{font-size:17px}.chat-brand strong span{font-size:15px}.chat-icon,.history-toggle{width:30px}.chat-header-actions{gap:3px}.chat-scope{padding-left:17px;padding-right:17px;gap:7px}.chat-scope :deep(.el-select){width:125px}.connection-state{display:none}.chat-scope :deep(.el-select__wrapper){min-height:33px;font-size:12px}.chat-transcript{padding:24px 17px 6px}.chat-assistant{gap:9px}.assistant-avatar{width:25px;height:25px;font-size:11px}.assistant-body p,.assistant-body li{font-size:14px}.chat-answer-section h2{font-size:15px}.chat-user p{font-size:14px;padding:12px 16px;max-width:100%}.chat-user{margin-left:22px}.chat-welcome{padding:20px 22px}.welcome-symbol{width:45px;height:45px;margin-bottom:15px;border-radius:16px}.chat-welcome>p{display:none}.chat-welcome h1{font-size:26px!important;margin-bottom:10px!important}.chat-welcome>span{font-size:12px}.chat-suggestions{grid-template-columns:1fr;gap:10px;margin-top:25px}.chat-suggestions button{min-height:64px;padding:15px 17px;font-size:13px}.chat-suggestions button:nth-child(n+3){display:none}.chat-composer-wrap{padding:11px 16px 13px}.chat-composer textarea{font-size:14px}.chat-composer{padding:16px 17px 10px}.composer-bottom>span{font-size:9px}.chat-send{width:33px;height:33px}.chat-footnote{font-size:9px}.chat-action{font-size:11px}.chat-answer-footer{gap:12px}.chat-answer-footer>small{font-size:9px;margin-left:0}.citation-row a{font-size:11px}.chat-tips :deep(.qa-guidance){padding:15px}.chat-tips :deep(.qa-guidance p){font-size:13px}}


/* Focus on reading: one toolbar, an on-demand history drawer and a compact composer. */
.evidence-chat{position:relative;display:block;height:calc(100dvh - 106px);min-height:340px}
.chat-main{height:100%}
.evidence-chat .chat-history{display:none;position:absolute;inset:0 auto 0 0;width:264px;height:auto;z-index:12;box-shadow:14px 0 35px #233d5020;padding:17px 16px 20px;background:#f8fafb}
.evidence-chat .chat-history.open{display:flex}
.chat-history-backdrop{position:absolute;inset:0;width:100%;height:100%;z-index:11;border:0;background:#263d5017}
.history-heading{display:flex;align-items:center;justify-content:space-between;margin:0 0 16px;padding-left:8px;color:#385565;font-size:14px}
.history-heading strong{font-weight:550}
.history-toggle,.mobile-new{display:flex}
.chat-header{display:flex;align-items:center;gap:18px;min-height:70px;padding:15px 30px;border-bottom:1px solid #edf1f4;flex-wrap:nowrap}
.chat-brand{gap:11px;flex-shrink:0}
.chat-brand strong{font-size:19px;font-weight:550;letter-spacing:0}
.chat-model{font-size:11px;color:#82939f;padding-left:11px}
.chat-scope{display:flex;flex-wrap:wrap;align-items:center;flex-wrap:nowrap;gap:9px;margin-left:auto;padding:0;border:0;min-width:0}
.chat-scope :deep(.el-select){width:130px}
.chat-scope :deep(.el-select:nth-child(2)){width:150px}
.chat-scope :deep(.el-select__wrapper){min-height:34px;background:#fff;font-size:13px;border-radius:8px;box-shadow:0 0 0 1px #e4eaee inset}
.connection-state{margin-left:9px;font-size:11px}
.chat-header-actions{gap:4px;flex-shrink:0}
.chat-icon,.history-toggle{width:31px;height:31px}
.chat-transcript{max-width:1020px;padding:34px 48px 20px}
.chat-user{margin-bottom:29px}
.chat-user p{max-width:86%}
.chat-answer-section{margin-bottom:29px}
.answer-paragraph{margin-bottom:29px}
.chat-composer-wrap{padding:10px 36px 12px}
.chat-composer{display:grid;grid-template-columns:minmax(0,1fr) 36px;align-items:center;column-gap:13px;max-width:920px;padding:13px 15px 13px 22px;border-radius:19px;box-shadow:0 3px 20px #29465306}
.chat-composer textarea{grid-column:1;grid-row:1;min-height:30px;font-size:15px;line-height:1.8}
.composer-bottom{display:contents;margin:0}
.composer-bottom>span{display:none}
.composer-bottom .chat-send{grid-column:2;grid-row:1;width:35px;height:35px}
.chat-footnote{margin-top:7px;font-size:10px;line-height:1.7}
@media(max-width:1150px) and (min-width:901px){.chat-header{gap:12px;padding:13px 23px}.chat-brand{gap:8px}.chat-brand strong{font-size:17px}.chat-scope :deep(.el-select){width:112px}.chat-scope :deep(.el-select:nth-child(2)){width:130px}.connection-state{display:none}.chat-transcript{padding-left:40px;padding-right:40px}}
@media(max-width:900px){.evidence-chat{height:calc(100dvh - 100px);min-height:340px}.chat-header{min-height:64px;padding:12px 18px;gap:10px;flex-wrap:wrap}.chat-brand{flex:1}.chat-brand strong{font-size:18px}.chat-header-actions{order:2}.chat-scope{order:3;flex-basis:100%;margin:0;padding:0 0 0 3px;gap:8px}.chat-scope :deep(.el-select){width:138px}.chat-scope :deep(.el-select:nth-child(2)){width:150px}.connection-state{display:none}.chat-model{display:inline}.chat-transcript{padding:27px 25px 14px}.chat-composer-wrap{padding:10px 24px 12px}.chat-composer{padding:12px 13px 12px 18px;border-radius:17px}.chat-footnote{font-size:9px}}
@media(max-width:600px){.chat-header{padding:11px 12px;gap:8px}.chat-brand{gap:5px}.chat-brand strong{font-size:17px}.chat-model{display:none}.chat-scope :deep(.el-select){width:124px}.chat-scope :deep(.el-select:nth-child(2)){width:144px}.chat-scope :deep(.el-select__wrapper){font-size:12px;min-height:32px}.chat-transcript{padding:25px 18px 10px}.chat-composer-wrap{padding:9px 16px 12px}.chat-composer{padding:10px 11px 10px 16px;column-gap:8px;grid-template-columns:minmax(0,1fr) 32px}.chat-composer textarea{font-size:14px;min-height:29px}.composer-bottom .chat-send{width:32px;height:32px}.chat-footnote{font-size:8px}.evidence-chat .chat-history{width:255px}}

.lookup-actions{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.lookup-actions button{padding:8px 12px;border-radius:9px;border:1px solid #c7dae4;background:#f5fafc;color:#155878;font-size:13px}
.lookup-actions button:hover{background:#e4f1f7}
.lookup-notice{line-height:1.7;color:#895311;background:#fff8ec;padding:12px;border-radius:9px}
.lookup-table{max-width:100%;overflow-x:auto;margin:12px 0 18px}
.lookup-table table{width:100%;border-collapse:collapse;font-size:13px;color:#28414e;line-height:1.8}
.lookup-table th,.lookup-table td{padding:10px 12px;text-align:left;border:1px solid #dce7ec;font-weight:400}
.lookup-table thead th{background:#eff6fa;font-weight:600;white-space:nowrap}
.lookup-table td div{white-space:nowrap}
.lookup-table a{color:#106486;display:block}
.ranking-table caption{text-align:left;font-weight:600;margin-bottom:6px}
.ranking-table table{background:white;font-variant-numeric:tabular-nums}
.ranking-table td,.ranking-table thead th:not(:first-child){text-align:right;white-space:nowrap}
.lookup-table small{color:#5c7481;margin-right:6px}
.lookup-table tbody tr:nth-child(even){background:#f9fbfc}
.retrieved-topic{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:14px 0 6px;color:#1d5269;font-size:15px}
.retrieved-topic small,.retrieval-steps small{font-size:12px;color:#526d7d}
.retrieval-steps{padding:0;list-style:none;margin:10px 0}
.retrieval-steps li{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;padding:8px 0;border-bottom:1px solid #e4edf1;font-size:13px}
.semantic-toggle{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:#285364;cursor:pointer}
.semantic-toggle input{accent-color:#126380;width:16px;height:16px}
.semantic-reading{margin:16px 0;padding:16px 18px;border:1px solid #d8e6ec;border-radius:12px;background:#f7fafb}
.semantic-reading h3{font-size:16px;margin:0 0 5px}
.semantic-reading article{margin-top:12px;border-top:1px solid #d8e6ec;padding-top:12px}
.semantic-reading a{font-size:14px;color:#106486;font-weight:600}
.semantic-reading small{display:block;margin-top:5px;color:#5c7481}
.semantic-reading p{font-size:14px;line-height:1.7;white-space:pre-line;margin:6px 0 0;overflow-wrap:anywhere}
.next-lookup{margin:16px 0;padding:14px 18px;background:#f3f8fa;border-left:3px solid #39839e;color:#28485b;line-height:1.7;font-size:14px}
.next-lookup h3{font-size:15px;margin:0}.next-lookup p{margin:5px 0}
.next-lookup a,.next-lookup small{display:block}.next-lookup a{color:#076584;text-decoration:underline}
.next-lookup small{color:#516c79;font-size:12px;margin-top:6px}
.next-lookup button{background:white;border:1px solid #b6d3df;color:#125571;border-radius:8px;padding:7px 10px;margin:6px 8px 0 0}
.next-lookup button:hover{background:#e1eff5}
.month-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(104px,1fr));gap:8px;margin:10px 0}
.month-grid div{background:white;padding:6px 12px;border:1px solid #dae6eb;border-radius:6px}
.month-grid small{margin:0}.registration-data a{font-size:12px;display:inline-block;margin-right:12px}
.chat-footnote{color:#486173;font-size:12px}
.chat-footnote select{padding:5px 8px;margin:0 8px 0 4px;color:#125571;border:1px solid #b9d1de;background:white;border-radius:6px}
.active-scope{display:flex;align-items:center;justify-self:end;gap:12px}
.active-scope :deep(.el-select){width:132px}
.active-scope button{display:inline-flex;align-items:center;gap:6px;padding:7px 10px;border:1px solid #d9e4ea;background:white;color:#35566b;border-radius:8px;font:inherit;cursor:pointer}
.active-scope button[aria-expanded=true]{background:#eaf5f9;color:#076984}
.chat-main #qa-settings{font-size:13px;color:#405e70;padding:14px 0 0;border-top:1px solid #e4edf2;gap:12px}
#qa-settings label{display:flex;gap:6px;align-items:center}
#qa-settings select{font:inherit;padding:7px;border:1px solid #ccdae2;border-radius:7px;color:#175773;background:white}
.chat-main .chat-header{display:grid;grid-template-columns:auto 1fr auto;gap:10px 18px;min-height:unset;height:auto}
.chat-main .chat-scope{grid-row:2;grid-column:1/-1;flex-wrap:wrap;margin:0;justify-content:flex-start}
.chat-main .chat-header-actions{grid-row:1;grid-column:3}
.chat-main .chat-scope :deep(.evidence-mode){flex-wrap:wrap;min-width:0}
.chat-main .chat-scope :deep(.evidence-mode small){white-space:normal}
.qa-topic{border:1px solid #ccdae2;padding:8px;border-radius:8px;color:#175773;background:white}
</style>