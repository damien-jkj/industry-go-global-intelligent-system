<script setup>
import TariffDesk from './TariffDesk.vue'
import ReadingHistory from './ReadingHistory.vue'
import {ref,onMounted,onBeforeUnmount,computed,watch} from 'vue'
import {api,backendMode} from './api'
import OfficialDiscovery from './OfficialDiscovery.vue'
import AcademicDiscovery from './AcademicDiscovery.vue'
const workspace=ref('papers'),monitorPage=ref('settings')
const sections=[{id:'tariffs',title:'关税数据',description:'两国税表、覆盖和异常复核'},{id:'papers',title:'论文资料',description:'学术检索、AI 审核与论文复核'},{id:'official',title:'官方资讯',description:'发现官网新文章与市场资讯'},{id:'monitor',title:'原文更新',description:'检查已有资料的原文变化'}]
const scheduledAI=ref(false)
const sources=ref([]),jobs=ref([]),candidates=ref([]),selectedIds=ref([]),busy=ref(false),error=ref(''),message=ref(''),useAI=ref(true),enabled=ref(false),hours=ref(168),candidate=ref(null),summary=ref(''),period=ref(''),scope=ref(''),confirmed=ref(false)
const problems=computed(()=>sources.value.filter(r=>['failed','partial'].includes(r.watch.latest?.status)))
const selected=computed(()=>selectedIds.value.length===1?sources.value.find(r=>r.id===selectedIds.value[0]):null)
const initialized=ref(false),batch=ref([]),progress=ref(''),stopRequested=ref(false),checking=ref(false)
function selectAll(){selectedIds.value=sources.value.map(r=>r.id);choose()}
function clearAll(){selectedIds.value=[];choose()}
onBeforeUnmount(()=>{stopRequested.value=true})
function statusLabel(s){return ({running:'进行中',completed:'已完成',partial:'部分完成',failed:'失败',unchanged:'无变化',baseline:'已建立基线',candidate:'发现更新',busy:'正在处理中',no_links:'暂无匹配链接'})[s]||s}
function time(t){return t?new Date(t*1000).toLocaleString('zh-CN'):'尚无记录'}
function problem(e){
 if(e.response?.data?.detail?.code==='SOURCE_SNAPSHOT_CHANGED')return '原文已变化或正在检查，本次未发布。请等待检查结束，刷新后核对最新候选。'
 return e.response?.status===401?'登录已失效，请重新登录。':e.response?.status===403?'仅管理员可使用资料更新中心。':e.response?.status===409?'候选已处理或当前资料版本已变化，未覆盖数据库。请刷新并核对。':'请求失败。若检查超时，请先刷新任务记录，避免重复发起。'}
function choose(){const picked=sources.value.filter(r=>selectedIds.value.includes(r.id));scheduledAI.value=picked.length>0 && picked.every(r=>r.watch.use_ai);enabled.value=picked.length>0 && picked.every(r=>r.watch.enabled);const first=picked[0]?.watch.interval_hours||168;hours.value=picked.every(r=>r.watch.interval_hours===first)?first:168}
async function load(){const [s,j,c]=await Promise.all([api.get('/updates/sources'),api.get('/updates/jobs'),api.get('/updates/candidates')]);sources.value=s.data.items;jobs.value=j.data.items.filter(j=>!j.source_id.startsWith('academic:')&&!j.source_id.startsWith('discovery:'));candidates.value=c.data.items;if(!initialized.value){selectAll();initialized.value=true}else{selectedIds.value=selectedIds.value.filter(id=>sources.value.some(r=>r.id===id));choose()}}
async function refresh(){busy.value=true;error.value='';try{await load()}catch(e){error.value=problem(e)}finally{busy.value=false}}
async function check(){
 const ids=[...selectedIds.value];if(!ids.length||busy.value)return;
 busy.value=true;checking.value=true;stopRequested.value=false;error.value='';message.value='';batch.value=[];const ai=useAI.value;
 try{
  for(const [i,id] of ids.entries()){
   if(stopRequested.value)break;
   progress.value='正在检查 '+(i+1)+' / '+ids.length;
   try{const {data}=await api.post('/updates/check',{source_id:id,use_ai:ai},{timeout:100000});batch.value.push({id,status:data.status,message:data.message||'已有检查正在执行'})}
   catch(e){batch.value.push({id,status:e.response?'failed':'unknown',message:problem(e)});if(!e.response||[401,403].includes(e.response.status)){error.value=problem(e);break}}
   if(i<ids.length-1&&!stopRequested.value)await new Promise(resolve=>setTimeout(resolve,2000));
  }
  message.value='本轮已处理 '+batch.value.length+' / '+ids.length+' 个来源。'+(stopRequested.value?'已停止后续检查。':'结果见逐项记录。');
  await load();
 }catch(e){error.value=problem(e)}finally{busy.value=false;checking.value=false;progress.value=''}
}
async function plan(){
 const ids=[...selectedIds.value];if(!ids.length||busy.value)return;
 if(ids.length>1&&!window.confirm('将统一更新 '+ids.length+' 个来源的定期检查与 AI 设置，是否继续？'))return
 busy.value=true;error.value='';message.value='';let done=0;const config={enabled:enabled.value,interval_hours:hours.value,use_ai:scheduledAI.value};
 try{for(const id of ids){await api.put('/updates/sources/'+encodeURIComponent(id)+'/schedule',config);done++}await load();message.value='已为 '+done+' 个来源保存计划；需独立调度进程持续运行。'}
 catch(e){error.value='已保存 '+done+' / '+ids.length+' 个来源。'+problem(e)}finally{busy.value=false}
}

