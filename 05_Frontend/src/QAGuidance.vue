<script setup>
import {Lightbulb,Sparkles} from 'lucide-vue-next'
const props=defineProps({tips:{type:Array,default:()=>[]},sources:{type:Array,default:()=>[]},busy:Boolean,requested:Boolean,demo:Boolean})
function source(id){return props.sources.find(r=>r.id===id)}
</script>
<template>
<section class="qa-guidance" role="note" aria-label="温馨提示">
 <Lightbulb :size="19" aria-hidden="true"/>
 <div class="qa-guidance-body"><div class="qa-guidance-heading"><strong>温馨提示</strong><span v-if="requested&&tips.length"><Sparkles :size="12"/>AI 根据本次问题生成</span></div>
  <p v-if="busy" role="status">正在结合本次问题与检索资料生成注意事项…</p>
  <p v-else-if="demo">本地演示未调用模型，暂未生成智能提示。</p>
  <template v-else-if="tips.length"><article v-for="(tip,index) in tips" :key="index" class="qa-generated-tip"><div class="qa-tip-labels"><b>{{tip.category}}</b><small>{{tip.kind==='evidence'?'有引用依据':'待核查建议'}}</small></div><p>{{tip.text}}</p><a v-for="id in tip.source_ids" :key="id" :href="source(id)?.url" target="_blank" rel="noopener noreferrer">{{source(id)?.title||id}} · {{source(id)?.published||'日期未载明'}} · {{source(id)?.reviewStatus||'复核状态未载明'}} ↗</a></article></template>
  <p v-else-if="requested">本次模型未生成额外注意事项；这不表示不存在关税、认证或贸易风险。</p>
  <p v-else>提交问题后，AI 将按需生成关税、认证、法规及贸易壁垒方面的注意事项；有依据的附引用，缺少依据的列为待核查建议。</p>
 </div>
</section>
</template>
<style scoped>
.qa-guidance{display:flex;align-items:flex-start;gap:12px;padding:16px 18px;margin:18px 0;border:1px solid #eae5d8;border-radius:12px;background:#fcfbf7;color:#766c51}.qa-guidance>svg{flex-shrink:0;margin-top:1px;color:#aa9258}.qa-guidance-body{min-width:0;flex:1}.qa-guidance-heading{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}.qa-guidance strong{font-size:13px;font-weight:600;color:#6b6045}.qa-guidance-heading>span{display:flex;gap:5px;align-items:center;font-size:10px;color:#a08e68}.qa-guidance p{margin:8px 0;font-size:12px;line-height:1.85;white-space:pre-wrap}.qa-guidance small{color:#938a74;font-size:10px;line-height:1.8}.qa-generated-tip{padding-top:12px;margin-top:12px;border-top:1px solid #eae5d8}.qa-tip-labels{display:flex;gap:10px;align-items:center}.qa-tip-labels b{font-size:11px;font-weight:500;color:#88734b}.qa-generated-tip a{display:block;color:#8c784f;overflow-wrap:anywhere;font-size:10px;line-height:1.8;margin-top:5px}@media(max-width:650px){.qa-guidance{padding:14px;gap:10px}}
</style>
