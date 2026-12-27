<script setup>
import {computed} from 'vue'
const props=defineProps({record:{type:Object,required:true},feed:Boolean})
const watch=computed(()=>props.record.watch)
const last=computed(()=>watch.value.latest)
function date(t){
 return t?new Date(t*1000).toLocaleString('zh-CN',{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}):'暂无记录'
}
const reason=computed(()=>{
 const job=last.value
 if(!job || !['failed','partial','no_links'].includes(job.status))return ''
 if(!props.feed)return job.message||'请打开原文核对后重试'
 try{return JSON.parse(job.message).notes?.[0]||'请查看任务记录'}catch{return job.message||'请查看任务记录'}
})
</script>
<template>
 <div class="read-history" :class="{compact:feed}">
  <div><span>最近尝试</span><b>{{date(last?.started || watch.last_checked)}}</b></div>
  <div><span>{{feed?'最近完整采集':'最近读取成功'}}</span><b>{{date(watch.last_success)}}</b></div>
  <div v-if="!feed || watch.enabled"><span>下次计划</span><b>{{!watch.enabled?'未启用':watch.next_due?date(watch.next_due):'等待调度'}}</b></div>
  <strong v-if="reason">{{last.status==='partial'?'部分未读取':last.status==='no_links'?'未找到链接':'读取失败'}} · {{reason}}</strong>
  <strong v-else-if="last?.status==='running'">正在读取</strong>
 </div>
</template>
<style scoped>
.read-history{display:flex;flex-wrap:wrap;gap:10px 28px;color:#486574;background:#f5fafb;padding:13px 16px;border-left:3px solid #036783;margin:12px 0;font:13px/1.55 'PingFang SC',sans-serif}
.read-history.compact{background:none;border:0;border-top:1px solid #e6eff3;margin:7px 0 0;padding:8px 0 0;gap:5px 14px;font-size:12px}
.read-history b{display:block;color:#14384b;font-weight:500;font-variant-numeric:tabular-nums}
.read-history strong{width:100%;color:#904400;font-weight:500;overflow-wrap:anywhere}
</style>
