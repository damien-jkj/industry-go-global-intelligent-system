<script setup>
import {ref,watch} from 'vue'
const props=defineProps({guide:{type:Object,required:true}})
const feedback=ref(''), body=ref(null), panel=ref(null)
watch(()=>props.guide,()=>{
  feedback.value=''
  if(panel.value) panel.value.open=false
})
async function copy(){
  const original=props.guide
  try{
    await navigator.clipboard.writeText(original.inquiry)
    if(original===props.guide) feedback.value='已复制，可发给进口方或报关行。'
  }catch{
    if(original!==props.guide || !body.value) return
    const range=document.createRange()
    range.selectNodeContents(body.value)
    const selection=window.getSelection()
    selection?.removeAllRanges()
    selection?.addRange(range)
    feedback.value='浏览器未允许自动复制，请手动复制上方文字。'
  }
}
</script>
<template>
 <div class="rate-verify">
  <p><strong>何时核对税率？</strong>　{{guide.event}}</p>
  <details ref="panel">
   <summary>查当期税率 · 复制给进口方的核价清单</summary>
   <p>{{guide.exception}}</p>
   <p><a :href="guide.portal_url" target="_blank" rel="noopener noreferrer">{{guide.portal}} ↗</a>　{{guide.candidates}}</p>
   <p>{{guide.instructions}} <a :href="guide.authority_url" target="_blank" rel="noopener noreferrer">{{guide.authority}} ↗</a></p>
   <div ref="body" class="inquiry">{{guide.inquiry}}</div>
   <button type="button" @click="copy">复制核价清单</button>
   <span role="status">{{feedback}}</span>
  </details>
 </div>
</template>
<style scoped>
.rate-verify{margin:12px 0;line-height:1.65;font-size:14px}
details{background:#f1f6f8;padding:10px 12px;border-radius:6px}
summary{cursor:pointer;color:#126080;font-weight:600}
.inquiry{white-space:pre-line;background:white;border:1px solid #cbdde4;border-radius:6px;padding:12px;user-select:text}
button{background:#126080;color:white;padding:8px 12px;border:0;border-radius:6px;cursor:pointer;margin:8px 8px 0 0;font:inherit}
a{color:#126080;text-decoration:underline}
@media print{button,[role=status]{display:none}}
</style>
