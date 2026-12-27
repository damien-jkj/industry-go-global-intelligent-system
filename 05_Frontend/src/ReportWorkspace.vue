<script setup>
import {inject} from 'vue'
import TradeReportWorkspace from './TradeReportWorkspace.vue'
const w=inject('workspace')
function switchReportType(type){
 showLibrary.value=type==='library'
 if(!showLibrary.value)w.reportType=type
}
function selectReport(value){
 showLibrary.value=false
 if(value.startsWith('trade:'))return w.open(value.slice(6))
 w.reportType='entry'
 return run(value)
}
import ReportAlerts from './ReportAlerts.vue'
import RegistrationSteps from './RegistrationSteps.vue'
import ReportAnalysis from './ReportAnalysis.vue'
import VehicleBrief from './VehicleBrief.vue'
import TariffHistory from './TariffHistory.vue'
import {computed,ref,onMounted,nextTick} from 'vue'
import {api,backendMode} from './api'
import {countryNames} from './countries'
import {modeNames,reviewLabel} from './reviewLabels'
import RetailReferences from './RetailReferences.vue'
import reportHtml from '../../01_Docs/report-design/report-prototype.html?raw'

const props=defineProps({context:{type:Object,default:()=>({})}})
const countries=[...new Set(['泰国','印度尼西亚',...countryNames])]
const products={vehicle:'全新纯电乘用整车',battery:'单独出口的锂离子动力电池',parts:'整车散件'}
const docs={unknown:'尚未确认',available:'已取得',unavailable:'暂未取得'}
const labels={business_note:'业务说明',origin_document:'原产地文件',import_month:'计划进口月',buyer_ceiling:'买方上限',seller_floor:'我方底价',currency:'币种',price_basis:'价格口径',metrics:'市场数据',previous_sales:'上年销量',sources:'数据来源',screening:'商品筛查和参考',pricing:'议价判断'}
const year=new Date().getFullYear()
const currency=c=>({'泰国':'THB','印度尼西亚':'IDR'}[c]||'USD')
const blank=country=>({country,market_year:year-1,product_type:'vehicle',business:'一般贸易出口',review_mode:'standard',import_month:'',origin_document:'unknown',business_note:'',currency:currency(country),buyer_ceiling:'',seller_floor:'',price_basis:''})
const form=ref({...blank(props.context.country||'泰国'),...props.context})
const staleScan=ref(false)
const linkedScan=computed(()=>form.value.scan_revision && form.value.country===props.context.country && form.value.review_mode===props.context.review_mode)
const report=ref(null), history=ref([]),busy=ref(false),error=ref(''),sample=ref(false)
const screen=computed(()=>report.value?.screening)
const input=computed(()=>report.value?.inputs)
const latest=computed(()=>!report.value||!history.value.some(r=>r.series===report.value.series&&r.version>report.value.version))
const importing=computed(()=>form.value.business==='一般贸易出口')
const key=r=>r.series+'/'+r.version
const stamp=t=>new Date(t).toLocaleString('zh-CN',{hour12:false})
const show=n=>n==null?'—':n.toLocaleString('zh-CN',{maximumFractionDigits:4})
const status=computed(()=>report.value?.changes.concat(report.value.updated_sections).map(k=>labels[k]).join('、'))
const target=ref(null)
const showLibrary=ref(w.reportType==='trade'&&!w.note)
const recent=computed(()=>[
 ...w.library.map(r=>({value:'trade:'+r.id,title:r.title,date:r.created*1000,kind:'市场研究'})),
 ...history.value.map(r=>({value:key(r),title:r.title,date:Date.parse(r.created),kind:'单国准入 · 第 '+r.version+' 版'}))
].sort((a,b)=>b.date-a.date).slice(0,6))
const historyState=ref('idle')
let refreshId=0
async function refresh(){
 const id=++refreshId
 historyState.value='loading'
 try{
  const {data}=await api.get('/reports')
  if(id===refreshId){history.value=data;historyState.value='ready'}
 }catch{
  if(id===refreshId)historyState.value='failed'
 }
}
onMounted(()=>{if(backendMode)refresh()})
function reset(){
 form.value=blank(form.value.country)
 report.value=null
 error.value=''
 sample.value=false
}
function updateMarket(){
 const {country,market_year,product_type,review_mode,business}=form.value
 form.value={...blank(country),market_year,product_type,review_mode,business,
   scan_revision:country===props.context.country?form.value.scan_revision:undefined}
}
async function run(path){
 if(busy.value)return
 error.value=''
 busy.value=true
 staleScan.value=false
 try{
  const f={...form.value}
  if(!linkedScan.value)delete f.scan_revision
  if(!importing.value)Object.assign(f,{import_month:null,origin_document:'unknown',buyer_ceiling:null,seller_floor:null,price_basis:''})
  for(const k of ['import_month','buyer_ceiling','seller_floor'])if(f[k]==='')f[k]=null
  if(report.value)Object.assign(f,{series:report.value.series,base_version:report.value.version})
  const {data}=path?await api.get('/reports/'+path):await api.post('/reports',f)
  if(!path) history.value=[{series:data.series,version:data.version,title:data.title,created:data.created},...history.value]
  report.value=data
  form.value={...data.inputs}
  sample.value=false
  await nextTick()
  target.value?.scrollIntoView({block:'start'})
  await refresh()
 }catch(e){
  const code=e.response?.status
  staleScan.value=e.response?.data?.detail?.code==='SCAN_CHANGED'
  error.value=staleScan.value?'扫描后市场资料已更新。请返回商品准入重新扫描，或使用最新资料保留当前填写内容。':code===409?'已有更新版本，请在历史记录中选择最新版。':code===422?'请检查统计年度、进口月份和单价。单价请填写正整数。':'报告请求失败，请检查后端和登录状态。'
  if(code===409)await refresh()
 }finally{busy.value=false}
}
function download(){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify(report.value,null,2)],{type:'application/json'}))
 a.download=report.value.title+'-第'+report.value.version+'版.json'
 a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function printReport(){window.print()}