function open(c){candidate.value=c;summary.value=c.summary;const row=sources.value.find(r=>r.id===c.source_id);period.value=row?.period||'';scope.value=row?.scope||'';confirmed.value=false}
async function decide(action){busy.value=true;error.value='';try{await api.post('/updates/candidates/'+candidate.value.id+'/decision',{action,summary:summary.value,period:period.value,scope:scope.value});candidate.value=null;message.value=action==='publish'?'复核发布成功，数据库已保存新版本与操作人。':'已拒绝候选，正式资料未修改。';await load()}catch(e){error.value=problem(e)}finally{busy.value=false}}
watch(workspace,next=>{if(next==='monitor'&&!busy.value)refresh()})
onMounted(()=>{if(backendMode)refresh()})
</script>
<template><main class="update-center"><p class="eyebrow">KNOWLEDGE WORKSPACE</p><div class="section-title"><h1>资料更新中心</h1><button v-if="workspace==='monitor'" class="text-button" :disabled="busy" @click="refresh">刷新任务记录</button></div><p class="intro">查找新资料请选择论文资料或官方资讯。检查已收录链接的变化请选择原文更新。</p><p v-if="!backendMode">请使用后端模式及管理员账号。</p><template v-else><nav class="knowledge-navigation" aria-label="资料更新工作区"><button v-for="section in sections" :key="section.id" :class="{selected:workspace===section.id}" :aria-pressed="workspace===section.id" @click="workspace=section.id"><strong>{{section.title}}</strong><span>{{section.description}}</span></button></nav><TariffDesk v-if="workspace==='tariffs'"/><AcademicDiscovery v-show="workspace==='papers'"/><OfficialDiscovery v-show="workspace==='official'"/><div v-show="workspace==='monitor'" class="monitor-workspace"><nav class="knowledge-subnav" aria-label="原文更新功能"><button v-for="[id,label] in [['settings','检查与计划'],['review','待复核更新'],['history','任务记录']]" :key="id" :class="{selected:monitorPage===id}" @click="monitorPage=id">{{label}}<span v-if="id==='review'">{{candidates.length}}</span></button></nav><p v-if="error" role="alert" class="review-error">{{error}}</p><p v-if="message" role="status" class="review-success">{{message}}</p><p v-if="busy" role="status">{{progress||'正在处理，请勿重复提交…'}}</p><section v-show="monitorPage==='settings'" class="panel"><h2>检查已有原文</h2>
<p>首次读取建立对照基线。原文变化后生成候选，审核发布前保留原版本。</p>
<details class="source-times">
 <summary>查看各来源读取记录 · {{sources.length}} 个来源，{{problems.length}} 个最近读取失败</summary>
 <div class="source-scroll">
  <article v-for="r in [...problems,...sources.filter(x=>!problems.includes(x))]" :key="r.id">
   <a :href="r.url" target="_blank" rel="noopener noreferrer">{{r.country}} · {{r.title}} ↗</a>
   <ReadingHistory :record="r"/>
  </article>
 </div>
