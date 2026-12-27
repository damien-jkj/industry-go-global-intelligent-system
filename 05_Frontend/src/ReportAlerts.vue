<script setup>
import {ref,onMounted} from 'vue'
import {api} from './api'
const props=defineProps({path:String})
const data=ref(null),failed=ref(false)
onMounted(async()=>{
  try{data.value=(await api.get('/reports/'+props.path+'/source-changes')).data}
  catch{failed.value=true}
})
</script>
<template>
 <aside v-if="failed||data?.changes?.length||data?.alerts?.length" class="report-alert" role="status">
  <span v-if="failed">暂时无法检查政策来源变动，已保存的报告仍可查阅。</span>
  <template v-else>
   <strong>报告依据需复查 · 原版内容已保留</strong>
   <div v-for="r in data.changes" :key="r.source_id">{{r.source_id}} · v{{r.before}} → {{r.after?'v'+r.after:'来源已移除'}}</div>
   <div v-for="a in data.alerts" :key="a.title+a.code">{{a.code}} · {{a.title}} 的最新采集值与本版税表不同。</div>
   请先核对原文和适用月份，待资料发布后再生成新版。
  </template>
 </aside>
</template>
<style scoped>
.report-alert{margin:12px 0;padding:12px 16px;border-left:4px solid #af651b;color:#68400e;background:#fff5e6;overflow-wrap:anywhere;line-height:1.6}
@media print{.report-alert{display:none}}
</style>
