<script setup>
import {computed,ref,watch} from 'vue'
const props=defineProps({compact:Boolean,brief:{type:Object,required:true}})
const amount=ref('')
watch(()=>props.brief,()=>{amount.value=''})
const valid=computed(()=>/^[1-9]\d{0,12}$/.test(amount.value))
const duty=rate=>(Number(amount.value)*rate/100).toLocaleString('zh-CN',{maximumFractionDigits:2})
</script>
<template>
 <section class="vehicle-brief" aria-label="整车报价前核对">
  <h3>{{compact?'关税测算与报价条件':'报价前先核对什么？'}}</h3>
  <p v-if="!compact"><strong>{{brief.decision}}</strong></p>
  <p>{{brief.timing}}</p>
  <div v-if="brief.crosscheck" class="cross">
   {{brief.crosscheck.finding}}
   <a :href="brief.crosscheck.url" target="_blank" rel="noopener noreferrer">{{brief.crosscheck.title}} ↗</a>
  </div>
  <div class="scenario">
   <label>用历史税表试算单车进口关税（选填）
    <input v-model.trim="amount" type="text" inputmode="numeric" maxlength="14" :placeholder="'输入计税价格（'+brief.currency+'）'" autocomplete="off" @keydown.enter.prevent>
   </label>
   <small>按 2022 年原表比较，仅限候选税目 {{brief.candidate_codes.join("、")}}。输入计税价格，不填零售价。金额仅在本页使用，不保存。</small>
   <div aria-live="polite">
    <p v-if="amount && !valid">请填写不超过 13 位的正整数，去掉逗号和货币符号。</p>
    <div v-if="valid" class="totals">
     <span v-for="[title,rate] in [['一般税表',brief.ordinary_percent],['协定假设',brief.treaty_percent],['两者差额',brief.difference_points]]" :key="title">
      {{title}}<b>{{duty(rate)}} {{brief.currency}}</b>
     </span>
    </div>
   </div>
  </div>
  <h4>准入与交付条件</h4>
  <p v-if="!brief.checks.length">该月份没有可展示的整车准入文件，不能据此推定免办。</p>
  <p class="note">整理于 {{brief.checked_on}} · 待人工复核。以下为文件要求节选，尚未确认本车型获准进口。</p>
  <div v-for="row in brief.checks" :key="row.stage" class="step">
   <strong>{{row.stage}}</strong>
   <div>{{row.finding}}<br><b>请核对　</b>{{row.action}}<br>
    <a :href="row.url" target="_blank" rel="noopener noreferrer">{{row.title}} ↗</a>
   </div>
  </div>
 </section>
</template>
<style scoped>
.vehicle-brief{margin:16px 0;line-height:1.6;color:#203946}
.vehicle-brief h3,.vehicle-brief h4{font-size:17px;margin:12px 0 4px}
.vehicle-brief p{margin:6px 0}
.vehicle-brief a{color:#126080;text-decoration:underline;font-size:14px;overflow-wrap:anywhere}
.cross,.step{font-size:14px}
.scenario{padding:12px;background:#eff6f7;border-radius:8px;margin:12px 0}
.scenario label{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-weight:600}
.scenario input{padding:8px;border:1px solid #7599a5;border-radius:6px;max-width:100%;min-width:0;box-sizing:border-box;background:white;color:#203946;font:inherit}
.totals,.step{display:grid;gap:10px;border-top:1px solid #cbdde4;padding:10px 0;break-inside:avoid}
.totals{grid-template-columns:repeat(3,1fr);margin-top:10px;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
.totals b{display:block}
.step{grid-template-columns:7em 1fr}
.note,.scenario small{font-size:13px;color:#48616c}
@media(max-width:650px){.step,.totals{grid-template-columns:1fr;gap:4px}}
@media print{.scenario{display:none}}
</style>
