<script setup>
import {inject,ref,watch,onBeforeUnmount} from 'vue'
import {api} from './api'
import {money} from './trade'
const w=inject('workspace'),msg=ref(''),busy=ref(false)
const focus=ref(''),preview=ref(null),writing=ref(false),undo=ref(null)
const pdf=ref(''),pdfError=ref(''),editing=ref(true)
watch(()=>w.note&&[w.note.title,preview.value?.merged??w.note.body],(draft,_,cleanup)=>{
 let active=true,url=''
 const controller=new AbortController()
 pdf.value='';pdfError.value=''
 const timer=setTimeout(async()=>{
  if(!draft)return
  try{
   const {data}=await api.post('/decision/notebooks/pdf',{title:draft[0],body:draft[1]},{responseType:'blob',signal:controller.signal})
   if(active){url=URL.createObjectURL(data);pdf.value=url}
  }catch{if(active)pdfError.value='PDF 编译失败，请检查后端服务与 PDF 依赖。'}
 },350)
 cleanup(()=>{active=false;clearTimeout(timer);controller.abort();if(url)URL.revokeObjectURL(url)})
},{immediate:true})
const composing=ref(false)
let request
function cancel(){request?.abort();request=null;writing.value=false}
onBeforeUnmount(cancel)
watch(()=>w.note,()=>{cancel();editing.value=true;composing.value=false;preview.value=undo.value=null;msg.value=focus.value=''})
async function write(){
 if(busy.value||writing.value||!w.briefScope)return
 const controller=request=new AbortController()
 const {plan,version}=w.briefScope
 writing.value=true;preview.value=null;msg.value=''
 try{
  const {data}=await api.post('/decision/notebooks/brief',{plan,version,focus:focus.value.trim()},{timeout:150000,signal:controller.signal})
  if(request!==controller)return
  const brief=data.sections.map((s,i)=>'## '+s.title+'\n'+s.text+'\n\n依据　'+(s.evidence||[]).map(e=>e.name).join('、')+(i===1&&data.chart?'\n\n```market-share\n'+JSON.stringify(data.chart)+'\n```':'')).join('\n\n')
  const markets=[...new Map(data.sections.flatMap(s=>s.evidence||[]).map(e=>[e.name,e])).values()]
  const header='| 市场 | 进口额 | 三年复合增速 | 中国来源占比 | 占比同比变化 |'
  const evidence=[header,'| --- | --- | --- | --- | --- |',...markets.map(e=>[
    '',e.name,money(e.total),(100*e.cagr).toFixed(1)+'%',(100*e.share).toFixed(1)+'%',
    (100*e.change).toFixed(1)+' 个百分点',''].join('|'))].join('\n')
  const scope='研究范围　'+(plan.region||'全球')+' · '+plan.year+' 年 · 纯电乘用车'
  const mandate=focus.value.trim()?'\n\n企业关注　'+focus.value.trim():''
  const appendix=evidence?'\n\n## 数据与方法\n'+plan.year+' 年 · '+(plan.region||'全球')+' · UN Comtrade · HS 870380 · 资料版本 '+version.slice(0,8)+'\n\n进口额按当年美元统计。中国来源占比以各市场该品类进口总额为分母。\n\n'+evidence:''
  composing.value=false
  preview.value={...data,original:w.note.body,merged:scope+mandate+'\n\n'+brief+appendix}
 }catch(e){
  if(request!==controller)return
  const d=e.response?.data?.detail
  msg.value=typeof d==='string'?d:({'MODEL_AUTH_FAILED':'模型认证失败，请检查密钥。','MODEL_TIMEOUT':'生成超时，原稿已保留。','MODEL_RATE_LIMITED':'模型请求受限，请稍后重试。'}[d?.code]||'生成失败，请检查模型服务。原稿已保留。')
 }finally{if(request===controller)cancel()}
}
function adopt(){
 const p=preview.value
 if(p.original!==w.note.body){msg.value='原稿已变更，请重新生成。';return}
 undo.value=p;w.note.body=p.merged;preview.value=null
 msg.value='已采用决策报告，可撤销或保存新版本。'
}
async function save(word=false){
 const note=w.note
 busy.value=true;msg.value=''
 try{
  const {data}=await api.post('/decision/'+(word?'export-word':'notebooks'),note,word?{responseType:'blob'}:{})
  if(w.note!==note)return
  if(word){
   const a=document.createElement('a');a.href=URL.createObjectURL(data);a.download=w.note.title+'.docx';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500)
  }else{note.id=data.id;await w.refresh();if(w.note===note)msg.value='已保存为新版本'}
 }catch{if(w.note===note)msg.value='操作失败，请检查登录状态和正文长度（最多 13000 字）。'}
 finally{busy.value=false}
}
function print(){window.print()}
</script>
<template>
<div class="notes">
 <div class="controls"><button @click="w.navigate('评估')">{{w.study?'返回市场评估':'开始市场评估'}} →</button></div>
 <p v-if="msg||w.problem" role="status" class="controls">{{msg||w.problem}}</p>
 <article v-if="w.note">
  <div class="controls toolbar">
   <strong>{{editing&&!preview?'报告编辑':'报告预览'}}</strong>
   <button v-if="w.briefScope&&!preview" :disabled="writing||busy" :aria-expanded="composing" @click="composing=!composing">AI 撰写</button>
   <button v-if="undo&&!preview&&w.note.body===undo.merged" :disabled="writing||busy" @click="w.note.body=undo.original;undo=null;msg=''">撤销采纳</button>
   <button :disabled="busy||writing||!!preview" @click="save()">保存新版本</button>
   <button :disabled="busy||writing||!!preview" @click="save(true)">导出 Word</button>
   <button v-if="!preview" @click="editing=!editing">{{editing?'预览 PDF':'编辑原稿'}}</button>
   <a v-if="pdf" :href="pdf" :download="w.note.title+'.pdf'">下载 PDF</a>
   <button v-if="pdfError" @click="print">打印 / PDF</button>
  </div>
  <section v-if="w.briefScope&&(composing||preview)" class="controls compose">
   <template v-if="!preview"><span>仅向 DeepSeek 发送评估年份、市场指标、排名、预测和下方关注点。标题与正文不发送。按用量计费。</span>
   <input v-model="focus" maxlength="200" :disabled="writing" placeholder="企业关注点（选填）" aria-label="企业关注点">
   <button v-if="!writing" class="compose-run" :disabled="busy" @click="write">用 DeepSeek 撰写简报</button>
   <button v-else @click="cancel">正在生成 · 停止等待</button>
   </template><div v-if="preview" class="brief">
    <strong>AI 草稿预览</strong>

    <p v-if="preview.merged.length>13000">报告超出保存长度，请重新生成。</p>
    <button class="compose-run" :disabled="busy||preview.merged.length>13000" @click="adopt">采用此报告</button>
    <button @click="preview=null">放弃预览</button>
   </div>
  </section>
  <iframe v-if="pdf&&(preview||!editing)" :src="pdf" title="研究报告 PDF" style="width:100%;height:75vh;border:0"></iframe>
  <p v-else-if="preview||!editing||pdfError" class="controls" role="status">{{pdfError||'正在排版报告…'}}</p>
  <div v-if="pdfError&&(preview||!editing)" class="fallback">{{preview?.merged??w.note.body}}</div>
  <h2 class="paper">{{w.note.title}}</h2>
  <template v-if="editing&&!preview"><input class="controls" aria-label="报告标题" :readonly="writing||busy" v-model="w.note.title" maxlength="150">
  <div v-if="Object.keys(w.note.bars).length" class="bars">
   <b>纯电乘用车进口额</b>
   <div v-for="(v,k) in w.note.bars" :key="k"><span>{{k}}</span><i :style="{width:100*v/Math.max(...Object.values(w.note.bars))+'%'}"></i>{{money(v)}}</div>
  </div>
  <textarea class="controls" aria-label="报告正文" :readonly="writing||busy" v-model="w.note.body" rows="20"></textarea>
  </template>
  <div class="paper">{{preview?.merged??w.note.body}}</div>
 </article>
 <p v-else>{{w.library.length?'从历史版本中选择一份报告。':'在市场机会评估或 AI 研究助手中生成第一份报告。'}}</p>
