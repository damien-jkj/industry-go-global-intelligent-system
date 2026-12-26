<script setup>
import {computed, ref, watch} from 'vue'
const props = defineProps({entry:{type:Object,required:true}})
const rule = computed(()=>props.entry.origin_rule)
const fob = ref(''), materials = ref(''), panel = ref(null)
watch(()=>props.entry, ()=>{
  fob.value = materials.value = ''
  if (panel.value) panel.value.open = false
})
// Work in minor units. Never compare a rounded display value with the threshold.
function minor(value) {
  const m = /^(\d{1,14}|\d{1,3}(?:,\d{3}){1,4})(?:\.(\d{1,2}))?$/.exec(value.trim())
  return m ? BigInt(m[1].replaceAll(',','')+(m[2]||'').padEnd(2,'0')) : null
}
const result = computed(()=>{
  if (!fob.value.trim() || !materials.value.trim()) return ''
  const price = minor(fob.value), cost = minor(materials.value)
  if (price===null || cost===null || !price) return '离岸价须大于零，材料价值不能为负。请使用数字，最多两位小数。'
  if (cost>price) return '材料价值超过离岸价，请检查币种、计价单位和材料范围。'
  const target = BigInt(rule.value.threshold_percent)
  const numerator = (price-cost)*100n
  const scaled = numerator*100n/price
  const display = numerator*100n%price
    ? '在 '+Number(scaled)/100+'% 与 '+Number(scaled+1n)/100+'% 之间'
    : '为 '+Number(scaled)/100+'%'
  const status = numerator < target*price ? '低于' : numerator === target*price ? '正好达到' : '高于'
  return '区域价值成分 '+display+'，'+status+target+'% 的数值门槛。此结果仅核对比例，不能据此认定享惠。'
})
</script>
<template>
 <div class="origin">
  <p><b>使用非原产材料时，先核对 {{rule.threshold_percent}}% 的区域价值成分门槛。</b>{{rule.condition}}</p>
  <details ref="panel">
   <summary>试算区域价值成分，查看 {{rule.heading}} 规则依据</summary>
   <p>{{rule.scope}}</p>
   <p>{{rule.formula}}</p>
   <div class="scratch">
    <p>请使用同一币种和同一批次。非原产材料价值请向车厂索取，不清楚可留空。金额仅在本页试算，不保存或导出。</p>
    <div class="amounts">
     <label>离岸价（FOB）<input v-model="fob" inputmode="decimal" autocomplete="off" maxlength="23" placeholder="例如 100000"></label>
     <label>非原产材料价值（VNM）<input v-model="materials" inputmode="decimal" autocomplete="off" maxlength="23" placeholder="例如 60000"></label>
    </div>
    <output aria-live="polite">{{result}}</output>
   </div>
   <a v-for="item in rule.sources" :key="item.url" :href="item.url" target="_blank" rel="noopener noreferrer">{{item.title}} ↗</a>
  </details>
 </div>
</template>
<style scoped>
.origin{margin:12px 0;line-height:1.65;font-size:14px}
details{background:#f1f6f8;padding:10px 12px;border-radius:6px}
summary{color:#126080;cursor:pointer;font-weight:600}
.amounts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(190px,100%),1fr));gap:12px}
.amounts input{display:block;width:100%;box-sizing:border-box;border:1px solid #90aab5;border-radius:6px;padding:9px;font:inherit;background:white}
output{display:block;font-weight:600;margin:10px 0}
a{display:inline-block;margin-right:12px;color:#126080;text-decoration:underline}
@media print{.scratch{display:none}}
</style>