</script>

<template>
<main class="reports" ref="target">
 <div class="toolbar tools">
  <h1>我的研究报告</h1>
  <button v-if="!showLibrary" :disabled="busy" @click="showLibrary=true">返回报告库</button>
  <select aria-label="报告类型" :value="showLibrary?'library':w.reportType" @change="switchReportType($event.target.value)" :disabled="busy">
   <option value="library">报告库</option>
   <option value="entry">单国准入分析</option>
   <option value="trade">市场研究与排名</option>
  </select>
  <select aria-label="查看历史版本" :disabled="busy||(!history.length&&!w.library.length)" :value="w.reportType==='trade'?(w.note?.id?'trade:'+w.note.id:''):report?key(report):''" @change="selectReport($event.target.value)" >
   <option value="" disabled>{{history.length||w.library.length?'查看历史版本':historyState==='loading'?'正在加载历史版本':historyState==='failed'?'历史版本加载失败':'暂无历史报告'}}</option>
   <optgroup v-if="w.library.length" label="市场研究与排名">
    <option v-for="r in w.library" :key="r.id" :value="'trade:'+r.id">{{r.title}} · {{stamp(r.created*1000)}}</option>
   </optgroup>
   <optgroup v-if="history.length" label="单国准入分析">
   <option v-for="r in history"  :key="key(r)" :value="key(r)">{{r.title}} · 第 {{r.version}} 版 · {{stamp(r.created)}}</option>
   </optgroup>
  </select>
  <button v-if="!showLibrary && report && w.reportType==='entry'" @click="reset" :disabled="busy">新建报告</button>
 </div>
 <section v-if="showLibrary || (w.reportType==='trade'&&!w.note)" class="report-start tools">
  <p>选择研究方向，或继续编辑已保存的报告。</p>
  <div class="choices">
   <button @click="w.navigate('评估')"><b>市场机会评估 →</b>比较多个市场的进口规模与增长潜力</button>
   <button @click="w.navigate('国别分析')"><b>国别市场简报 →</b>从市场趋势中整理年度指标和来源</button>
   <button @click="showLibrary=false;w.reportType='entry'"><b>单国准入分析 →</b>结合商品、进口时间和报价条件筛查</button>
  </div>
  <button v-if="w.study&&!w.note" class="record" @click="showLibrary=false;w.draft(w.study)"><b>用本次评估生成报告</b></button>
  <button v-if="w.note" class="record" @click="showLibrary=false;w.reportType='trade'"><b>继续编辑　{{w.note.title}}</b></button>
  <h2 v-if="recent.length">最近保存</h2>
  <button class="record" v-for="item in recent" :key="item.value" @click="selectReport(item.value)">
   <b>{{item.title}}</b><span>{{item.kind}}</span><time>{{stamp(item.date)}}</time>
  </button>
  <p v-if="w.problem" role="alert">{{w.problem}} <button @click="w.refresh()">重试</button></p>
 </section>
 <TradeReportWorkspace v-if="!showLibrary&&w.reportType==='trade'&&w.note"/>
 <p v-if="historyState==='failed'" class="warning" role="alert">
  历史列表暂时无法刷新，当前填写内容已保留。
  <button type="button" :disabled="busy" @click="refresh">重新加载历史版本</button>
 </p>
 <div v-show="!showLibrary&&w.reportType==='entry'">
 <p v-if="!backendMode" class="warning">当前为离线演示，连接后端后可生成和保存报告。</p>
 <form v-else @submit.prevent="run()" :class="{viewing:report}">
  <fieldset :disabled="busy">
   <div v-if="!report" class="paper">
    <h2>选择本次研判对象</h2>
    <p>{{linkedScan?'已带入商品准入的条件。生成前会核对扫描时的资料版本。':'选择市场、商品和统计年度，系统会查询当前资料库并保存第一版。'}}</p>
    <div class="grid">
     <label>目标市场<select v-model="form.country" @change="updateMarket"><option v-for="c in countries" :key="c">{{c}}</option></select></label>
     <label>出口商品<select v-model="form.product_type" @change="updateMarket"><option v-for="(v,k) in products" :value="k" :key="k">{{v}}</option></select></label>
     <label>业务方式<select v-model="form.business" @change="updateMarket"><option>一般贸易出口</option><option>当地生产投资</option></select></label>
     <label>统计年度<input type="number" v-model.number="form.market_year" min="2000" :max="year" required></label>
     <label>资料范围<select v-model="form.review_mode"><option v-for="(v,k) in modeNames" :key="k" :value="k">{{v}}</option></select></label>
    </div>
    <p class="hint">标准模式提供规则校验的统计与办理参考。严格模式仅用人工复核资料。探索模式含待复核线索。</p>
   </div>
   <article v-if="report" class="paper document">
    <div class="toolbar"><strong class="tag">第 {{report.version}} 版 · {{!latest?'历史版本':historyState==='failed'?'最新状态未确认':historyState==='loading'?'正在核对版本':'最新版本'}}</strong>
     <button type="button" class="tools" @click="printReport">打印 / 保存 PDF</button>
     <button type="button" class="tools" @click="download">导出 JSON</button></div>
    <ReportAlerts :key="key(report)" :path="key(report)"/>
    <h1>{{input.country}} · {{products[input.product_type]}}</h1>
    <p>{{input.business}}　·　{{input.market_year}} 年市场数据　·　{{modeNames[input.review_mode]}}　·　{{stamp(report.created)}} 生成</p>
    <p v-if="importing">中国发货　·　计划进口 {{input.import_month||'未定'}}　·　原产地文件{{docs[input.origin_document]}}</p>
    <section v-if="report.impacts?.length" class="impacts" aria-label="本版变化">
     <strong>与第 {{report.version-1}} 版相比</strong>
     <dl><template v-for="(item,i) in report.impacts" :key="i">
      <dt>{{item.title}}</dt><dd>{{item.detail}}</dd>
     </template></dl>
    </section>
    <p v-else-if="report.version>1" class="hint">{{status?'与上一版相比，更新了'+status:'与上一版相比，输入与资料未发生变化。'}}</p>
    <div class="lead">
     <strong>{{report.recommendation}}</strong>
     <p>{{report.summary}}</p>
     <p v-if="importing">{{report.pricing.advice}}</p>
     <a v-if="latest" href="#supplement" class="tools">补充业务信息，生成新版 ↓</a>
    </div>
    <ReportAnalysis :key="key(report)" :report="report"/>
    <h2>01　市场规模与变化</h2>
    <table><thead><tr><th>年度指标</th><th>数值</th><th>依据</th></tr></thead>
     <tbody><tr v-for="m in [...report.metrics,report.previous_sales]" :key="m.name+m.year">
      <th>{{m.year}} · {{m.name}}</th><td>{{show(m.value)}}{{m.value!=null?m.unit:''}}</td>
      <td>{{m.verdict}} <a v-for="id in m.sources" :key="id" :href="'#src-'+id">[{{Object.keys(report.sources).indexOf(id)+1}}] </a></td>
     </tr></tbody></table>
    <p class="hint">— 表示当前资料不足或存在冲突。充电接口按个统计，进口额为全球伙伴合计。</p>
    <RetailReferences v-if="screen.retail_references.length" :pages="screen.retail_references"/>
    <h2>02　商品准入与政策</h2>
    <p>{{screen.boundary}} 本次初筛未确定商品税率或优惠资格。</p>
  <VehicleBrief v-if="screen.vehicle_brief" :brief="screen.vehicle_brief"/>
  <TariffHistory v-if="screen.tariff_history" :entry="screen.tariff_history"/>
    <div v-for="g in screen.process_guides" :key="g.source_id" class="entry">
     <strong>{{g.topic}} · 办理参考，未经人工复核</strong>
     <p>{{g.note.text}} {{g.note.action}}</p>
     <a :href="g.url" target="_blank" rel="noopener">{{g.note.locator}} · 原文核对 {{g.note.checked_on}} · v{{g.version}} ↗</a>
    </div>
    <div v-for="g in screen.matched" :key="g.source_id" class="entry">
     <strong>{{g.topic}} · {{g.reviewed?'原文已人工复核':'待复核线索'}}</strong>
     <p>{{g.note?.text||screen.evidence.find(r=>r.id===g.source_id)?.summary}}</p>
     <RegistrationSteps v-if="g.note?.steps" :steps="g.note.steps"/>
     <p>{{g.reason}}</p>
     <a :href="g.url" target="_blank" rel="noopener">{{g.note?.locator||g.source_id}} · v{{g.version}} ↗</a>
    <a v-if="g.note?.reference_url" :href="g.note.reference_url" target="_blank" rel="noopener noreferrer">　{{g.note.reference_title}} ↗</a>
    </div>
    <p v-if="!screen.matched.length" class="hint">当前范围内没有匹配的商品政策，不能推定免税或免许可。</p>
    <div v-if="screen.excluded.length"><h3>未纳入的资料</h3><p v-for="r in screen.excluded" :key="r.source_id"><a :href="r.url" target="_blank" rel="noopener">{{r.topic}}</a>　{{r.reason}}</p></div>
    <h2>03　业务条件与下一步</h2>
    <p v-if="input.business_note" class="hint">以下内容供团队跟进，不参与自动政策判定。</p>
    <p v-if="input.business_note" class="note">企业补充（自述）　{{input.business_note}}</p>
    <template v-if="importing && (input.buyer_ceiling||input.seller_floor||input.price_basis)">
     <p>买方上限 {{show(input.buyer_ceiling)}}　·　我方底价 {{show(input.seller_floor)}}　·　{{input.currency}} / {{input.product_type==='vehicle'?'辆':'件或套'}}</p>
     <p>共同交付口径　{{input.price_basis||'尚未确认'}}</p>
    </template>
    <p v-for="r in screen.checklist" :key="r.title" class="entry"><b>{{r.title}}　</b>{{r.action}}</p>
    <h2>04　市场数据来源</h2>
    <p v-if="!Object.keys(report.sources).length">本版未引用市场统计资料。</p>
    <p v-for="(r,id,i) in report.sources" :key="id" :id="'src-'+id" class="source">
     <a :href="r.url" target="_blank" rel="noopener">[{{i+1}}] {{r.title||id}} ↗</a> · {{r.publisher}} · v{{r.version}} · {{reviewLabel(r)}}
    </p>
    <p class="hint">基础报告按资料库和筛查规则生成。AI 解读单独保存和导出。报价与企业说明均来自填写人。</p>
   </article>
   <div v-if="latest" id="supplement" class="paper tools">
    <h2>{{report?'补充业务信息':'业务信息（选填）'}}</h2>
    <p>{{report?'可同时修改多项。生成新版后，原报告仍可在历史版本中查看。':'暂时没有客户或报价也可以生成报告。'}}</p>
    <div v-if="importing" class="grid">
     <label>预计进口月份<input type="month" v-model="form.import_month"></label>
     <label>原产地文件<select v-model="form.origin_document"><option v-for="(v,k) in docs" :key="k" :value="k">{{v}}</option></select></label>
    </div>
    <label>目标客群、渠道或其他约束<textarea v-model="form.business_note" rows="2" maxlength="800" placeholder="例如，拟先接触城市通勤客群，尚无当地售后合作方。"></textarea></label>
    <details v-if="importing" :open="!!(input?.buyer_ceiling||input?.seller_floor||input?.price_basis)">
     <summary>已有买方或内部报价？补充价格条件</summary>
     <div class="grid"><label>每单位买方上限<input type="number" min="1" max="100000000000000" v-model.number="form.buyer_ceiling"></label>
      <label>每单位我方底价<input type="number" min="1" max="100000000000000" v-model.number="form.seller_floor"></label>
      <label>币种<select v-model="form.currency"><option>THB</option><option>IDR</option><option>CNY</option><option>USD</option></select></label></div>
     <label>共同交付地点、计价单位及费用范围<input v-model="form.price_basis" maxlength="180" placeholder="仅在双方口径一致时填写，例如曼谷到店、每辆、含运费"></label>
    </details>
    <button class="go">{{busy?'正在读取资料…':report?'生成新版报告':'生成出海分析报告'}}</button>
   </div>
   <p v-else class="hint tools">当前为只读历史版本，请打开同一份报告的最新版本继续补充。</p>
  </fieldset>
 </form>
 <p v-if="error" role="alert">{{error}}</p>
 <button type="button" v-if="staleScan && linkedScan" :disabled="busy" @click="form.scan_revision=undefined;run()">保留填写内容，用最新资料生成</button>
 <details class="tools sample" @toggle="sample=$event.target.open">
  <summary>查看原始交互样例（固定泰国案例）</summary>
  <iframe v-if="sample" title="泰国报告固定样例" :srcdoc="reportHtml" sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox"></iframe>
 </details>
 </div>
