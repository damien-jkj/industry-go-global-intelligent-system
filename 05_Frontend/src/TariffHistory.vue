<script setup>
import OriginEstimate from './OriginEstimate.vue'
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
  <p v-if="entry.project_window" class="window"><b>投资项目优惠</b>　{{entry.project_window}}</p>
  <p><b>本批材料</b>　{{entry.origin_hint}}</p>
  <OriginEstimate v-if="entry.origin_rule" :entry="entry"/>
  <details v-if="entry.origin_checks?.length">
   <summary>核对协定原产资格 · 向谁索取哪些材料？</summary>
   <p v-for="row in entry.origin_checks" :key="row.role"><b>{{row.role}}</b>　{{row.action}}</p>
   <a v-if="!entry.origin_rule" :href="entry.origin_source" target="_blank" rel="noopener">东盟秘书处 · 原产地规则第 4、5、8、14 条 ↗</a>
  </details>
  <p class="note">{{entry.change_notice}} <a v-if="entry.revision_url" :href="entry.revision_url" target="_blank" rel="noopener">查看修订记录 ↗</a></p>
  <div class="sources">
   <a v-for="source in entry.revisions" :key="source.url" :href="source.url" target="_blank" rel="noopener">{{source.title}} ↗</a>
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
.tariff-history summary{cursor:pointer;color:#126080;font-weight:600}
.tariff-history details,.window{padding:10px 12px;background:#f1f6f8;border-radius:6px;font-size:14px}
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
