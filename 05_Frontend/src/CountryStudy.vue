<script setup>
import ProductScreen from './ProductScreen.vue'
import EvidenceMode from './EvidenceMode.vue'
import {modeNames, curationLabel, reviewLabel} from './reviewLabels'
import {computed,onMounted,reactive,ref,watch} from 'vue'
import {ShieldCheck,ScanLine,Sparkles,ArrowUpRight,Download,RefreshCw} from 'lucide-vue-next'
import {api,backendMode} from './api'
import {countries,regions} from './countries'
import AIJudgment from './AIJudgment.vue'
import MarketResearch from './MarketResearch.vue'
const props=defineProps({context:Object,entry:Boolean,maintenance:Boolean,admin:Boolean,reviewer:Boolean})
const emit=defineEmits(['report','navigate'])
const reportYear=ref(new Date().getFullYear()-1)
function openReport(){
 if(!scan.value||changed.value||busy.value||aiBusy.value)return
 const f=productForm.value
 emit('report',{scan_revision:active.value.scan_revision,country:activeCountry.value,market_year:reportYear.value,review_mode:scan.value.review_mode,
   product_type:f.type,business:f.business,business_note:scan.value.focus||'',
   import_month:f.business==='一般贸易出口'?f.month:'',origin_document:f.document})
}
const featured=['泰国','印度尼西亚']
const draft=reactive({countries:[...featured],industry:'新能源汽车',review_mode:'standard',focus:''})
const scan=ref(null),busy=ref(false),error=ref(''),tab=ref('structure'),activeCountry=ref('泰国'),source=ref(null),done=ref([]),basis=ref('all'),trendKey=ref('')
const aiBusy=ref(false),aiError=ref(''),aiResult=ref(null),scenarioBusy=ref(false),scenarioError=ref(''),scenarioResult=ref(null)
const scenario=reactive({product:'',period:'',geography:'泰国',coverage:'',unit:'',demand:'',supply:'',same_basis:false})
const screening=ref(null)
const productForm=ref({type:'vehicle',business:'一般贸易出口',month:'',document:'unknown'})