</div>
</template>
<style scoped>
.notes{max-width:960px;margin:auto;padding:4%;color:#183e50}.notes h1{font-size:26px;margin:0 auto 0 0}
.controls{display:flex;gap:12px;flex-wrap:wrap;margin:14px 0;align-items:center;max-width:100%}
.notes button,select,input,textarea{background:white;border:1px solid #d7e2e8;border-radius:10px;padding:11px;color:#125975;font:inherit}
.notes article{background:white;padding:3%;border:1px solid #e1e9ed;border-radius:16px}
input,textarea{box-sizing:border-box;width:100%;line-height:1.9;color:#1b3946}input{font-weight:700;font-size:19px}
.bars>div{display:grid;grid-template-columns:20% 1fr 30%;gap:10px;align-items:center;margin:9px 0;font-size:13px}
.compose{background:#f1f8f8;border-radius:12px;padding:16px;color:#345564;font-size:14px;line-height:1.7}
.compose input{box-sizing:border-box}.notes .compose-run{background:#096777;color:white;cursor:pointer}
.brief{width:100%;overflow-wrap:anywhere}.brief details{color:#416b78;margin-bottom:12px}.brief summary{cursor:pointer}
.brief h3{margin:14px 0 4px}.brief p{margin:5px 0 10px;white-space:pre-wrap}
i{border-top:9px solid #17848a}.paper{display:none}.fallback{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.7}
@media print{.controls,.fallback,iframe,:global(.voyage-sidebar){display:none!important}:global(.voyage-layout){display:block!important}.paper{display:block;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.7}.notes article{border:none}}
.notes .toolbar,.notes .brief{display:flex;align-items:center;flex-wrap:wrap;gap:8px}.notes .toolbar>strong,.notes .brief>strong{margin-right:auto;color:#203c49}.notes .toolbar a,.notes .toolbar button,.notes .brief button{font:inherit;font-size:14px;text-decoration:none;border:1px solid #cfdee2;border-radius:8px;padding:7px 12px;color:#176172;background:white}.notes .toolbar a,.notes .brief .compose-run{background:#096674;color:white}.notes article{padding:16px}.notes iframe{display:block;border-radius:8px}.notes .compose input{font-size:15px;font-weight:400}.notes .compose{padding:12px;margin:8px 0}.notes .toolbar{margin:0 0 10px}.notes h1{margin:0;font-size:clamp(23px,3vw,30px)}
</style>
