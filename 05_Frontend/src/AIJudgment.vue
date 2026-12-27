<script setup>
const props=defineProps({result:{type:Object,required:true},interactiveSources:Boolean})
defineEmits(['open-source'])
function source(id){return props.result.evidence?.find(r=>r.id===id)}
function safeUrl(value){try{const u=new URL(value);return ['https:','http:'].includes(u.protocol)?u.href:undefined}catch{return undefined}}
const labels={target_evidence:'结合目标市场资料的综合判断',comparison_only:'仅供比较的初步判断，目标市场适用性待核验',no_evidence:'证据不足，以下判断与建议尚待验证'}
</script>
<template>
 <section v-if="result.assessment" class="ai-judgment" aria-label="分析结论">
  <h2>分析结论</h2><small>{{result.calls?'UN Comtrade · 本地评分与模型解读':result.assessment.basis==='trade'?'UN Comtrade · 本地计算':result.assessment.basis==='registration'?'品牌与车型数据 · 本地计算':labels[result.assessment.basis]}}</small>
  <p class="judgment-conclusion">{{result.assessment.conclusion}}</p>
  <slot/>
  <template v-for="(pair,index) in result.question_answers" :key="index">
   <h3>{{index+1}}. {{pair.question}}</h3>
   <p style="white-space:pre-line">{{pair.text}}</p>
  </template>
  <h3>{{result.study?.items?.length?'如何取舍':result.question_answers?.length?'筛选依据':'为什么这样判断'}}</h3><p>{{result.assessment.rationale}}</p>
  <div v-if="result.assessment.source_ids.length" class="judgment-citations"><template v-for="id in result.assessment.source_ids" :key="id"><button v-if="interactiveSources" type="button" @click="$emit('open-source',id)">{{source(id)?.title||id}} ↗</button><a v-else :href="safeUrl(source(id)?.url)" target="_blank" rel="noopener noreferrer">{{source(id)?.title||id}} ↗</a></template></div>
  <div v-if="result.assessment.limitations.length" class="judgment-limits"><h3>判断边界</h3><ul><li v-for="(limit,i) in result.assessment.limitations" :key="i">{{limit}}</li></ul></div>
 </section>
 <section v-if="result.recommendations?.length" class="ai-recommendations" aria-label="行动建议"><h2>行动建议</h2><small>建议由模型综合提出，仍需结合企业条件验证。</small><ol><li v-for="(action,i) in result.recommendations" :key="i"><strong>{{action.text}}</strong><p>{{action.rationale}}</p><div class="judgment-citations"><template v-for="id in action.source_ids" :key="id"><button v-if="interactiveSources" type="button" @click="$emit('open-source',id)">{{source(id)?.title||id}} ↗</button><a v-else :href="safeUrl(source(id)?.url)" target="_blank" rel="noopener noreferrer">{{source(id)?.title||id}} ↗</a></template></div></li></ol></section>
</template>
<style scoped>
.ai-judgment,.ai-recommendations{margin:0 0 28px;color:#354956;overflow-wrap:anywhere}.ai-judgment{padding:20px 23px;background:#f3f8fa;border-left:3px solid #3e778d;border-radius:0 10px 10px 0}.ai-judgment h2,.ai-recommendations h2{font-size:19px;line-height:1.7;margin:0 0 4px;color:#233f50}.ai-judgment small,.ai-recommendations small{font-size:12px;line-height:1.8;color:#768b98}.ai-judgment p,.ai-recommendations p{font-size:15px;line-height:1.95;white-space:pre-wrap;margin:8px 0 12px}.ai-judgment .judgment-conclusion{font-size:18px;line-height:1.85;font-weight:600;margin:15px 0 19px;color:#244354}.ai-judgment h3{font-size:14px;margin:16px 0 5px;color:#526b7b}.judgment-limits ul{margin:7px 0 0;padding-left:18px}.judgment-limits li{font-size:13px;line-height:1.85;margin-bottom:4px}.ai-recommendations ol{padding-left:22px}.ai-recommendations li{margin:15px 0 22px;font-size:15px;line-height:1.9}.judgment-citations{display:flex;flex-wrap:wrap;gap:7px}.judgment-citations a,.judgment-citations button{border:0;background:#eaf2f6;color:#426a80;border-radius:5px;text-decoration:none;text-align:left;padding:5px 8px;font:inherit;font-size:12px;line-height:1.6;cursor:pointer}.judgment-citations a:hover,.judgment-citations button:hover{text-decoration:underline}@media(max-width:600px){.ai-judgment{padding:16px}.ai-judgment .judgment-conclusion{font-size:17px}}
</style>