const marketPage=computed(()=>!props.entry)
const filters=ref(null)
const detailPanel=ref(null)
const active=computed(()=>scan.value?.markets.find(m=>m.country===activeCountry.value))
const changed=computed(()=>scan.value&&JSON.stringify([draft.countries,draft.industry,draft.review_mode,draft.focus.trim()])!==JSON.stringify([scan.value.countries,scan.value.industry,scan.value.review_mode,scan.value.focus]))
const totals=computed(()=>scan.value?{sources:scan.value.markets.reduce((s,m)=>s+m.source_count,0),metrics:scan.value.markets.reduce((s,m)=>s+m.metric_count,0),gaps:scan.value.markets.reduce((s,m)=>s+m.gaps.length,0)}:null)
const displayedCapacity=computed(()=>(active.value?.capacity||[]).filter(m=>basis.value==='all'||(basis.value==='forecast'?m.basis==='预测值':m.basis!=='预测值')))
const currentTrend=computed(()=>active.value?.trends.find(t=>t.key===trendKey.value)||active.value?.trends[0])
const chartMax=computed(()=>Math.max(1,...(currentTrend.value?.points.map(p=>p.value)||[])))
const canCalculate=computed(()=>[scenario.product,scenario.period,scenario.geography,scenario.coverage,scenario.unit].every(v=>v.trim())&&[scenario.demand,scenario.supply].every(v=>v!==''&&v!==null&&Number.isFinite(Number(v))&&Number(v)>=0)&&scenario.same_basis)
function labelStatus(s){return {available:'有量化依据',partial:'有部分线索',missing:'待补数据',forecast_only:'仅有预测',signals_only:'有研究线索'}[s]||s}
function number(v){return Number(v).toLocaleString('zh-CN',{maximumFractionDigits:3})}
function value(m){return `${m.qualifier||''}${number(m.value)} ${m.unit}`}
function openSource(id){source.value=(aiResult.value?aiResult.value?.analysis.evidence.find(r=>r.id===id):null)||scan.value?.sources[id]||null}
function failure(e){const code=e.response?.data?.detail?.code;return ({SCAN_CHANGED:'市场资料已更新，请重新扫描后再生成研判。',NO_SCAN_EVIDENCE:'未检索到该市场的直接依据，未调用模型。请先补充目标市场资料或调整关注点后重新扫描。',NO_STANDARD_EVIDENCE:'标准模式下未找到匹配的目标市场资料，未调用模型。可补充资料或切换探索模式重新扫描。',NO_REVIEWED_EVIDENCE:'未找到匹配的人工复核资料，未调用模型。请先复核资料或调整模式重新扫描。',MODEL_TIMEOUT:'模型请求超时，请稍后重试。',MODEL_NOT_CONFIGURED:'模型未配置，请检查后端模型配置。',MODEL_AUTH_FAILED:'模型服务认证失败，请检查后端密钥。',MODEL_RATE_LIMITED:'模型服务限流或额度受限，请稍后重试。',MODEL_CONNECTION_FAILED:'与模型服务连接中断，请检查网络。',MODEL_OUTPUT_TRUNCATED:'模型输出仍被截断，本次未显示答案。',MODEL_EVIDENCE_INVALID:'模型回答未通过引用校验，本次未显示答案。',MODEL_RESPONSE_INVALID:'模型返回格式不符合要求。',MODEL_CONFIG_INVALID:'模型参数或模型名称不被服务商支持。'})[code]||(e.response?.status===401?'登录已失效，请重新登录。':e.response?.status===404?'扫描接口尚不可用，请重启最新后端。':e.response?.status===422?'请核对输入范围和必填字段。':'请求失败，请检查后端连接后重试。')}
async function runScan(){if(busy.value||aiBusy.value||!draft.countries.length)return;if(!backendMode){error.value='扫描需要连接后端。本地演示模式不生成市场扫描结果。';return}busy.value=true;error.value='';try{const {data}=await api.post('/decision/scan',{...draft,countries:[...draft.countries]});scan.value=data;if(filters.value)filters.value.open=false;aiError.value="";if(!data.countries.includes(activeCountry.value))activeCountry.value=data.countries[0];done.value=[];aiResult.value=null;scenarioResult.value=null}catch(e){error.value=failure(e)}finally{busy.value=false}}
function choose(country,view){
 if(aiBusy.value||changed.value||busy.value)return
 activeCountry.value=country
 tab.value=view
 detailPanel.value.open=true
 detailPanel.value.scrollIntoView({block:'start'})
}
function latestCapacity(m){return m.capacity.filter(p=>p.basis!=='预测值').slice().sort((a,b)=>b.period.localeCompare(a.period)).slice(0,2)}
function exampleScenario(){
 Object.assign(scenario,{product:'纯电乘用车（假设）',period:'2027 年第一季度',geography:activeCountry.value,
  coverage:'示例经销网络，同一配置，季度内意向订单与可交付库存',unit:'辆',demand:120,supply:90,same_basis:false})
}
async function calculate(){if(!canCalculate.value||scenarioBusy.value)return;scenarioBusy.value=true;scenarioError.value='';const signature=JSON.stringify([activeCountry.value,scenario]);try{const {data}=await api.post('/decision/scenario',{...scenario,country:activeCountry.value,demand:Number(scenario.demand),supply:Number(scenario.supply)});if(signature===JSON.stringify([activeCountry.value,scenario]))scenarioResult.value=data}catch(e){scenarioError.value=failure(e)}finally{scenarioBusy.value=false}}
async function analyze(){if(changed.value||aiBusy.value||busy.value||!scan.value)return;aiBusy.value=true;aiError.value='';aiResult.value=null;const country=activeCountry.value;try{const {data}=await api.post('/decision/analyze',{strategy:'assisted',scan_revision:active.value.scan_revision,country,industry:scan.value.industry,review_mode:scan.value.review_mode,focus:scan.value.focus},{timeout:135000});if(country===activeCountry.value)aiResult.value=data}catch(e){if(country===activeCountry.value)aiError.value=failure(e)}finally{aiBusy.value=false}}
function exportPack(){if(!scan.value)return;const {actions,...marketData}=scan.value;const pack={type:'产业出海研究扫描记录',exportedAt:new Date().toISOString(),reviewScope:modeNames[scan.value.review_mode],scan:props.reviewer?scan.value:marketData,screening:changed.value?null:screening.value,completedResearchTasks:props.reviewer?done.value:undefined,scenario:scenarioResult.value,ai:aiResult.value};const url=URL.createObjectURL(new Blob([JSON.stringify(pack,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=`市场扫描-${scan.value.industry}-${new Date().toISOString().slice(0,10)}.json`;a.click();URL.revokeObjectURL(url)}
watch([activeCountry,scan,changed],()=>{screening.value=null},{flush:'sync'})
watch(activeCountry,()=>{productForm.value.document='unknown';aiResult.value=null;aiError.value='';scenarioResult.value=null;scenarioError.value='';trendKey.value='';Object.assign(scenario,{geography:activeCountry.value,coverage:'',product:'',period:'',unit:'',demand:'',supply:'',same_basis:false})})
watch(scenario,()=>{scenarioResult.value=null})
// A new map/ranking selection supersedes an older scan, even during a slow request.
let pendingContext=null
function applyContext(context){
 if(busy.value||aiBusy.value){pendingContext=context;return}
 pendingContext=null
 if(context){
  scan.value=null
  draft.countries=[context.country]
  activeCountry.value=context.country
  reportYear.value=context.year
 }
 runScan()
}
watch(()=>props.context,applyContext)
watch([busy,aiBusy],()=>{if(pendingContext)applyContext(pendingContext)})
onMounted(()=>applyContext(props.context))
</script>
<template>
<main class="decision-studio" :class="{'entry-view':entry}">

 <button v-if="entry && context?.from==='评估'" class="return-study" @click="emit('navigate','评估')">← 返回市场机会评估</button>
 <header class="studio-heading">
  <h1>{{maintenance?'指标维护':entry?'商品准入':'国别分析'}}</h1>
  <template v-if="scan&&!maintenance">
   <label>目标市场 <select v-model="activeCountry" aria-label="目标市场" :disabled="busy||aiBusy||changed">
    <option v-for="c in scan.countries" :key="c">{{c}}</option>
   </select></label>
   <button v-if="entry" class="studio-outline" @click="emit('navigate','国别分析')">查看{{activeCountry}}国别分析</button>
   <button class="studio-primary" :disabled="changed||busy||aiBusy||!active" @click="openReport">编制{{activeCountry}}报告</button>
  </template>
 </header>
 <details ref="filters" class="lab-options">
  <summary>{{entry?'筛查设置':scan?.countries.length>3?scan.countries.length+' 个市场':scan?.countries.join('、') || '选择市场'}}　·　{{modeNames[scan?.review_mode || draft.review_mode]}}<span v-if="scan?.focus">　·　{{scan.focus}}</span>　 <b>{{changed?'应用新条件需重新扫描':entry?'调整市场和资料范围':'调整范围与关注点'}}</b></summary>
 <section class="studio-filter">
  <div class="studio-filter-bottom"><div style="display:flex;flex:1;gap:10px;flex-wrap:wrap;align-items:center">
<select aria-label="快速选择市场" style="padding:9px;border:1px solid #cbd9df;border-radius:8px" :disabled="busy||aiBusy" @change="e=>{const r=e.target.value;draft.countries=r==='重点市场'?[...featured]:countries.filter(c=>r==='全部市场'||c.region===r).map(c=>c.name);e.target.value=''}">
<option value="" disabled selected>按区域选择</option><option v-for="r in ['重点市场','全部市场',...regions]" :key="r">{{r}}</option></select>
<el-select multiple filterable clearable collapse-tags collapse-tags-tooltip :max-collapse-tags="3" style="flex:1;min-width:210px" aria-label="比较国家" placeholder="搜索国家，可跨区域多选" v-model="draft.countries" :disabled="busy||aiBusy">
<el-option v-for="c in countries" :key="c.code" :value="c.name" :label="c.name+' · '+c.code"/></el-select>
<small>已选 {{draft.countries.length}} 国</small></div><EvidenceMode v-model="draft.review_mode" :disabled="busy||aiBusy"/></div>
  <div class="studio-filter-top"><label class="studio-focus" style="grid-column:1 / -2">企业关注点（选填）<el-input v-model="draft.focus" maxlength="200" :disabled="busy||aiBusy" placeholder="例如：纯电乘用车、本地组装与充电服务" aria-label="企业关注点"/></label><button class="studio-primary" :disabled="busy||aiBusy||!draft.countries.length" @click="runScan"><RefreshCw :size="15" :class="{spinning:busy}"/>{{busy?'正在扫描…':'开始扫描'}}</button></div>
 </section>
 </details>
 <p v-if="error" class="studio-error" role="alert">{{error}} <button @click="runScan">重试</button></p><p v-if="changed" class="studio-note" role="status">研究条件已变更，当前仍显示上次扫描；点击“开始扫描”更新。</p>

 <div v-if="scan && active" class="studio-body">
  <div class="lab-switch" v-if="!maintenance && marketPage">
   <button @click="emit('navigate',context?.from||'决策实验室')">← 返回{{context?.from==='评估'?'市场机会评估':'全球市场洞察'}}</button>
   <button @click="emit('navigate','商品准入')"><ShieldCheck :size="18"/>核查{{activeCountry}}商品准入 →</button>

   <small>报告范围　{{activeCountry}} · {{reportYear}} 年</small>
  </div>
  <MarketResearch v-show="marketPage" v-model:marketYear="reportYear" :key="scan.generated_at" :scan="scan" :admin="admin && maintenance" :maintenance="maintenance" :target="activeCountry" :changed="changed" @source="openSource" @refresh="runScan">
   <template v-if="!maintenance" #analysis>
    <details class="lab-fold"><summary>{{activeCountry}} · AI 市场研判</summary>
      <div class="studio-section-heading"><div><p class="studio-eyebrow">EVIDENCE-BASED ANALYSIS</p><h2>{{active.country}} · AI 研究判断</h2></div><button class="studio-primary" :disabled="aiBusy||busy||changed" @click="analyze"><Sparkles :size="16"/>{{aiBusy?'正在检索与生成…':'生成有依据的研判'}}</button></div><p class="studio-muted">点击生成后将关注点与匹配资料发送至 DeepSeek，按实际使用计费。仅使用当前市场与复核筛选范围内、扫描引用的入库资料；区分事实、研究线索与待核验事项。</p><p v-if="!aiResult&&!aiBusy&&!aiError" class="studio-empty">扫描先提供确定性指标，AI 再解释产业链与市场变化；缺少同口径供需数据时，必须保留缺项。</p><p v-if="aiBusy" class="studio-empty" role="status">正在生成并检查引用，最多等待约 2 分钟…</p><p v-if="aiError" role="alert" class="studio-error">{{aiError}}</p><template v-if="aiResult"><small>生成于 {{new Date(aiResult.generated_at).toLocaleString('zh-CN')}} · 引用版本随导出保存</small><AIJudgment :result="aiResult.analysis" interactive-sources @open-source="openSource"/><section v-for="[key,label] in [['direct_answers','目标市场依据'],['analogies','综合与区域参考']]" :key="key" class="studio-panel"><h3>{{label}}</h3><p v-if="!aiResult.analysis[key]?.length" class="studio-muted">暂无可支持的结论。</p><article v-for="(item,i) in aiResult.analysis[key]" :key="i" class="studio-ai-point"><p>{{item.text}}</p><button v-for="id in item.source_ids" :key="id" class="studio-source-link" @click="openSource(id)">{{id}} · 查看引用 ↗</button></article></section><section v-if="aiResult.analysis.general_advice" class="studio-panel"><h3>无检索依据的通用建议</h3><p>{{aiResult.analysis.general_advice}}</p></section><section class="studio-panel"><h3>仍需核验</h3><ul><li v-for="g in aiResult.analysis.gaps" :key="g">{{g}}</li></ul></section></template>
    </details>
    <details ref="detailPanel" class="lab-fold"><summary>{{activeCountry}} · 产业结构、市场容量与供需缺口</summary>
     <div class="detail-nav" role="group" aria-label="专题分析">
      <button v-for="[id,name] in [['structure','产业结构'],['capacity','市场容量'],['gap','供需缺口']]" :key="id" :aria-current="tab===id?'page':undefined" @click="tab=id">{{name}}</button>
     </div>
     <section v-if="tab==='structure'">
      <div class="studio-section-heading"><div><p class="studio-eyebrow">INDUSTRY STRUCTURE</p><h2>{{active.country}} · 产业链与结构</h2></div></div><p class="studio-muted">按已有内容映射产业环节。每张卡展示的是资料覆盖，不代表该环节产值、竞争力或企业完整名录。</p>
      <div class="studio-chain"><article v-for="(stage,i) in active.structure" :key="stage.key"><span class="studio-step">0{{i+1}}</span><h3>{{stage.label}}</h3><small>{{stage.coverage}} 份相关资料</small><p v-if="!stage.source_ids.length" class="studio-empty-inline">此环节尚待补充</p><button v-for="id in stage.source_ids" :key="id" class="studio-source-link" @click="openSource(id)">{{scan.sources[id]?.title}} <ArrowUpRight :size="13"/></button></article></div>
      <section class="studio-panel"><h3>已收录的份额与结构指标</h3><p class="studio-muted">保留原指标分母，各项不一定构成完整分组，不能相加为 100%。</p><div v-if="active.shares.length" class="studio-metric-grid"><article v-for="m in active.shares" :key="m.key" class="studio-metric"><small>{{m.period}} · {{m.basis}}</small><h4>{{m.metric}}</h4><strong>{{value(m)}}</strong><button @click="openSource(m.source_id)">{{m.review_status}} · 来源 ↗</button></article></div><p v-else class="studio-empty">尚无结构份额数据。建议补充行业产值分项、企业名录和产业链投入产出资料。</p></section>
     </section>
     <section v-else-if="tab==='capacity'">
      <div class="studio-section-heading"><div><p class="studio-eyebrow">MARKET CAPACITY</p><h2>{{active.country}} · 容量与增长</h2></div><select v-model="basis" aria-label="数值类型"><option value="all">全部类型</option><option value="historical">历史统计与估计</option><option value="forecast">预测值</option></select></div>
      <div v-if="displayedCapacity.length" class="studio-metric-grid"><article v-for="m in displayedCapacity" :key="m.key" class="studio-metric"><small :class="{forecast:m.basis==='预测值'}">{{m.period}} · {{m.basis}}</small><h3>{{m.metric}}</h3><strong>{{value(m)}}</strong><button @click="openSource(m.source_id)">{{m.review_status}} · 核对口径 ↗</button></article></div><p v-else class="studio-empty">当前筛选下没有容量值。市场占比不能替代市场总量，未补录数据不按零处理。</p>
      <section v-if="currentTrend" class="studio-panel"><div class="studio-section-heading"><h3>同口径历史变化</h3><select v-model="trendKey" aria-label="历史指标"><option v-for="t in active.trends" :key="t.key" :value="t.key">{{t.metric}} · {{t.unit}} · {{t.basis}}</option></select></div><div class="studio-change"><strong>{{currentTrend.change_pct>0?'+':''}}{{currentTrend.change_pct}}%</strong><span>{{currentTrend.approximate?'约 · ':''}}{{currentTrend.annual?'同比变化':'期间变化'}} · {{currentTrend.from_period}} → {{currentTrend.to_period}}</span></div><div v-for="p in currentTrend.points" :key="p.period" class="studio-bar-row"><span>{{p.period}}</span><div><i :style="{width:(p.value/chartMax*100)+'%'}"></i></div><strong>{{number(p.value)}} {{currentTrend.unit}}</strong></div><p class="studio-muted">{{currentTrend.basis}} · 同一来源、指标、单位和类型；预测值不进入历史图。变化率 =（末期值 ÷ 基期值 − 1）× 100%。</p><button class="studio-link" @click="openSource(currentTrend.source_ids[0])">查看计算依据 ↗</button></section>
      <p v-else class="studio-empty">尚无可计算的同口径年度序列；不会用跨来源或不同定义的数据拼接趋势。</p>
      <section v-if="active.growth.length" class="studio-panel"><h3>来源报告的增长指标</h3><p v-for="m in active.growth" :key="m.key">{{m.metric}}：{{value(m)}} · {{m.period}} · {{m.basis}} <button class="studio-link" @click="openSource(m.source_id)">依据 ↗</button></p></section>
     </section>
     <section v-else-if="tab==='gap'">
      <div class="studio-section-heading"><div><p class="studio-eyebrow">SUPPLY & DEMAND</p><h2>{{active.country}} · 供需缺口</h2></div></div>
      <section v-if="active.gaps.length" class="studio-panel"><h3>可配对的数量差额</h3><article v-for="(g,i) in active.gaps" :key="i" class="studio-gap-result"><h4>{{g.product}} · {{g.period}}</h4><strong>{{number(g.difference)}} {{g.unit}}</strong><p>{{g.formula}}：{{number(g.demand)}} − {{number(g.supply)}}</p><p>{{g.geography}} · {{g.coverage}}</p><small>{{g.interpretation}}</small><button v-for="id in g.source_ids" :key="id" class="studio-source-link" @click="openSource(id)">{{scan.sources[id]?.title}} ↗</button></article></section>
      <div v-else class="studio-gap-empty"><ScanLine :size="28"/><div>
       <h3>暂无同口径的需求量和可用供给量</h3>
       <p>已成交的销量无法说明还有多少订单未被满足。可先看市场规模，再用同一地区、同一时期的订单和可交付数量试算。</p>
      </div></div>
      <section v-if="active.market_context?.length" class="studio-panel">
       <h3>市场参考指标</h3>
       <p class="studio-muted">各项取库内最新年度统计。充电接口按个计，进口额按全球伙伴合计。以下指标不计入供需差额。</p>
       <div class="gap-metrics">
        <button v-for="item in active.market_context" :key="item.metric" @click="openSource(item.source_id)">
         <span>{{item.metric}} ↗</span><strong>{{item.unit==='美元'?number(Math.round(item.value*100)/100)+' 美元':value(item)}}</strong><small>{{item.period}} 年 · 查看来源</small>
        </button>
       </div>
      </section>
      <section v-if="active.signals.length" class="studio-panel"><h3>值得核查的供需线索</h3><p class="studio-muted">摘要出现短缺、需求未满足或瓶颈等词，仅作为研究线索，不证明当前存在可获利缺口。</p><article v-for="s in active.signals" :key="s.source_id" class="studio-signal"><p>{{s.text}}</p><button class="studio-source-link" @click="openSource(s.source_id)">{{scan.sources[s.source_id]?.title}} ↗</button></article><p v-if="!active.signals.length" class="studio-muted">当前资料未检出明确线索，可优先补采行业需求调查和可用供给数据。</p></section>
      <section class="studio-panel studio-scenario"><h3>企业情景试算</h3>
       <button v-if="!scenario.product && !scenario.period && scenario.demand==='' && scenario.supply==='' && !scenario.coverage && !scenario.unit && scenario.geography===activeCountry" class="studio-link" @click="exampleScenario">填入示例数据（假设） →</button><p class="studio-muted">输入同口径的需求与可用供给，只计算假设差额。填写 0 表示明确为零，留空不参与计算。</p><div class="studio-scenario-fields"><label>产品或服务<input v-model="scenario.product" placeholder="如纯电乘用车" maxlength="150"></label><label>地区范围<input v-model="scenario.geography" placeholder="如泰国全国" maxlength="150"></label><label>统计时期<input v-model="scenario.period" placeholder="如 2027 全年（假设）" maxlength="80"></label><label>计量单位<input v-model="scenario.unit" placeholder="辆 / 单 / 吨等" maxlength="60"></label><label class="wide">覆盖与数量口径<input v-model="scenario.coverage" placeholder="如同一车型价格区间、年度交易数量；可用供给已考虑库存及进口" maxlength="200"></label><label>需求量<input v-model.number="scenario.demand" type="number" min="0" step="any"></label><label>可用供给量<input v-model.number="scenario.supply" type="number" min="0" step="any"></label></div><label class="studio-confirm"><input type="checkbox" v-model="scenario.same_basis">确认两项为同产品、地区、时期、单位和覆盖口径的企业假设</label><button class="studio-outline" :disabled="!canCalculate||scenarioBusy" @click="calculate">{{scenarioBusy?'计算中…':'计算情景差额'}}</button><p v-if="scenarioError" role="alert" class="studio-error">{{scenarioError}}</p><div v-if="scenarioResult" class="studio-scenario-result"><small>企业输入 · 未核验</small><strong>{{number(scenarioResult.difference)}} {{scenarioResult.inputs.unit}}</strong><p>{{scenarioResult.interpretation}} · {{scenarioResult.formula}}</p><p>{{scenarioResult.note}}</p></div></section>
     </section>

    </details>

   </template>
   <template v-if="!maintenance" #coverage>
    <div class="studio-section-heading"><div><p class="studio-eyebrow">MARKET SCAN</p><h2>多国市场指标与资料覆盖</h2></div><span>资料覆盖情况</span></div>
    <div class="studio-stats"><div><strong>{{totals.sources}}</strong><span>范围内来源</span></div><div><strong>{{totals.metrics}}</strong><span>结构化指标</span></div><div><strong>{{totals.gaps}}</strong><span>可计算供需配对</span></div></div>
    <div class="studio-market-grid"><article v-for="m in scan.markets" :key="m.country" class="studio-country-card" :inert="aiBusy||busy||changed"><button class="studio-card-title" @click="choose(m.country,'structure')"><h3>{{m.country}}</h3><ArrowUpRight :size="20"/></button><p>{{modeNames[scan.review_mode]}} · {{m.source_count}} 份资料 · {{m.reviewed_count}} 份人工复核 · 最新年度 {{m.latest_year||'未载明'}}</p><button class="studio-dimension" @click="choose(m.country,'structure')"><span>产业结构</span><b :class="m.status.structure">{{labelStatus(m.status.structure)}}</b></button><button class="studio-dimension" @click="choose(m.country,'capacity')"><span>市场容量</span><b :class="m.status.capacity">{{labelStatus(m.status.capacity)}}</b></button><button class="studio-dimension" @click="choose(m.country,'gap')"><span>供需缺口</span><b :class="m.status.gap">{{labelStatus(m.status.gap)}}</b></button></article></div>
    <section class="studio-panel"><h3>多国指标对照</h3><p class="studio-muted">年度销量与分期注册量分开展示。</p><div class="studio-table-wrap"><table class="studio-table"><thead><tr><th>市场</th><th>已收录容量指标</th><th>时期 / 类型</th><th>依据</th></tr></thead><tbody><template v-for="m in scan.markets" :key="m.country"><tr v-for="(p,i) in latestCapacity(m)" :key="p.key"><th>{{i===0?m.country:''}}</th><td>{{p.metric}}<strong>{{value(p)}}</strong></td><td>{{p.period}} · {{p.basis}}</td><td><button @click="openSource(p.source_id)">查看来源 ↗</button></td></tr><tr v-if="!latestCapacity(m).length"><th>{{m.country}}</th><td>暂无历史容量值</td><td>{{m.status.capacity==='forecast_only'?'仅有预测':'待补数据'}}</td><td>—</td></tr></template></tbody></table></div></section>

     <details class="studio-method"><summary>数据边界与扫描方法</summary><p v-for="l in active.limitations" :key="l.text">{{l.text}}</p><p v-for="m in scan.methodology" :key="m">{{m}}</p><div v-if="active.context_source_ids.length"><h4>可用综合或区域背景（不替代本行业直接指标）</h4><button v-for="id in active.context_source_ids" :key="id" class="studio-source-link" @click="openSource(id)">{{scan.sources[id]?.title}} ↗</button></div></details>
   </template>
  </MarketResearch>
  <section v-if="maintenance && reviewer">
      <div class="studio-section-heading"><div><p class="studio-eyebrow">NEXT EVIDENCE</p><h2>所选市场补数清单</h2></div><span>{{done.length}} 项已标记处理</span></div><p class="studio-muted">勾选只记录本次研究进度，重新扫描后会清空。要复核资料，请在「资料审核」核对原文并保存。刷新前可导出清单。</p><p v-if="!scan.actions.length">所选市场暂无待补项。</p><article v-for="a in scan.actions" :key="a.id" class="studio-action"><label><input type="checkbox" v-model="done" :value="a.id"><span><small>{{a.country}} · {{a.dimension==='structure'?'产业结构':a.dimension==='capacity'?'市场容量':a.dimension==='gap'?'供需缺口':'时效性'}}</small><strong>{{a.text}}</strong><p>建议补采：{{a.needed}}</p></span></label></article>
     </section>

  <template v-else>
     <ProductScreen v-if="!marketPage" :country="activeCountry" :scan="scan" :changed="changed" :result="screening" :form="productForm" @edit="patch=>productForm={...productForm,...patch}" @result="value=>screening=value"/>
  </template>
  <footer v-if="!entry" class="lab-export"><small>扫描于 {{new Date(scan.generated_at).toLocaleString('zh-CN')}} · 使用已入库资料</small>
   <button class="studio-outline" :disabled="busy||changed" @click="exportPack"><Download :size="16"/>导出研究记录</button>
  </footer>
 </div>
 <div v-else-if="busy" class="studio-empty" role="status">正在扫描已入库资料…</div>
 <el-drawer :model-value="!!source" @update:model-value="v=>{if(!v)source=null}" title="依据与统计口径" size="min(680px, 95vw)" append-to-body><article v-if="source" class="studio-source-drawer"><small>{{source.id}} · 版本 {{source.version||1}}</small><h2>{{source.title}}</h2><dl><dt>发布机构</dt><dd>{{source.publisher}}</dd><dt>市场与行业</dt><dd>{{source.country}} · {{source.industry}}</dd><dt>发表与资料期间</dt><dd>{{source.published}} / {{source.period}}</dd><dt>复核状态</dt><dd>{{reviewLabel(source)}}</dd><dt>整理方式</dt><dd>{{curationLabel(source)}}</dd></dl><h3>资料摘要</h3><p>{{source.summary}}</p><h3>适用范围</h3><p>{{source.scope}}</p><a :href="source.url" target="_blank" rel="noopener noreferrer">核对来源原文 ↗</a></article></el-drawer>
</main>
</template>
<style scoped>
.decision-studio{max-width:1440px;margin:0 auto;padding:34px 36px 70px;color:#202124}.studio-heading{height:auto;min-height:0;padding:0;border:0;position:static;display:flex;justify-content:space-between;align-items:center;gap:24px;margin-bottom:26px}.studio-heading h1{font-size:32px;letter-spacing:-.7px;line-height:1.35;margin:10px 0}.studio-heading p:not(.studio-eyebrow){font-size:14px;color:#74808a;margin:8px 0}.studio-eyebrow{font-size:10px;letter-spacing:1.8px;color:#7e8a94;margin:0 0 9px;font-weight:600}.studio-outline,.studio-primary{display:inline-flex;align-items:center;justify-content:center;gap:9px;padding:11px 18px;font-size:13px;border-radius:24px;white-space:nowrap;cursor:pointer}.studio-outline{background:#fff;border:1px solid #cfd5da;color:#30383e}.studio-primary{background:#202124;border:1px solid #202124;color:#fff}.decision-studio button:disabled{opacity:.45;cursor:not-allowed}.studio-filter{border:1px solid #dfe3e7;border-radius:16px;padding:22px;background:white;margin-bottom:26px}.studio-filter-top{display:flex;gap:20px;align-items:flex-end}.studio-filter-top>label{display:flex;flex-direction:column;gap:9px;font-size:12px;min-width:190px}.studio-filter-top>label.studio-focus{flex:1}.studio-filter-top small{color:#89939b;font-size:10px}.studio-filter-top .el-select{width:200px}.studio-filter-bottom{display:flex;align-items:center;justify-content:space-between;gap:16px;border-top:1px solid #edf0f2;padding-top:17px;margin-top:20px}.studio-countries{display:flex;flex-wrap:wrap;gap:8px}.studio-countries label{font-size:12px;display:flex;align-items:center;gap:6px;border:1px solid #e1e5e8;padding:7px 10px;border-radius:18px;cursor:pointer;color:#7a858d}.studio-countries label.checked{border-color:#cadfe8;background:#eef7fa;color:#247d9a}.studio-countries input{width:12px;height:12px;accent-color:#168db1}.studio-review{font-size:11px;color:#7a858d;display:flex;gap:7px;align-items:center;white-space:nowrap}.studio-layout{display:grid;grid-template-columns:180px minmax(0,1fr);gap:30px;align-items:start}.studio-rail{position:sticky;top:18px;width:auto;height:auto;min-height:0;max-height:none;inset-inline:auto;display:block;padding:0;border:0;background:none;z-index:auto;overflow:visible}.studio-rail>span{display:block;font-size:10px;color:#9aa2aa;padding:7px 13px 15px;letter-spacing:1px}.studio-rail>button{display:flex;align-items:center;gap:12px;width:100%;border:0;border-radius:10px;background:none;text-align:left;padding:13px;margin:3px 0;font-size:13px;color:#6c7881;cursor:pointer}.studio-rail>button.selected{background:#f1f5f6;color:#202124;font-weight:600}.studio-rail button small{margin-left:auto;background:white;border-radius:8px;padding:2px 5px;color:#7b8790;font-size:10px}.studio-snapshot{border-top:1px solid #e7eaed;margin:25px 13px 0;padding-top:20px;font-size:11px;color:#85919a;line-height:1.9}.studio-snapshot strong{color:#4d5962;font-size:12px}.studio-body{min-width:0}.studio-section-heading{display:flex;justify-content:space-between;align-items:center;gap:20px;margin:0 0 18px}.studio-section-heading h2{font-size:23px;line-height:1.5;margin:0}.studio-section-heading h3{font-size:16px;margin:0}.studio-section-heading>span{font-size:11px;color:#929ba3;white-space:nowrap}.studio-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:20px 0 26px;border:1px solid #e1e5e8;border-radius:13px;padding:21px 0;background:#fff}.studio-stats>div{padding:0 24px;border-right:1px solid #e7eaed}.studio-stats>div:last-child{border:0}.studio-stats strong{display:block;font-size:29px;font-weight:600}.studio-stats span{display:block;font-size:11px;color:#8a959d;margin-top:7px}.studio-market-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.studio-country-card{border:1px solid #dfe3e7;background:#fff;border-radius:14px;padding:19px;transition:box-shadow .18s}.studio-country-card:hover{box-shadow:0 5px 16px #2021240a}.studio-card-title{display:flex;align-items:center;justify-content:space-between;width:100%;background:none;border:0;padding:0;cursor:pointer}.studio-card-title h3{font-size:19px;margin:0}.studio-country-card>p{color:#8a959d;font-size:10px;line-height:1.8;margin:12px 0 16px}.studio-dimension{width:100%;display:flex;justify-content:space-between;align-items:center;padding:11px 0;border:0;border-top:1px solid #f0f2f4;background:none;font-size:12px;cursor:pointer}.studio-dimension b{font-size:10px;font-weight:400;padding:4px 6px;border-radius:5px;background:#f3f5f7;color:#8b959e}.studio-dimension b.available{background:#eef7f2;color:#437b61}.studio-dimension b.partial,.studio-dimension b.signals_only{background:#edf5fa;color:#477d98}.studio-dimension b.forecast_only{background:#fff6e7;color:#9b7946}.studio-panel{border:1px solid #e1e5e8;background:#fff;border-radius:14px;padding:23px;margin:24px 0}.studio-panel>h3{font-size:16px;margin:0 0 12px}.studio-muted{font-size:12px;line-height:1.9;color:#83909a}.studio-table-wrap{overflow:auto}.studio-table{border-collapse:collapse;width:100%;text-align:left;font-size:12px;min-width:560px}.studio-table th,.studio-table td{padding:15px 12px;border-bottom:1px solid #edf0f2;line-height:1.8}.studio-table thead th{color:#8a959d;font-weight:400;font-size:11px}.studio-table td strong{display:block;font-size:15px;margin-top:4px;font-weight:500}.studio-table button,.studio-link{border:0;background:none;color:#2183a0;padding:0;font-size:12px;cursor:pointer}.studio-market-switch{display:flex;gap:8px;flex-wrap:wrap;border-bottom:1px solid #e8ecef;padding-bottom:17px;margin-bottom:25px}.studio-market-switch button{border:1px solid #e0e5e8;background:white;color:#82909a;font-size:12px;border-radius:19px;padding:7px 14px;cursor:pointer}.studio-market-switch button.selected{background:#202124;color:white;border-color:#202124}.studio-chain{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin:22px 0}.studio-chain article{border:1px solid #dfe3e7;border-radius:14px;padding:20px;background:#fff;min-width:0}.studio-step{display:inline-flex;background:#edf6f8;color:#2586a1;border-radius:8px;width:30px;height:30px;align-items:center;justify-content:center;font-size:11px}.studio-chain h3{font-size:17px;margin:14px 0 8px}.studio-chain small{color:#9aa3ab;font-size:11px}.studio-source-link{display:flex;align-items:center;gap:5px;border:0;background:none;text-align:left;line-height:1.7;color:#327e97;font-size:11px;padding:8px 0;cursor:pointer;overflow-wrap:anywhere}.studio-chain .studio-source-link{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin-top:5px}.studio-chain .studio-source-link svg{display:inline;vertical-align:middle}.studio-empty,.studio-gap-empty{border:1px dashed #dce2e6;background:#fafcfd;border-radius:12px;padding:25px;color:#7e8d96;font-size:12px;line-height:1.9;margin:20px 0}.studio-empty-inline{color:#a0a9b0;font-size:12px;padding:20px 0}.studio-metric-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.studio-metric{border:1px solid #e2e6e9;border-radius:12px;background:#fff;padding:19px}.studio-metric>small{font-size:10px;color:#8a98a0}.studio-metric>small.forecast{color:#a58240}.studio-metric h3,.studio-metric h4{font-size:13px;font-weight:500;line-height:1.7;margin:12px 0}.studio-metric>strong{display:block;font-size:24px;font-weight:600;line-height:1.5}.studio-metric>button{border:0;background:none;padding:13px 0 0;font-size:10px;color:#6e8a96;cursor:pointer}.studio-section-heading select{max-width:260px;border:1px solid #dce2e6;background:#fff;border-radius:7px;padding:8px;font-size:11px;color:#6d7b84}.studio-change{display:flex;gap:17px;align-items:baseline;margin:25px 0}.studio-change strong{font-size:30px;color:#248ba2;font-weight:500}.studio-change span{color:#8b979f;font-size:11px}.studio-bar-row{display:grid;grid-template-columns:45px minmax(0,1fr) 120px;gap:14px;align-items:center;margin:17px 0;font-size:11px}.studio-bar-row>div{background:#f0f4f6;border-radius:3px;overflow:hidden}.studio-bar-row i{display:block;height:17px;background:#45a8c0;border-radius:3px}.studio-bar-row strong{text-align:right;font-weight:400;color:#687b86}.studio-gap-empty{display:flex;gap:18px;align-items:flex-start;background:#f7fafb}.studio-gap-empty svg{flex-shrink:0;color:#7b9dab;margin-top:4px}.studio-gap-empty h3{font-size:16px;color:#3f555f;margin:0}.studio-gap-empty p{margin:10px 0}.studio-gap-result{border-top:1px solid #edf0f2;padding:18px 0}.studio-gap-result>strong{font-size:27px}.studio-gap-result p,.studio-signal p,.studio-ai-point p,.studio-panel li,.studio-panel>p:not(.studio-muted){font-size:13px;line-height:1.9;white-space:pre-wrap}.studio-gap-result small{font-size:11px;color:#7a8991}.studio-signal,.studio-ai-point{border-top:1px solid #edf0f2;padding:14px 0}.studio-scenario summary{font-size:14px;cursor:pointer;font-weight:500}.studio-scenario summary span{font-weight:400;font-size:10px;color:#94a0a8;margin-left:12px}.studio-scenario-fields{display:grid;grid-template-columns:1fr 1fr;gap:17px;margin:20px 0}.studio-scenario-fields label{display:flex;flex-direction:column;gap:8px;font-size:11px;color:#768892}.studio-scenario-fields label.wide{grid-column:1/-1}.studio-scenario-fields input{width:100%;border:1px solid #dce2e6;border-radius:7px;padding:10px;font-size:12px;background:#fff;color:#303e46;box-sizing:border-box}.studio-confirm{display:flex;align-items:center;gap:8px;font-size:11px;color:#7e8e97;margin:20px 0}.studio-scenario-result{border-left:3px solid #b59d70;background:#fcfaf5;padding:20px;margin-top:20px}.studio-scenario-result>strong{display:block;font-size:27px;margin:10px 0}.studio-scenario-result p,.studio-scenario-result small{font-size:11px;line-height:1.9;color:#8e8169}.studio-action{border:1px solid #e1e5e8;background:white;border-radius:12px;padding:19px;margin:13px 0}.studio-action>label{display:flex;gap:14px;cursor:pointer;align-items:flex-start}.studio-action input{margin-top:4px}.studio-action small{display:block;color:#7f939e;font-size:10px;margin-bottom:8px}.studio-action strong{font-size:13px;font-weight:500;line-height:1.8}.studio-action p{font-size:12px;color:#8a969f;line-height:1.8;margin-bottom:0}.studio-method{padding:20px 0;border-top:1px solid #e7ebee;color:#8b98a1;font-size:11px;line-height:1.9;margin-top:30px}.studio-method summary{cursor:pointer;color:#6b818d;font-size:12px}.studio-method h4{font-size:12px}.studio-error{color:#b4443d;background:#fff4f2;padding:14px 18px;border-radius:10px;font-size:12px;line-height:1.8}.studio-error button{border:0;background:none;color:inherit;text-decoration:underline;cursor:pointer}.studio-note{padding:12px 16px;background:#fff9ec;border-radius:9px;color:#9d8249;font-size:12px}.studio-source-drawer{font-size:13px;line-height:1.9}.studio-source-drawer>small{color:#8c9aa3;overflow-wrap:anywhere}.studio-source-drawer h2{font-size:21px;line-height:1.6;margin:20px 0}.studio-source-drawer h3{font-size:14px;margin-top:25px}.studio-source-drawer p{white-space:pre-wrap;overflow-wrap:anywhere}.studio-source-drawer dl{display:grid;grid-template-columns:110px 1fr;gap:13px}.studio-source-drawer dt{color:#8999a2}.studio-source-drawer dd{margin:0}.studio-source-drawer a{display:inline-block;color:#2585a1;margin-top:20px}.spinning{animation:studio-spin 1s linear infinite}@keyframes studio-spin{to{transform:rotate(360deg)}}
@media(max-width:1150px){.studio-filter-bottom{align-items:flex-start;flex-direction:column}.studio-market-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.studio-layout{grid-template-columns:155px minmax(0,1fr);gap:22px}.studio-stats>div{padding:0 15px}.studio-filter-top>label.studio-focus{min-width:0}.studio-filter-top small{display:none}}
@media(max-width:760px){.decision-studio{padding:22px 16px 45px}.studio-heading{align-items:flex-start;flex-direction:column;gap:13px}.studio-heading h1{font-size:26px}.studio-heading p:not(.studio-eyebrow){font-size:12px}.studio-filter{padding:17px}.studio-filter-top{flex-wrap:wrap;gap:14px}.studio-filter-top>label,.studio-filter-top>label.studio-focus{width:100%;min-width:0;flex:auto}.studio-filter-top .el-select{width:100%}.studio-filter-top>.studio-primary{width:100%}.studio-review{white-space:normal;line-height:1.8}.studio-layout{display:block}.studio-rail{position:static;flex-direction:row;height:auto;width:100%;margin-bottom:22px;display:flex;overflow-x:auto;gap:5px;padding-bottom:10px;border-bottom:1px solid #e4e9ec}.studio-rail>span,.studio-snapshot{display:none}.studio-rail>button{width:auto;flex-shrink:0;white-space:nowrap;gap:7px;padding:10px;font-size:12px}.studio-rail button small{display:none}.studio-section-heading{align-items:flex-start;flex-wrap:wrap;gap:12px}.studio-section-heading h2{font-size:21px}.studio-section-heading>span{white-space:normal}.studio-market-grid,.studio-chain,.studio-metric-grid{grid-template-columns:1fr}.studio-stats{grid-template-columns:1fr 1fr;row-gap:22px}.studio-stats>div:nth-child(2){border:0}.studio-stats strong{font-size:25px}.studio-panel{padding:18px}.studio-bar-row{grid-template-columns:38px minmax(0,1fr) 100px;gap:8px}.studio-scenario-fields{grid-template-columns:1fr}.studio-scenario-fields label.wide{grid-column:auto}.studio-scenario summary span{display:block;margin:8px 0}.studio-source-drawer dl{grid-template-columns:1fr;gap:5px}.studio-source-drawer dd{margin-bottom:12px}}
.detail-nav{display:flex;flex-wrap:wrap;gap:6px;padding-bottom:12px;margin-bottom:18px;border-bottom:1px solid #e1e9ed}
.detail-nav button{width:auto;margin:0;padding:9px 13px;background:transparent;color:#425b69;border:0;border-radius:8px;font-size:14px;cursor:pointer}

.detail-nav button[aria-current]{color:#126380;background:#e4f1f7;font-weight:650}
.gap-metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr));gap:10px}
.gap-metrics button{display:grid;gap:8px;text-align:left;background:#f5f9fb;color:#315269;border:1px solid #dce8ed;border-radius:12px;padding:16px;overflow-wrap:anywhere}
.gap-metrics strong{font-size:18px;color:#173748}
.gap-metrics button:hover{border-color:#126380}

.decision-studio{padding:24px 32px 60px;max-width:1350px}
.return-study{color:#126380;background:transparent;border:0;cursor:pointer;margin-bottom:12px}
.studio-heading{gap:16px;flex-wrap:wrap;margin-bottom:12px}
.studio-heading h1{font-size:25px;margin-right:auto}
.studio-heading label,.lab-export,.lab-switch,.lab-switch button{display:flex;align-items:center;gap:10px}
.studio-heading select{padding:9px;border:1px solid #ccdae2;background:white;border-radius:8px;color:#183449;max-width:220px}
.lab-options,.lab-fold{border:1px solid #dce6eb;background:white;border-radius:12px;margin:10px 0;padding:0 18px;color:#24465a;overflow-wrap:anywhere}
.lab-options summary,.lab-fold summary{cursor:pointer;padding:15px 0;font-weight:600}
.lab-options summary{font-size:14px;font-weight:400}
.lab-options b{color:#106888}
.lab-options .studio-filter{padding:0;margin:0 0 16px;border:none}
.lab-options .studio-filter-top{display:flex;align-items:end;margin-top:14px}
.studio-focus{flex:1}
.lab-switch{border-bottom:1px solid #dbe4e9;margin:12px 0 20px}
.lab-switch button{background:transparent;color:#516875;font-size:16px;border:none;border-bottom:3px solid transparent;padding:14px 16px;cursor:pointer}
.lab-switch button[aria-pressed=true]{color:#086584;border-color:#086584;font-weight:650}
.lab-switch small,.lab-export small{margin-left:auto;color:#587083}
.lab-export{margin-top:22px}
.studio-stats{grid-template-columns:repeat(3,1fr)}
.lab-fold[open]{padding-bottom:16px}
 .entry-view .studio-heading button{border-radius:8px;height:40px;padding:0 15px}
.entry-view .studio-heading .studio-primary{background:#076984}
</style>
