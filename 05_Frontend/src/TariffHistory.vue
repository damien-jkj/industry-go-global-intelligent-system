<script setup>
import RateVerification from './RateVerification.vue'
import OriginEstimate from './OriginEstimate.vue'
defineProps({hideVerification:Boolean,entry:{type:Object,required:true}})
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
  <RateVerification v-if="entry.verification&&!hideVerification" :guide="entry.verification"/>
  <p v-if="entry.project_window" class="window"><b>投资项目优惠</b>　{{entry.project_window}}</p>
  <p><b>本批材料</b>　{{entry.origin_hint}}</p>
  <p v-if="entry.filing">{{entry.filing.action}}</p>
  <details v-if="entry.filing" class="filing">
   <summary>{{entry.country}}进口方如何申报协定优惠？</summary>
   <p>{{entry.filing.detail}}</p>
   <div v-if="entry.filing.deadlines" class="table-wrap">
    <table>
     <caption>原产证明提交时限 · 按主管海关服务时间选择对应列</caption>
     <thead><tr><th scope="col">适用情形</th><th scope="col">计时依据</th><th scope="col">全天候海关（24/7）</th><th scope="col">其他海关</th></tr></thead>
     <tbody><tr v-for="r in entry.filing.deadlines" :key="r.route">
      <th scope="row">{{r.route}}</th><td>{{r.trigger}}后</td><td>{{r.days}} 日内</td><td>{{r.days}} 个工作日内</td>
     </tr></tbody>
    </table>
   </div>
   <p class="note">依据自 {{entry.filing.since}} 实施的规定整理。申报前请向主管海关确认当前程序。</p>
   <div class="sources">
    <template v-for="s in entry.filing.sources" :key="s.title">
     <a v-if="s.url" :href="s.url" target="_blank" rel="noopener">{{s.title}} ↗</a>
     <span v-else>{{s.title}}</span>
    </template>
   </div>
  </details>
  <OriginEstimate v-if="entry.origin_rule" :entry="entry"/>
  <details v-if="entry.origin_checks?.length">
   <summary>核对协定原产资格 · 向谁索取哪些材料？</summary>
   <p v-for="row in entry.origin_checks" :key="row.role" v-show="!entry.filing || row.role!=='进口方'"><b>{{row.role}}</b>　{{row.action}}</p>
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
.filing{margin:10px 0}
.filing caption{text-align:left;padding:6px 0}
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