</details><div class="update-controls"><button class="text-button" :disabled="busy" @click="selectAll">一键全选所有来源</button><button class="text-button" :disabled="busy" @click="clearAll">清空选择</button><span>已选择 {{selectedIds.length}} / {{sources.length}} 个来源</span></div><el-select v-model="selectedIds" multiple collapse-tags collapse-tags-tooltip aria-label="更新来源" filterable :disabled="busy" @change="choose"><el-option v-for="s in sources" :key="s.id" :label="s.country+' · '+s.title" :value="s.id"/></el-select><template v-if="selectedIds.length"><p v-if="selected"><a :href="selected.url" target="_blank" rel="noopener noreferrer">{{selected.publisher}} · 查看原文 ↗</a></p><ReadingHistory v-if="selected" :record="selected"/><div class="update-controls"><label><input type="checkbox" v-model="useAI" :disabled="busy">本次使用 AI 提取摘要（已配置模型时可能计费）</label><button class="primary" :disabled="busy" @click="check">检查所选 {{selectedIds.length}} 个来源</button></div><div class="update-controls"><label><input type="checkbox" v-model="enabled" :disabled="busy">为所选来源启用定期检查</label><label><input type="checkbox" v-model="scheduledAI" :disabled="busy">定期使用 AI 摘要（可能计费）</label><label>间隔（小时）<el-input-number v-model="hours" :min="24" :max="720" :disabled="busy"/></label><button class="text-button" :disabled="busy" @click="plan">统一保存所选来源计划</button></div><small>定期检查由后台调度执行。勾选只选择检查范围，不会改变资料的复核状态。</small></template></section><section v-if="monitorPage==='settings' &amp;&amp; (checking||batch.length)" class="panel update-section"><div class="section-title"><h2>本轮批量检查</h2><button v-if="checking" class="text-button" :disabled="stopRequested" @click="stopRequested=true">完成当前来源后停止</button></div><div v-for="r in batch" :key="r.id" class="update-job"><strong>{{sources.find(s=>s.id===r.id)?.title||r.id}}</strong><span>{{statusLabel(r.status)}}</span><p>{{r.message}}</p></div></section><section v-show="monitorPage==='review'" class="panel update-section"><h2>待复核更新 · {{candidates.length}}</h2><p v-if="!candidates.length">暂无候选。可选择来源后立即检查。</p><button class="candidate-row" v-for="c in candidates" :disabled="busy" @click="open(c)"><strong>{{sources.find(s=>s.id===c.source_id)?.title||c.source_id}}</strong><span>{{c.kind==='initial_snapshot'?'历史首检快照（不代表新增资料）':'原文变化候选'}} · {{time(c.created)}} · {{c.model_used?'AI 摘要已提取':'等待人工整理摘要'}} · 基于 v{{c.base_version}}</span></button></section><section v-if="candidate &amp;&amp; monitorPage==='review'" class="panel update-section"><h2>核对候选与当前资料</h2><p>来源：{{candidate.source_id}} · 抓取时间：{{time(candidate.created)}}</p><a :href="candidate.url" target="_blank" rel="noopener noreferrer">打开本次抓取来源 ↗</a><div class="two-col"><div><h3>当前已发布摘要</h3><p class="update-original">{{sources.find(s=>s.id===candidate.source_id)?.summary}}</p></div><div><h3>本次抓取原文节选</h3><div class="update-excerpt">{{candidate.body_text}}</div><small>最多展示12000字符；PDF提取前15页。页面变化可能来自格式或导航，并不必然意味着政策变化。</small></div></div><label>候选摘要<textarea v-model="summary" maxlength="3000" :disabled="busy"/></label><label>资料期间（请对照新原文核对）<el-input v-model="period" maxlength="500" :disabled="busy"/></label><label>适用范围与限制<el-input v-model="scope" type="textarea" maxlength="3000" :disabled="busy"/></label><label class="update-confirm"><input type="checkbox" v-model="confirmed" :disabled="busy">我已对照原文核对摘要、时间和适用范围，确认发布为已人工复核版本。</label><div class="update-controls"><button class="primary" :disabled="busy||!confirmed||!summary.trim()||!period.trim()||!scope.trim()" @click="decide('publish')">复核通过并发布新版本</button><button class="text-button" :disabled="busy" @click="decide('reject')">拒绝此候选</button></div></section><section v-show="monitorPage==='history'" class="panel update-section"><h2>原文检查记录</h2><div class="update-job" v-for="j in jobs" :key="j.id"><strong>{{sources.find(s=>s.id===j.source_id)?.title||j.source_id}}</strong><span>{{statusLabel(j.status)}} · {{time(j.started)}} · {{j.actor}}</span><p>{{j.message||'任务执行中；长时间无结果请检查调度进程。'}}</p></div></section></div></template></main></template>
<style>.update-center{max-width:1320px;margin:auto;padding:28px 32px}.update-center> .section-title h1{font-size:30px;margin:10px 0}.update-center>.eyebrow{display:none}.update-center>.section-title{margin:0}.update-center>.section-title h1{font-size:27px;margin:0 0 8px}.update-center>.intro{font-size:13px;margin:0 0 18px}.knowledge-navigation{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:18px 0}.knowledge-navigation button{text-align:left;display:flex;flex-direction:column;gap:7px;border:1px solid #e1e5e9;background:#fff;border-radius:12px;padding:14px 18px;color:#677580}.knowledge-navigation strong{font-size:15px;color:#202124}.knowledge-navigation span{font-size:12px;line-height:1.5}.knowledge-navigation button.selected{border-color:#202124;background:#f6f7f8;box-shadow:inset 0 2px #202124}.knowledge-subnav{display:flex;gap:24px;border-bottom:1px solid #e1e5e9;margin-bottom:20px}.knowledge-subnav button{width:auto;flex:0 0 auto;display:inline-flex;align-items:center;gap:7px;margin:0;border-radius:0;border:0;border-bottom:2px solid transparent;background:none;padding:12px 2px;font-size:14px;color:#6d7780}.knowledge-subnav button.selected{color:#202124;border-bottom-color:#202124}.knowledge-subnav span{margin-left:7px;padding:2px 7px;border-radius:12px;background:#eef1f3;font-size:11px}.monitor-workspace{padding-top:10px}.update-center .el-select{width:100%}.update-center a{color:#1686aa;font-size:13px;overflow-wrap:anywhere}.update-metrics{display:flex;gap:20px;flex-wrap:wrap;font-size:11px;color:#75828c;margin:18px 0}.update-controls{display:flex;align-items:center;gap:22px;flex-wrap:wrap;margin:22px 0}.update-controls label{display:flex;align-items:center;gap:10px;font-size:13px}.update-section{margin-top:24px}.candidate-row{display:flex;flex-direction:column;gap:10px;width:100%;text-align:left;padding:16px;background:#fff;border:1px solid #e0e7eb;border-radius:10px;margin:12px 0}.candidate-row strong{font-size:14px}.candidate-row span,.update-job span{font-size:11px;color:#7f8890}.update-section>label{display:block;font-size:13px;margin:18px 0}.update-section textarea{display:block;width:100%;min-height:110px;border:1px solid #d6dfe5;border-radius:9px;padding:12px;font:inherit;font-size:13px}.update-excerpt{max-height:280px;overflow:auto;white-space:pre-wrap;font-size:12px;line-height:1.8;background:#f5f7f8;padding:15px;border-radius:10px}.update-original{font-size:13px;line-height:1.9;white-space:pre-wrap}.update-section>label.update-confirm{display:flex;gap:10px;align-items:flex-start;line-height:1.8}.update-job{border-top:1px solid #eee;padding:16px 0;display:flex;gap:10px;flex-direction:column}.update-job p{margin:0;font-size:12px}.update-center .section-title{flex-wrap:wrap}@media(max-width:650px){.knowledge-navigation{gap:7px;grid-template-columns:repeat(2,minmax(0,1fr))}.knowledge-navigation button{padding:12px}.knowledge-navigation span{display:none}.knowledge-navigation strong{font-size:13px}.knowledge-subnav{gap:18px}.update-center{padding:20px}.update-controls{gap:15px}.update-controls .el-input-number{width:145px}}
</style>

<style scoped>
.source-times{margin:14px 0;color:#14384b;font-size:14px}
.source-times summary{cursor:pointer;color:#036783;padding:8px 0}
.source-scroll{max-height:360px;overflow:auto;margin:6px 0}
.source-scroll article{padding:12px 6px;border-bottom:1px solid #e6eff3}
</style>
