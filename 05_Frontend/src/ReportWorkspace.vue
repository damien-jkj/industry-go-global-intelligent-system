<script setup>
import {inject,ref} from 'vue'
import {api} from './api'
import {money} from './trade'
const w=inject('workspace'),msg=ref(''),busy=ref(false)
async function save(word=false){
 busy.value=true;msg.value=''
 try{
  const {data}=await api.post('/decision/'+(word?'export-word':'notebooks'),w.note,word?{responseType:'blob'}:{})
  if(word){
   const a=document.createElement('a');a.href=URL.createObjectURL(data);a.download=w.note.title+'.docx';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500)
  }else{await w.refresh();msg.value='已保存为新版本'}
 }catch{msg.value='操作失败，请检查登录状态和正文长度（最多 13000 字）。'}
 finally{busy.value=false}
}
function print(){window.print()}
</script>
<template>
<div class="notes">
 <div class="controls"><h1>我的研究报告</h1><button @click="w.navigate('评估')">新建市场评估 →</button></div>
 <select class="controls" aria-label="打开历史版本" @change="w.open($event.target.value);$event.target.value=''">
  <option value="" disabled selected>历史版本 · {{w.library.length}}</option>
  <option v-for="r in w.library" :key="r.id" :value="r.id">{{new Date(r.created*1000).toLocaleString()}} · {{r.title}}</option>
 </select>
 <p role="status" class="controls">{{msg||w.problem}}</p>
 <article v-if="w.note">
  <div class="controls"><button :disabled="busy" @click="save()">保存新版本</button><button :disabled="busy" @click="save(true)">导出 Word</button><button @click="print">打印 / PDF</button></div>
  <input class="controls" aria-label="报告标题" v-model="w.note.title" maxlength="150">
  <h2 class="paper">{{w.note.title}}</h2>
  <div v-if="Object.keys(w.note.bars).length" class="bars">
   <b>纯电乘用车进口额</b>
   <div v-for="(v,k) in w.note.bars" :key="k"><span>{{k}}</span><i :style="{width:100*v/Math.max(...Object.values(w.note.bars))+'%'}"></i>{{money(v)}}</div>
  </div>
  <textarea class="controls" aria-label="报告正文" v-model="w.note.body" rows="20"></textarea>
  <div class="paper">{{w.note.body}}</div>
 </article>
 <p v-else>{{w.library.length?'从历史版本中选择一份报告。':'在市场机会评估或 AI 研究助手中生成第一份报告。'}}</p>
</div>
</template>
<style scoped>
.notes{max-width:960px;margin:auto;padding:4%;color:#183e50}.notes h1{font-size:26px;margin:0 auto 0 0}
.controls{display:flex;gap:12px;flex-wrap:wrap;margin:14px 0;align-items:center;max-width:100%}
.notes button,select,input,textarea{background:white;border:1px solid #d7e2e8;border-radius:10px;padding:11px;color:#125975;font:inherit}
.notes article{background:white;padding:3%;border:1px solid #e1e9ed;border-radius:16px}
input,textarea{width:100%;line-height:1.9;color:#1b3946}input{font-weight:700;font-size:19px}
.bars>div{display:grid;grid-template-columns:20% 1fr 30%;gap:10px;align-items:center;margin:9px 0;font-size:13px}
i{border-top:9px solid #17848a}.paper{display:none}
@media print{.controls,:global(.voyage-sidebar){display:none!important}:global(.voyage-layout){display:block!important}.paper{display:block;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.7}.notes article{border:none}}
</style>
