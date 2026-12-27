<script setup>
import {onActivated,inject,computed,nextTick,onBeforeUnmount,onMounted,ref,shallowRef} from 'vue'
import {ArrowUp,BookOpen,Check,ChevronDown,Copy,MessageSquare,Plus,RefreshCw,Search,Square,Sparkles,X} from 'lucide-vue-next'
import {countryNames} from './countries'
import {tradeAnswer} from './trade'
import {api,askQuestion} from './api'
import ResearchDetails from './ResearchDetails.vue'
import QAGuidance from './QAGuidance.vue'
import AIJudgment from './AIJudgment.vue'

let sequence=0
const uid=()=>`${Date.now()}-${++sequence}`
const makeChat=(country='',industry='新能源汽车')=>({id:uid(),country,industry,title:'新对话',draft:'',turns:[]})
const chats=ref([makeChat()]),activeId=ref(chats.value[0].id),request=shallowRef(null),status=ref(null),feed=ref(null),input=ref(null),copied=ref(''),showHistory=ref(false)
const current=computed(()=>chats.value.find(c=>c.id===activeId.value)),busy=computed(()=>!!request.value)
const errorMessages={MODEL_NOT_CONFIGURED:'模型未配置，请在后端配置密钥并启用模型。',MODEL_TIMEOUT:'回答超时了，可以缩小问题范围后重试。',MODEL_CONNECTION_FAILED:'模型服务连接中断，请检查后端网络或代理。',MODEL_AUTH_FAILED:'模型服务认证失败，请核对后端密钥与权限。',MODEL_RATE_LIMITED:'模型服务限流或额度受限，请稍后重试。',MODEL_CONFIG_INVALID:'模型请求配置有误，请核对模型名称和参数。',MODEL_UPSTREAM_ERROR:'模型服务暂时异常，请稍后重试。',MODEL_OUTPUT_TRUNCATED:'回答超出长度限制，可以缩小范围后重试。',MODEL_RESPONSE_INVALID:'模型返回格式异常，本轮回答未展示。',MODEL_EVIDENCE_INVALID:'回答未通过引用校验，本轮内容未展示。'}
const localMode=computed(()=>current.value.local==='trade'?'trade':current.value.local==='registration'?'registration':'')
const examples=computed(()=>localMode.value==='trade'?['全球哪些市场进口额最高？','英国和德国的中国来源占比如何？','2025 年全球进口额增量排名','泰国纯电乘用车进口额同比变化如何？']:localMode.value?['英国哪个品牌贡献了最多增长？','马来西亚比亚迪和特斯拉的注册量与份额如何？','新加坡 2026 年比亚迪和特斯拉的品牌份额如何？','美国加州 2026 年纯电车型排名']:['推荐 5 个欧洲市场，比较进口规模和增长潜力','泰国市场规模有多大，近两年趋势如何？','德国充电网络的覆盖情况如何？','进入英国需要关注哪些税费与认证要求？'])
async function check(){try{status.value=(await api.get('/model/status')).data}catch{status.value=null}}
function scrollBottom(){nextTick(()=>{if(feed.value)feed.value.scrollTo({top:current.value.turns.length?feed.value.scrollHeight:0,behavior:current.value.turns.length?'smooth':'instant'})})}
function scrollToTurn(id){nextTick(()=>{const el=feed.value?.querySelector(`[data-turn-id="${id}"]`);if(el)feed.value.scrollTo({top:el.getBoundingClientRect().top-feed.value.getBoundingClientRect().top+feed.value.scrollTop-22,behavior:'smooth'})})}
function resizeInput(){nextTick(()=>{if(input.value){input.value.style.height='auto';input.value.style.height=Math.min(input.value.scrollHeight,160)+'px'}})}
function newChat(country='',industry=current.value.industry){if(busy.value)return;const c=makeChat(country,industry);chats.value.unshift(c);activeId.value=c.id;showHistory.value=false;scrollBottom();nextTick(()=>input.value?.focus())}
function switchChat(id){if(busy.value)return;activeId.value=id;showHistory.value=false;resizeInput();scrollBottom()}
function changeScope(key,value){if(busy.value||current.value[key]===value)return;const c=current.value;if(c.turns.length)newChat(key==='country'?value:c.country,key==='industry'?value:c.industry);else c[key]=value}
function source(turn,id){return turn.result?.evidence?.find(r=>r.id===id)}
function safeUrl(url){try{const u=new URL(url);return ['https:','http:'].includes(u.protocol)?u.href:undefined}catch{return undefined}}
function callLabel([plan,analysis]){
 const mode=analysis.thinking_confirmed?'已确认思考模式':analysis.thinking_requested?'已请求思考，接口未确认':'接口未确认思考'
 return analysis.model+' · 需求解析与市场解读已完成 · '+mode
}
function answerText(result){return [result.assessment?.conclusion,...(result.question_answers||[]).map(a=>a.question+"\n"+a.text),result.assessment?.rationale,...(result.assessment?.limitations||[]),...(result.recommendations||[]).map(i=>i.text+'：'+i.rationale),result.general_advice,...(result.direct_answers||[]).map(i=>i.text),...(result.analogies||[]).map(i=>i.text),...(result.gaps||[])].filter(Boolean).join('\n\n')}
function historyBefore(chat,index){return chat.turns.slice(0,index).filter(t=>t.state==='done').slice(-3).flatMap(t=>[{role:'user',content:t.question.slice(0,2000)},{role:'assistant',content:answerText(t.result).slice(0,2000)||'本轮没有足够依据形成结论。'}])}
async function run(chat,turn,index){
 const active={controller:new AbortController(),chat,turn};request.value=active;turn.state='pending';turn.error='';scrollBottom()
 try{
  if(!turn.local&&(turn.study||/(推荐|筛选|选出|优先调研|优先进入|值得进入)/.test(turn.question)&&/市场|国家/.test(turn.question))){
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
   }finally{clearInterval(timer)}
   if(request.value!==active)return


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
   turn.result=registrationAnswer(turn.country,turn.question,prior?.state==='done'?prior.result?.registration:undefined)
   turn.state='done'
   return
  }
 if(!turn.country){turn.state='error';turn.error='请在问题中写明目标国家。跨市场比较可直接问“推荐 5 个欧洲市场，比较进口规模”。';return}
 const {data}=await askQuestion({country:turn.country,industry:chat.industry,question:turn.question,history:historyBefore(chat,index)},{signal:active.controller.signal});if(request.value===active){turn.result=data;turn.state='done'}}
 catch(e){if(request.value!==active)return;turn.state='error';const detail=e.response?.data?.detail;turn.error=detail?.code==='STALE_SNAPSHOT'?'数据已更新，请重新评估市场。':detail?.code==='NO_MARKETS'?'模型已解析条件，但可比市场不足，请放宽筛选条件。':e.response?.status===404&&e.config?.url?.includes('/trade/advice')?'市场优选接口未找到（HTTP 404）。请启动新版远航后端，再重试本轮。':e.response?.status===422?'请检查输入条件，市场优选支持 2020–2025 年、最多 20 个市场。':e.response?.status===401?'登录已失效，请重新登录。':errorMessages[detail?.code]||(e.code==='ECONNABORTED'?'等待回答超时，请检查后端后重试。':!e.response?'无法连接后端，请确认服务正在运行。':'回答生成失败，请稍后重试。');if(detail?.stage)turn.error=detail.stage+' · '+turn.error;if(detail?.request_id)turn.error+=` 错误编号：${detail.request_id}`}
 finally{if(request.value===active){request.value=null;scrollToTurn(turn.id);nextTick(()=>input.value?.focus({preventScroll:true}))}}
}
function submit(){const chat=current.value,q=chat.draft.trim();if(!q||busy.value)return;const names=countryNames.filter(name=>q.includes(name)&&!countryNames.some(other=>other!==name&&other.includes(name)&&q.includes(other)))
 const targets=names.filter(name=>name!=='中国'||!/(中国来源|中国汽车|中国新能源|中国企业|中国品牌|中国的?出口)/.test(q))
 const region=/全球|欧洲|亚洲|大洋洲|非洲|南美洲|北美洲|东南亚/.test(q)
 const country=targets.length===1?targets[0]:targets.length||region?'':chat.country
 chat.country=country
 const turn={country,study:chat.study,local:localMode.value,id:uid(),question:q,state:'pending',result:null,error:''};chat.study=null;chat.turns.push(turn);if(chat.turns.length===1)chat.title=q.slice(0,28);chat.draft='';resizeInput();run(chat,turn,chat.turns.length-1)}
