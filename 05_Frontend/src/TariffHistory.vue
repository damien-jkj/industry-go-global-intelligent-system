<script setup>
defineProps({entry:{type:Object,required:true}})
</script>
<template>
 <section class="tariff-history" aria-label="历史税表对照">
  <h3>{{entry.country}} · 2022 年进口关税表对照</h3>
  <p>仅供核对候选税目 · 待人工复核。下表为 {{entry.since}} 起实施的原表数值，不能直接用于本次报价。</p>
  <div class="table-wrap">
   <table>
    <thead><tr><th scope="col">候选税目</th><th scope="col">车型范围</th><th scope="col">一般税表</th><th scope="col">中国—东盟协定</th></tr></thead>
    <tbody><tr v-for="row in entry.codes" :key="row.code">
     <th scope="row">{{row.code}}</th><td>{{row.description}}</td>
     <td>{{entry.ordinary.percent}}%</td><td>{{entry.acfta.percent}}%</td>
    </tr></tbody>
   </table>
  </div>
  <p>{{entry.interpretation}}</p>
  <p><b>本批材料</b>　{{entry.origin_hint}}</p>
  <p class="note">{{entry.change_notice}} <a v-if="entry.revision_url" :href="entry.revision_url" target="_blank" rel="noopener">查看修订记录 ↗</a></p>
  <div class="sources">
   <a :href="entry.ordinary.url" target="_blank" rel="noopener">{{entry.ordinary.title}} ↗</a>
   <span v-if="entry.acfta.archived">{{entry.acfta.title}}（存档）</span>
   <a v-else :href="entry.acfta.url" target="_blank" rel="noopener">{{entry.acfta.title}} ↗</a>
  </div>
 </section>
</template>
<style scoped>
.tariff-history{margin:18px 0;padding:16px;border:1px solid #cbdde4;border-radius:12px;background:#fff;break-inside:avoid}
.tariff-history h3{font-size:17px;margin:0 0 8px}
.tariff-history p{line-height:1.65;margin:8px 0}
.table-wrap{overflow:auto}
.tariff-history table{width:100%;min-width:510px;border-collapse:collapse;font-size:14px}
.tariff-history th,.tariff-history td{padding:10px;border:1px solid #cbdde4;text-align:left}
.tariff-history thead{background:#eef5f8}
.tariff-history tbody th,.tariff-history td:nth-last-child(-n+2){white-space:nowrap;font-variant-numeric:tabular-nums}
.tariff-history td:nth-last-child(-n+2){font-weight:600;text-align:center}
.sources,.note{color:#506773;font-size:13px}
.sources{display:flex;gap:6px 18px;flex-wrap:wrap}
.tariff-history a{color:#126080;text-decoration:underline}
@media print{.tariff-history table{min-width:0}.table-wrap{overflow:visible}}
</style>