</main>
</template>
<style scoped>
.reports{margin:0 auto;max-width:1060px;padding:32px;color:#193c4c;font-size:15px;line-height:1.65;overflow-wrap:anywhere}
.reports *{box-sizing:border-box}
.reports .toolbar{display:flex;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:18px}
.toolbar>:first-child{margin-right:auto}
.reports .toolbar select{width:min(100%,260px)}
.reports .toolbar select[aria-label="报告类型"]{width:175px}
.report-start .choices{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:20px 0 34px}
.reports .report-start button{height:auto;font-weight:400;background:white;text-align:left;color:#526d7d;border:1px solid #d9e5eb;border-radius:12px;padding:18px;line-height:1.65;cursor:pointer}
.reports .report-start button:hover{border-color:#1685a6}
.report-start b{display:block;color:#125975;font-size:16px;margin-bottom:6px}
.reports .report-start .record{display:grid;grid-template-columns:1fr auto auto;gap:18px;width:100%;margin:8px 0;align-items:center}
.record b{margin:0}
.reports h1{font-size:26px;letter-spacing:-.5px;margin:0}
.reports h2{font-size:19px;margin:0 0 8px}
.document h2{margin:30px 0 12px;padding-bottom:8px;border-bottom:2px solid #226882}
.reports p{margin:6px 0}
.reports fieldset{padding:0;margin:0;border:0;min-width:0}
.paper{background:white;border:1px solid #d2e0e5;border-radius:14px;padding:clamp(18px,3vw,38px);margin-bottom:18px}
.document{border-top:5px solid #0b657f}
.reports .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,225px),1fr));gap:14px;margin:14px 0}
.reports label{font-size:14px;font-weight:600;display:grid;gap:5px;min-width:0}
.reports :is(input,select,textarea,button){font:inherit;font-weight:400;background:white;border:1px solid #b4ccd5;border-radius:7px;padding:8px 11px;width:100%;min-width:0;color:inherit}
.reports :is(input,select,button){height:42px}
.reports button{width:auto;cursor:pointer;font-weight:600}
.reports button:disabled{opacity:.6}
.reports .go{background:#076984;color:white;border:0;padding:0 23px;margin-top:14px}
.reports .go:hover{background:#09536b}
.reports details{margin-top:16px}
.reports summary,.reports a{color:#086885;cursor:pointer}
.reports .tag{color:#086885;letter-spacing:1px}
.impacts{margin:18px 0}
.impacts dl{display:grid;grid-template-columns:minmax(90px,24%) 1fr;margin:8px 0;font-size:14px}
.impacts dt,.impacts dd{margin:0;border-bottom:1px solid #d4e3ea;padding:8px 10px}
.impacts dt{background:#edf5f8;font-weight:600}
.lead{background:#edf7f6;border-left:4px solid #148076;padding:18px 22px;margin:22px 0}
.lead strong{font-size:18px}
.reports table{border-collapse:collapse;width:100%;min-width:0;table-layout:fixed}
.reports td,.reports th{border:1px solid #d4e3ea;text-align:left;padding:9px 12px;white-space:normal;font-size:14px}
.reports tbody th{font-weight:400}
.reports thead{background:#edf5f8}
.reports td:nth-child(2){text-align:right;font-variant-numeric:tabular-nums;font-weight:600}
.entry{padding:12px 0;border-bottom:1px solid #deebef}
.hint,.source,.entry a{font-size:13px;color:#516c7c}
.note{white-space:pre-wrap;background:#f1f6fa;padding:12px}
.reports [role=alert],.warning{color:#9c4515}
.sample iframe{width:100%;height:78vh;border:1px solid #ccdfe5}
@media(max-width:650px){.reports{padding:14px}.reports td,.reports th{font-size:12px;padding:6px}.reports h1{font-size:21px}}
@media print{
 .reports .tools{display:none!important}
 .reports,.paper{border:0;padding:0;max-width:none;margin:0}
 .entry,tr,.lead,h2,.reports :deep(.model){break-inside:avoid}
 .reports :deep(.retail h3),.reports :deep(.retail>p){break-after:avoid}
 h2{break-after:avoid}
 :global(.voyage-sidebar){display:none!important}
 :global(body:has(.reports) *){overflow:visible!important;max-height:none!important}
 :global(body:has(.reports) .voyage-layout){display:block!important;min-height:0!important}
}
</style>
