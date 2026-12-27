<script setup>
import {computed} from 'vue'
const props=defineProps({pages:{type:Array, required:true}})
const types={list:'官网标价',promotion:'特别价',otr:'上路起价'}
const dates={'4 Februari 2025':'2025 年 2 月 4 日','June 2026':'2026 年 6 月'}
const groups=computed(()=>props.pages.flatMap(page=>{
  const models=new Map()
  for(const offer of page.offers){
    if(!models.has(offer.model)) models.set(offer.model,[])
    models.get(offer.model).push(offer)
  }
  return Array.from(models,([model,offers])=>({page,model,offers}))
}))
</script>
<template>
 <section v-if="groups.length" class="retail">
  <h3>同类纯电乘用车 · 零售价参考</h3>
  <p>按品牌官网收录日期展示，未经人工复核。零售价不能代替经销商采购价或进口计税价格。</p>
  <div v-for="{page,model,offers} in groups" :key="page.id+model" class="model">
   <div class="heading"><strong>{{model}}</strong><span>{{page.market}} · {{types[page.price_type]}}</span></div>
   <table :aria-label="model+'公开价格'">
    <thead><tr><th scope="col">配置</th><th scope="col">每辆（{{page.currency==='THB'?'泰铢':'印尼盾'}}）</th><th scope="col">官网报价日期</th></tr></thead>
    <tbody><tr v-for="r in offers" :key="r.trim">
     <th scope="row">{{r.trim}}</th><td>{{r.amount.toLocaleString('en-US')}}</td><td>{{dates[r.price_date] || r.price_date || '未标明'}}</td>
    </tr></tbody>
   </table>
   <p>{{page.condition}}</p>
   <p v-if="offers[0].warranty">{{offers[0].warranty}} <a :href="offers[0].warranty_url" target="_blank" rel="noopener noreferrer">质保说明 ↗</a></p>
   <small>收录于 {{page.observed_on}} · <a :href="page.url" target="_blank" rel="noopener noreferrer">{{page.publisher}} · v{{page.version}} ↗</a></small>
  </div>
 </section>
</template>
<style scoped>
.retail{margin:24px 0 0;color:#264658;min-width:0}
.retail h3{font-size:16px;margin:0 0 6px}
.retail p,.retail small{font-size:13px;color:#526a7a;line-height:1.65;margin:4px 0}
.model{margin-top:16px}
.heading{display:flex;align-items:baseline;justify-content:space-between;gap:6px;flex-wrap:wrap}
.heading span{color:#076984;font-size:13px}
.retail table{width:100%;min-width:0;table-layout:fixed;border-collapse:collapse;margin:7px 0;font-size:14px}
.retail th,.retail td{border:1px solid #d5e2e8;padding:8px 10px;text-align:left;white-space:normal;overflow-wrap:anywhere}
.retail thead th{background:#eef5f8;font-weight:600}
.retail tbody th{font-weight:400}
.retail :is(th,td):nth-child(2){text-align:right;font-variant-numeric:tabular-nums;font-weight:600}
.retail a{color:#086885}
@media(max-width:600px){.retail th,.retail td{padding:6px 4px;font-size:12px}}
</style>
