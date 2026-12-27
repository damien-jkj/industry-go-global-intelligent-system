<script setup>
import {policyHighlight} from './policyHighlights'
import RegistrationSteps from './RegistrationSteps.vue'
import VehicleBrief from './VehicleBrief.vue'
import TariffHistory from './TariffHistory.vue'
import RetailReferences from './RetailReferences.vue'
import {computed,ref,watch,onBeforeUnmount} from 'vue'
import {screenCompliance} from './api'
const props=defineProps({country:String,scan:Object,changed:Boolean,result:Object,form:Object})
const emit=defineEmits(['result','edit'])
const busy=ref(false),error=ref('')
const products={vehicle:'全新纯电乘用整车',battery:'单独出口的锂离子动力电池',parts:'整车散件'}
const request=computed(()=>({
 country:props.country,industry:props.scan.industry,review_mode:props.scan.review_mode,
 product:products[props.form.type],product_type:props.form.type,business:props.form.business,
 import_month:props.form.business==='一般贸易出口'?props.form.month||null:null,dispatch_country:'中国',
 origin_document:props.form.business==='一般贸易出口'?props.form.document:'unknown'
}))
const investment=computed(()=>props.form.business==='当地生产投资')
const schedule=ref(null),loadingExtra=ref(false),extraError=ref('')
async function previewSchedule(){
 if(loadingExtra.value||props.changed||props.scan.review_mode!=='standard')return
 const id=sequence
 loadingExtra.value=true
 extraError.value=''
 try{
  const {data}=await screenCompliance({...request.value,review_mode:'explore'})
  if(id!==sequence)return
  schedule.value=data.tariff_history
  if(!schedule.value)extraError.value='当前条件暂无可对照的历史税表。'
 }catch{
  if(id===sequence)extraError.value='暂时无法加载历史税表，请重试。'
 }finally{if(id===sequence)loadingExtra.value=false}
}
const directory=computed(()=>[
 ...(props.result?.directory||[]), ...(props.result?.process_guides||[])
].sort((a,b)=>Number(!!a.historical)-Number(!!b.historical)))
const compact=computed(()=>props.scan.review_mode==='standard' && directory.value.length>0)
const reminder=computed(()=>{
 if(investment.value)return '申请前请对照原文核实项目资格、技术标准和申报期限。'
 const product={vehicle:'车型认证',battery:'电池安全要求',parts:'散件归类'}[props.form.type]
 return '报价前请按预计进口日期核对原文，确认适用税率、原产资格和'+product+'。'
})
const guidance=computed(()=>{
 if(props.form.type!=='vehicle')return props.result.boundary
 const month=props.form.month
 const timing=month?('按 '+month+' 的申报条件核对税率。'):'进口月份未定，先按不享受优惠估算成本。'
 return timing+(props.form.document==='available'?'请进口方确认原产证明适用后，再比较两种报价。':'请进口方分别列出进口关税、其他税费和车型办理费用。')
})
const overview=computed(()=>{
 const r=props.result
 if(!r)return []
 const rows=[]
 if(investment.value){
  rows.push(['投资申请',r.checklist[0].action],['产品上市',r.checklist.find(i=>i.title==='车型技术文件'||i.title==='产品验证')?.action])
 }else{
  const t=r.tariff_history
  if(t){
   rows.push(['候选税目',t.codes.map(c=>c.code).join(' ｜ ')],
     ['历史税率对照','一般税表 '+t.ordinary.percent+'%　/　中国—东盟协定 '+t.acfta.percent+'%　·　2022 年原表，非本次适用税率'])
  }else rows.push([r.checklist[0].title,r.checklist[0].action])
  rows.push(['原产地文件',r.checklist.find(i=>i.title==='原产证明')?.action])
 }
 return rows.filter(([,value])=>value)
})
const remaining=computed(()=>props.result?.checklist.filter(i=>!overview.value.some(([,text])=>text===i.action))||[])
let sequence=0,timer
function invalidate(){clearTimeout(timer);sequence++;schedule.value=null;loadingExtra.value=false;extraError.value='';busy.value=false;error.value='';emit('result',null)}
watch([request,()=>props.changed,()=>props.scan.generated_at],()=>{
 invalidate()
 if(!props.changed)timer=setTimeout(check,220)
},{immediate:true})
onBeforeUnmount(()=>{clearTimeout(timer);sequence++})
async function check(){
 if(busy.value||props.changed)return
 invalidate()
 const id=sequence
 busy.value=true
 try{
  const {data}=await screenCompliance(request.value,props.scan.review_mode==='standard')
  if(id===sequence)emit('result',data)
 }catch(e){
  if(id===sequence)error.value=e.response?.status===422?'请检查商品类型和进口月份。':'筛查未完成，请检查登录状态和网络后重试。'
 }finally{if(id===sequence)busy.value=false}
}
</script>
<template>
<section class="screening">
 <div class="criteria">
 <h2>{{country}} · {{investment?'本地生产投资筛查':'商品壁垒筛查'}}</h2>
 <p class="scope">{{investment?'按当地生产项目核查，不套用整车进口优惠。':'中国发货 · 填写预计进口月可排除已过期政策。'}} 修改条件后自动更新。</p>
 <form @submit.prevent="check">
  <label>{{investment?'拟生产商品':'出口商品'}}<select :value="form.type" @change="emit('edit',{type:$event.target.value,document:'unknown'})">
    <option v-for="(name,key) in products" :key="key" :value="key">{{name}}</option>
  </select></label>
  <label>业务方式<select :value="form.business" @change="emit('edit',{business:$event.target.value,document:'unknown'})"><option>一般贸易出口</option><option>当地生产投资</option></select></label>
  <label v-if="form.business==='一般贸易出口'">预计进口月份（选填）<input type="month" min="2000-01" max="2099-12" :value="form.month" @input="emit('edit',{month:$event.target.value})"></label>
  <label v-if="form.business==='一般贸易出口'">产地文件<select :value="form.document" @change="emit('edit',{document:$event.target.value})">
    <option value="unknown">暂不清楚</option><option value="available">已取得</option><option value="unavailable">暂未取得</option>
  </select></label>
  <button v-if="error" class="studio-primary" :disabled="busy||changed">重新筛查</button>
 </form>
 </div>
 <p v-if="changed" role="status">上方扫描条件已更改，请先重新扫描市场。</p>
 <p v-if="busy" role="status">正在核对商品和适用条件…</p>
 <p v-if="error" role="alert">{{error}}</p>
 <div v-if="result&&!changed" aria-live="polite">
  <section v-if="!compact" class="check-plan">
   <h3>{{investment?'投资前先核对什么？':'报价前先核对什么？'}}</h3>
   <p class="boundary">{{investment?result.boundary:result.vehicle_brief?.decision || guidance}}</p>
   <dl><template v-for="[title,text] in overview" :key="title"><dt>{{title}}</dt><dd>{{text}}</dd></template></dl>
   <dl v-if="remaining.length" class="more-steps"><template v-for="item in remaining" :key="item.title"><dt>{{item.title}}</dt><dd>{{item.action}}</dd></template></dl>
  </section>
  <p v-if="!result.matched.length&&!result.directory?.length&&!result.has_historical_schedule&&!result.process_guides?.length" class="scope">{{scan.review_mode==='explore'?'资料库暂无匹配本次条件的政策条目。':'当前条件下暂无人工复核通过的政策条目。'}}{{investment?'这不代表项目已获批或能享受优惠。':'不能据此认定免税或无需许可。'}}</p>
  <section v-if="compact||result.has_historical_schedule" class="reference">
   <div class="reference-head"><h3>{{investment?'投资政策与技术标准':'进口政策与办理条件'}}</h3><small>待人工复核 · 不计入报告</small></div>
   <table v-if="compact" class="policy-points" aria-label="政策要点与原文">
    <thead><tr><th scope="col">事项</th><th scope="col">关键条件</th><th scope="col">原文</th></tr></thead>
    <tbody>
     <tr v-for="doc in directory" :key="doc.source_id">
      <th scope="row">{{doc.topic}}</th>
      <td><strong v-if="doc.historical" class="history-tag">历史资料</strong>{{policyHighlight(doc)}}</td>
      <td><a :href="doc.url" target="_blank" rel="noopener noreferrer" :aria-label="doc.topic+' · '+doc.publisher+'原文'" :title="[doc.publisher,doc.locator||doc.note?.locator].filter(Boolean).join(' · ')">查看原文 ↗</a></td>
     </tr>
    </tbody>
   </table>
   <template v-if="result.has_historical_schedule">
    <button type="button" :disabled="loadingExtra" :aria-expanded="!!schedule" @click="schedule?schedule=null:previewSchedule()">{{loadingExtra?'正在加载…':schedule?'收起历史税表':'查看 2022 年历史税表对照'}}</button>
    <p v-if="extraError" role="alert">{{extraError}}</p>
    <TariffHistory v-if="schedule" :entry="schedule"/>
   </template>
   <p class="scope">{{reminder}}</p>
  </section>
  <details v-if="compact">
   <summary>查看{{investment?'投资准备':'报价准备'}}清单</summary>
   <p>{{investment?result.boundary:guidance}}</p>
   <dl><template v-for="item in result.checklist" :key="item.title"><dt>{{item.title}}</dt><dd>{{item.action}}</dd></template></dl>
  </details>
  <VehicleBrief v-if="result.vehicle_brief" :brief="result.vehicle_brief" compact/>
  <TariffHistory v-if="result.tariff_history" :entry="result.tariff_history"/>
  <article v-for="r in result.matched" :key="r.source_id">
   <div class="topic"><b>{{r.topic}}</b><span :class="{pending:!r.reviewed}">{{r.reviewed?'原文已人工复核':'待复核线索'}}</span></div>
   <template v-if="r.note">
    <p>{{r.note.text}}</p>
    <RegistrationSteps v-if="r.note?.steps" :steps="r.note.steps"/>
    <small>{{r.note.locator}} · 核对日期 {{r.note.checked_on}}</small>
   </template>
   <p v-if="!r.note">{{result.evidence.find(s=>s.id===r.source_id)?.summary}}</p>
   <p><b v-if="r.note">核查建议　</b>{{r.reason}}</p>
   <small v-if="!r.note">{{result.evidence.find(s=>s.id===r.source_id)?.period}}</small>
   <a :href="r.url" target="_blank" rel="noopener noreferrer">{{result.evidence.find(s=>s.id===r.source_id)?.publisher}} · v{{r.version}} ↗</a>
   <a v-if="r.note?.reference_url" :href="r.note.reference_url" target="_blank" rel="noopener noreferrer">　{{r.note.reference_title}} ↗</a>
  </article>
  <details v-if="result.excluded.length"><summary>查看排除理由 · {{result.excluded.length}} 条</summary>
   <article v-for="r in result.excluded" :key="r.source_id">
    <a :href="r.url" target="_blank" rel="noopener noreferrer">{{r.topic}} · v{{r.version}} ↗</a>
    <a v-if="r.note?.reference_url" :href="r.note.reference_url" target="_blank" rel="noopener noreferrer">　{{r.note.reference_title}} ↗</a>
    <p v-if="r.note">{{r.note.text}}</p>
    <p>{{r.reason}}{{r.reviewed?'':'（原文待复核）'}}</p>
   </article>
  </details>
  <RetailReferences v-if="result.retail_references?.length" :pages="result.retail_references"/>
 </div>