function retry(turn){if(busy.value)return;run(current.value,turn,current.value.turns.indexOf(turn))}
function stop(){const active=request.value;if(!active)return;request.value=null;active.turn.state='cancelled';active.controller.abort();scrollBottom()}
function onKey(e){if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();submit()}}
function suggest(q){current.value.draft=q;resizeInput();nextTick(()=>input.value?.focus())}
async function copy(turn){try{await navigator.clipboard.writeText(answerText(turn.result));copied.value=turn.id;setTimeout(()=>{if(copied.value===turn.id)copied.value=''},2000)}catch{turn.copyError='复制失败，请选择回答文字手动复制。'}}
const w=inject('workspace')
onActivated(()=>{
 if(!w.request||busy.value)return
 const {text,study,local}=w.request
 newChat()
 current.value.draft=text
 current.value.study=study
 current.value.local=local
 w.request=null;resizeInput()
})
function writeReport(turn){
 const result=turn.result
 const sources=(result.evidence||[]).map(x=>[x.title,safeUrl(x.url)].filter(Boolean).join(' ')).join('\n')
 const source=turn.study&&turn.study.version===result.study?.version?turn.study:result.study
 const a=result.assessment||{}
 const action=result.recommendations?.[0]
 const draft=[a.conclusion&&'## 初步判断\n'+a.conclusion,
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
  <button class="new-chat" :disabled="busy" @click="newChat()"><Plus :size="17"/>新建对话</button>
  <p class="history-label">本次会话</p>
  <nav aria-label="最近对话"><button v-for="chat in chats" :key="chat.id" :class="{active:chat.id===activeId}" :disabled="busy" @click="switchChat(chat.id)"><MessageSquare :size="15"/><span>{{chat.title}}</span></button></nav>
  <div class="history-note"><BookOpen :size="17"/><p>结论有据，来源可查。</p><small>对话仅在当前页面保存。刷新或退出后清除。</small></div>
 </aside>
 <div class="chat-main">
  <header class="chat-header">
   <div class="chat-brand"><button class="history-toggle" aria-label="展开对话列表" :aria-expanded="showHistory" aria-controls="qa-conversation-list" title="最近对话" @click="showHistory=!showHistory"><MessageSquare :size="19"/></button><strong>智能问答</strong><span class="chat-model">{{status?.model||'研究助手'}}</span></div>
   <div class="chat-scope" title="切换行业会开启新对话">

   <el-select :model-value="current.industry" aria-label="问答行业" :disabled="busy" @update:model-value="v=>changeScope('industry',v)"><el-option v-for="i in ['新能源汽车']" :key="i" :label="i" :value="i"/></el-select>
   <select aria-label="回答方式" :value="localMode" @change="current.local=$event.target.value" :disabled="busy" style="border:1px solid #d7e3e6;padding:7px;border-radius:8px;color:#195267;background:white"><option value="">智能问答</option><option value="trade">全球进口数据</option><option value="registration">注册数据问答</option></select>
   <span v-if="localMode" class="connection-state ready">本地计算 · 不调用模型</span>
   <span v-else class="connection-state" :class="{ready:status?.enabled&&status?.key_configured}"><i/>{{status?.enabled&&status?.key_configured?'模型已配置':status?'模型未就绪':'未读取模型状态'}}</span>
  </div>
   <div class="chat-header-actions"><button class="chat-icon" :disabled="busy" title="刷新模型状态" aria-label="刷新模型状态" @click="check"><RefreshCw :size="16"/></button><button class="mobile-new chat-icon" :disabled="busy" aria-label="新建对话" @click="newChat()"><Plus :size="19"/></button></div>
  </header>
  <div ref="feed" class="chat-feed" role="log" aria-label="对话消息" :aria-busy="busy">
   <div v-if="!current.turns.length" class="chat-welcome"><div class="welcome-symbol"><Sparkles :size="28"/></div><p>有依据地探索新市场</p><h1>今天想研究什么？</h1><span>在问题中写明国家或地区 · {{current.industry}}</span><div class="chat-suggestions"><button v-for="q in examples" :key="q" @click="suggest(q)">{{q}}<ArrowUp :size="16"/></button></div></div>
   <div v-else class="chat-transcript">
    <article v-for="(turn,index) in current.turns" :key="turn.id" :data-turn-id="turn.id" class="chat-turn">
     <div class="chat-user"><span class="chat-sr">你：</span><p>{{turn.question}}</p></div>
     <div class="chat-assistant"><div class="assistant-avatar" aria-hidden="true">远</div><div class="assistant-body">
      <div v-if="turn.state==='pending'" class="chat-thinking" role="status"><Search :size="16"/><span>{{turn.phase||'正在检索依据与组织回答'}}</span><i/><i/><i/></div>
      <div v-else-if="turn.state==='cancelled'" class="chat-interrupted"><p>已停止等待本轮回答。</p><small>模型端请求可能继续处理，本轮不计入追问上下文。</small><button v-if="index===current.turns.length-1" class="chat-action" :disabled="busy" @click="retry(turn)"><RefreshCw :size="14"/>重新生成</button></div>
      <div v-else-if="turn.state==='error'" class="chat-failure" role="alert"><p>{{turn.error}}</p><button v-if="index===current.turns.length-1" class="chat-action" :disabled="busy" @click="retry(turn)"><RefreshCw :size="14"/>重试本轮</button></div>
      <template v-else-if="turn.result">
       <AIJudgment :result="turn.result"/>
       <details v-if="turn.result.study" class="chat-detail">
        <summary>查看计算依据与工具结果</summary>
        <p>数据版本 {{turn.result.version.slice(0,12)}} · UN Comtrade · 熵权 TOPSIS · 聚类 · 偏好敏感性</p>
        <p v-for="r in turn.result.study.items" :key="r.code">{{r.name}}　{{r.segment}} {{r.small_base?' · 小基数':''}} {{r.sensitive?' · 排名对偏好敏感':''}}
         <span v-if="r.months"> · 月度覆盖 {{r.months.filter(n=>n!=null).length}} / 12</span>
         <span v-if="r.origins"> · 进口来源 {{r.origins.map(x=>x.name).join('、')||'无完整分布'}}</span>
         <span v-if="turn.result.tools.includes('forecast')">{{r.backtest?' · 历史回测 WAPE '+r.backtest.wape+'%（基线 '+r.backtest.baseline+'%）':' · 缺少回测记录'}}</span>
        </p>
       </details>
       <div v-if="turn.result.general_advice" class="chat-answer-section"><h2>通用分析</h2><small>未检索到可引用依据，以下内容基于模型知识。</small><p>{{turn.result.general_advice}}</p></div>
       <div v-if="turn.result.direct_answers?.length" class="chat-answer-section"><h2>{{turn.result.calls?'量化排名与推荐理由':'依据支持的回答'}}</h2><div v-for="(item,n) in turn.result.direct_answers" :key="n" class="answer-paragraph"><p>{{item.text}}</p><div class="citation-row"><a v-for="id in item.source_ids" :key="id" :href="safeUrl(source(turn,id)?.url)" target="_blank" rel="noopener noreferrer" :title="`${source(turn,id)?.title||id} · ${source(turn,id)?.reviewStatus||''}`"><BookOpen :size="12"/>{{source(turn,id)?.title||id}}<span>↗</span></a></div></div></div>
       <div v-if="turn.result.analogies?.length" class="chat-answer-section"><h2>跨国与综合研究参考</h2><small>同主题参考，不作为目标国法规或税率依据。</small><div v-for="(item,n) in turn.result.analogies" :key="n" class="answer-paragraph"><p>{{item.text}}</p><div class="citation-row"><a v-for="id in item.source_ids" :key="id" :href="safeUrl(source(turn,id)?.url)" target="_blank" rel="noopener noreferrer">{{source(turn,id)?.country}} · {{source(turn,id)?.title||id}} ↗</a></div></div></div>
       <div v-if="turn.result.gaps?.length" class="chat-answer-section chat-gaps"><h2>仍需核查</h2><ul><li v-for="(gap,n) in turn.result.gaps" :key="n">{{gap}}</li></ul></div>
       <p v-if="!turn.result.assessment&&!turn.result.recommendations?.length&&!turn.result.general_advice&&!turn.result.direct_answers?.length&&!turn.result.analogies?.length" class="chat-empty-answer">本轮尚无足够依据支持结论，可以补充产品、年份或缩小问题范围。</p>
       <details v-if="turn.result.query_preprocessing" class="chat-detail chat-preprocessing"><summary><Search :size="14"/>问题解析 <span>本地规则预处理</span><ChevronDown :size="14"/></summary><p>识别主题：{{turn.result.query_preprocessing.topics.join('、')||'未识别明确主题'}}</p><p v-if="turn.result.query_preprocessing.keywords.length">检索关键词：{{turn.result.query_preprocessing.keywords.join('、')}}</p><p v-if="turn.result.query_preprocessing.years.length">提问年份：{{turn.result.query_preprocessing.years.join('、')}}（不代表资料数据期）</p><p v-if="turn.result.query_preprocessing.term_expansions.length">术语扩展：{{turn.result.query_preprocessing.term_expansions.map(t=>t.term+' → '+t.search_term).join('；')}}</p><small>{{turn.result.query_preprocessing.used_history?'本轮为短追问，检索参考了上一轮问题主题。':'按本轮问题识别检索主题。'}} 原始提问保留用于回答，预处理不额外调用模型。</small></details>
       <details v-if="turn.result.tips?.length" class="chat-detail chat-tips"><summary><Sparkles :size="14"/>温馨提示 <span>{{turn.result.tips.length}} 项</span><ChevronDown :size="14"/></summary><QAGuidance :tips="turn.result.tips" :sources="turn.result.evidence||[]" requested/></details>
       <details v-if="!turn.local&&!turn.result.calls&&turn.result.evidence?.length" class="chat-detail chat-sources"><summary><BookOpen :size="14"/>来源与资料版本 <span>{{turn.result.evidence.length}} 条</span><ChevronDown :size="14"/></summary><article v-for="r in turn.result.evidence" :key="r.id"><a :href="safeUrl(r.url)" target="_blank" rel="noopener noreferrer">{{r.title}} ↗</a><small>{{r.id}} · {{r.country}} · 版本 {{r.version||1}} · {{r.reviewStatus}}</small><p>{{r.period}}</p><p>{{r.scope}}</p><ResearchDetails :record="r"/></article></details>
       <div class="chat-answer-footer"><button class="chat-action" @click="writeReport(turn)">生成研究报告 →</button><button class="chat-action" @click="copy(turn)"><Check v-if="copied===turn.id" :size="14"/><Copy v-else :size="14"/>{{copied===turn.id?'已复制':'复制'}}</button><button v-if="index===current.turns.length-1" class="chat-action" :disabled="busy" @click="retry(turn)"><RefreshCw :size="14"/>重新生成</button><small>{{turn.result.calls?callLabel(turn.result.calls):turn.result.model_used?'模型已生成 · 引用分区已校验':'未调用模型'}}</small></div><small v-if="turn.copyError" role="status">{{turn.copyError}}</small>
      </template>
     </div></div>
    </article>
   </div>
  </div>
  <div class="chat-composer-wrap"><p v-if="current.study">沿用 {{current.study.plan.year}} 年 · {{current.study.plan.region}} · {{current.study.plan.profile}}偏好及原筛选条件　<button @click="current.study=null">取消关联</button></p><form class="chat-composer" @submit.prevent="submit"><label class="chat-sr" for="chat-question">输入出海问题</label><textarea id="chat-question" ref="input" v-model="current.draft" rows="1" maxlength="2000" placeholder="向远航提问，或继续追问…" :disabled="busy" @input="resizeInput" @keydown="onKey"/><div class="composer-bottom"><span>{{busy?'正在生成回答…':'Enter 发送 · Shift + Enter 换行'}}</span><button v-if="busy" type="button" class="chat-send chat-stop" aria-label="停止等待" title="停止等待本次回答" @click="stop"><Square :size="16" fill="currentColor"/></button><button v-else type="submit" class="chat-send" :disabled="!current.draft.trim()" aria-label="发送消息"><ArrowUp :size="19"/></button></div></form><p class="chat-footnote">Enter 发送 · Shift + Enter 换行 · 请核对引用与适用日期</p></div>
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
.chat-scope{display:flex;align-items:center;gap:10px;padding:0 36px 17px;border-bottom:1px solid #f0f3f5;flex-shrink:0}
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
.chat-scope{display:flex;align-items:center;flex-wrap:nowrap;gap:9px;margin-left:auto;padding:0;border:0;min-width:0}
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

.chat-header .chat-scope{flex-wrap:wrap}
@media(max-width:650px){.chat-header .chat-scope :deep(.el-select:nth-child(2)){display:none}.chat-header .chat-scope select{max-width:130px}}
</style>
