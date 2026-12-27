<script setup>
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
const extra=ref(null),loadingExtra=ref(false),extraError=ref('')
async function preview(){
 if(loadingExtra.value||props.changed||props.scan.review_mode!=='standard')return
 const id=sequence
 loadingExtra.value=true
 extraError.value=''
 try{
  const {data}=await screenCompliance({...request.value,review_mode:'explore'})
  if(id!==sequence)return
  extra.value=data.matched.filter(r=>!r.reviewed).map(r=>({...r,source:data.evidence.find(e=>e.id===r.source_id)}))
 }catch{
  if(id===sequence)extraError.value='暂时无法加载待复核资料，请重试。'
 }finally{if(id===sequence)loadingExtra.value=false}
}
let sequence=0
function invalidate(){sequence++;extra.value=null;loadingExtra.value=false;extraError.value='';busy.value=false;error.value='';emit('result',null)}
watch([request,()=>props.changed,()=>props.scan.generated_at],invalidate,{flush:'sync'})
onBeforeUnmount(()=>{sequence++})
async function check(){
 if(busy.value||props.changed)return
 invalidate()
 const id=sequence
 busy.value=true
 try{
  const {data}=await screenCompliance(request.value)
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
 <p class="scope">{{investment?'核对当地生产、产品上市和投资激励条件。':'从中国发货，按商品和预计进口时间核对进口手续及税费依据。'}}</p>
 <form @submit.prevent="check">
  <label>{{investment?'拟生产商品':'出口商品'}}<select :value="form.type" @change="emit('edit',{type:$event.target.value,document:'unknown'})">
    <option v-for="(name,key) in products" :key="key" :value="key">{{name}}</option>
  </select></label>
  <label>业务方式<select :value="form.business" @change="emit('edit',{business:$event.target.value,document:'unknown'})"><option>一般贸易出口</option><option>当地生产投资</option></select></label>
  <label v-if="form.business==='一般贸易出口'">预计进口月份（选填）<input type="month" min="2000-01" max="2099-12" :value="form.month" @input="emit('edit',{month:$event.target.value})"></label>
  <label v-if="form.business==='一般贸易出口'">产地文件<select :value="form.document" @change="emit('edit',{document:$event.target.value})">
    <option value="unknown">暂不清楚</option><option value="available">已取得</option><option value="unavailable">暂未取得</option>
  </select></label>
  <button class="studio-primary" :disabled="busy||changed">{{busy?'正在筛查…':'开始筛查'}}</button>
 </form>
 </div>
 <p v-if="changed" role="status">上方扫描条件已更改，请先重新扫描市场。</p>
 <p v-if="error" role="alert">{{error}}</p>
 <div v-if="result&&!changed" aria-live="polite">
  <section class="check-plan">
  <h3>{{investment?'投资前的准备清单':result.profile+' · 核查重点'}}</h3>
  <p class="boundary">{{result.boundary}}</p>
  <dl><template v-for="item in result.checklist" :key="item.title"><dt>{{item.title}}</dt><dd>{{item.action}}</dd></template></dl>
  </section>
  <VehicleBrief v-if="result.vehicle_brief" :brief="result.vehicle_brief"/>
  <TariffHistory v-if="result.tariff_history" :entry="result.tariff_history"/>
  <template v-if="result.process_guides?.length">
   <h3>办理参考 · {{result.process_guides.length}} 条</h3>
   <p class="scope">已比对收录版本，未经人工复核。仅用于准备材料，实际税率和准入资格需另行核实。</p>
   <article v-for="g in result.process_guides" :key="g.source_id">
    <b>{{g.topic}}</b>
    <p>{{g.note.text}}</p>
    <p><b>准备建议　</b>{{g.note.action}}</p>
    <small>{{g.note.locator}} · 原文核对 {{g.note.checked_on}}</small>
    <a :href="g.url" target="_blank" rel="noopener noreferrer">{{g.publisher}} · v{{g.version}} ↗</a>
   </article>
  </template>
  <h3>{{investment?'投资政策与技术标准':'政策与办理依据'}}</h3>
  <p v-if="!result.matched.length" class="scope">{{scan.review_mode==='explore'?'资料库暂无匹配本次条件的政策条目。':'当前条件下暂无人工复核通过的政策条目。'}}{{investment?'这不代表项目已获批或能享受优惠。':'不能据此认定免税或无需许可。'}}</p>
  <section v-if="scan.review_mode==='standard'" class="reference">
   <button v-if="!extra" type="button" :disabled="loadingExtra" @click="preview">{{loadingExtra?'正在查找…':'查看待复核的相关资料 →'}}</button>
   <p v-if="extraError" role="alert">{{extraError}}</p>
   <template v-if="extra">
    <b>{{extra.length?'待复核资料 · '+extra.length+' 条':'未找到其他相关资料'}}</b>
    <p class="scope">本次查看不改变报告资料范围。请对照原文核实项目适用性及有效期。</p>
    <article v-for="r in extra" :key="r.source_id">
     <b>{{r.topic}}</b>
     <p>{{r.note?.text || r.source?.summary || r.source?.title}}</p>
     <small>{{r.note?.locator || r.source?.period}}</small>
     <a :href="r.url" target="_blank" rel="noopener noreferrer">{{r.source?.publisher}} · 查看原文 ↗</a>
    </article>
   </template>
  </section>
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
.screening .check-plan h3{margin-top:0}
.screening .reference button{color:#076984;background:white;cursor:pointer;font-weight:600;border:0;padding:0}
.reference article{margin-top:12px}
.screening .reference article p{margin:6px 0}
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
.screening dl{display:grid;grid-template-columns:auto 1fr;gap:10px 22px;margin-top:17px}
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