</section>
</template>
<style scoped>
.criteria,.check-plan,.reference{background:white;border:1px solid #dce6eb;border-radius:12px;padding:20px 22px;margin:16px 0}
.screening dl.more-steps{margin:0}
.screening .check-plan h3{margin-top:0}
.policy-points{width:100%;table-layout:fixed;border-collapse:collapse;font-size:14px;text-align:left}
.policy-points th,.policy-points td{padding:10px 13px;border:1px solid #dce6eb;vertical-align:middle;text-align:left}
.policy-points thead th{background:#eef6fa;color:#22475b}
.policy-points th:first-child{width:23%}
.policy-points th:last-child{width:104px}
.policy-points a{white-space:nowrap}
.history-tag{color:#90520d;font-size:13px;margin-right:8px}
.reference-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}
.screening .reference-head h3{margin:0}
.screening .reference .scope{margin-top:14px;font-size:13px}
.screening .reference button{display:block;color:#076984;background:#eef7fa;cursor:pointer;font:inherit;font-weight:600;border:1px solid #c5dfe9;border-radius:7px;padding:7px 13px;margin:14px 0 0}
.screening .criteria h2{font-size:18px;margin:0 0 5px}
.screening{color:#17384b;font-size:14px;line-height:1.65;overflow-wrap:anywhere}
.screening h2,.screening p,.screening dd{margin:0}
.scope,.screening small{color:#526a7a}
.screening form{margin-top:18px;display:flex;align-items:end;gap:12px;flex-wrap:wrap}
.screening label{min-width:138px;flex:1;font-size:13px}
.screening label:first-child{min-width:min(225px,100%)}
.screening select,.screening input{display:block;width:100%;min-width:0;box-sizing:border-box;font:inherit;color:#17384b;height:40px;background:white;border:1px solid #bfd1da;border-radius:7px;padding:0 8px;margin-top:5px}
.screening h3{font-size:16px;margin:24px 0 10px}
.boundary,.empty{padding:12px 15px;background:#eef7fa;border-left:3px solid #137996}
.screening dl{display:grid;grid-template-columns:112px 1fr;gap:0;margin:12px 0 0}
.screening dt,.screening dd{border-top:1px solid #e5edf1;padding:10px 0}
.screening dt{font-weight:600;color:#264658}
.screening .studio-primary{height:40px;padding:0 18px;background:#076984;color:white;border:0;border-radius:7px;cursor:pointer;font:inherit;font-weight:600}
.screening .studio-primary:disabled{opacity:.55;cursor:not-allowed}
.screening .studio-primary:hover:not(:disabled){background:#085470}
.screening article{border-top:1px solid #dae5eb;padding:12px 0}
.screening .topic{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.screening .topic span{font-size:12px;color:#14624c}
.screening .topic .pending,.screening [role="alert"]{color:#955206}
.screening a,.screening summary{color:#086885;font-size:13px;cursor:pointer}
.screening small{margin-right:12px}
.screening summary{padding:12px 0}
@media(max-width:570px){.screening label{flex-basis:100%}.screening dl{grid-template-columns:1fr;gap:4px}.screening dd{padding-bottom:10px}}
</style>
