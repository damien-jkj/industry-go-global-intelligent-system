<script setup>
defineProps({page:{type:Object,required:true}})
function safeUrl(url){
  try{const u=new URL(url);return ['http:','https:'].includes(u.protocol)?u.href:undefined}
  catch{return undefined}
}
</script>

<template>
  <section class="retail-answer">
    <h3>{{page.market}} · {{page.price_basis}}</h3>
    <div class="retail-scroll" role="region" :aria-label="page.publisher+' 车型报价'" tabindex="0">
      <table>
        <thead><tr><th>车型与版本</th><th>每辆价格（{{page.currency}}）</th><th>标价日期</th></tr></thead>
        <tbody><tr v-for="offer in page.offers" :key="offer.model+offer.trim">
          <th scope="row">{{offer.model}}<small>{{offer.trim}}</small></th>
          <td><strong>{{offer.amount.toLocaleString('zh-CN')}}</strong></td>
          <td>{{offer.price_date || '未注明'}}</td>
        </tr></tbody>
      </table>
    </div>
    <p>{{page.condition}}</p>
    <a :href="safeUrl(page.url)" target="_blank" rel="noopener noreferrer">{{page.publisher}} ↗</a>
    <small>采集于 {{page.period}}</small>
  </section>
</template>

<style scoped>
.retail-answer{margin:0 0 19px;color:#28414e;font-size:13px}
.retail-answer h3{font-size:15px;margin:0 0 9px}
.retail-scroll{overflow:auto}
.retail-answer table{border-collapse:collapse;width:100%;line-height:1.55}
.retail-answer th,.retail-answer td{padding:9px 12px;border:1px solid #dce7ec;text-align:left;font-weight:400}
.retail-answer thead th{background:#eff6fa;font-weight:600}
.retail-answer td:nth-child(2){font-variant-numeric:tabular-nums;text-align:right}
.retail-answer tbody tr:nth-child(even){background:#f9fbfc}
.retail-answer p{margin:8px 0;font-size:13px;line-height:1.6}
.retail-answer small{color:#5c7481;font-size:12px}
.retail-answer th small{display:block}
.retail-answer a{color:#106486;margin-right:12px}
</style>
