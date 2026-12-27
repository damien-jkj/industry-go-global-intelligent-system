<script setup>
defineProps({steps:{type:Array,required:true}})
</script>
<template>
 <ol class="registration" aria-label="进口整车首次登记准备">
  <li v-for="step in steps" :key="step.stage">
   <strong>{{step.stage}}</strong>
   <span>{{step.who}}</span>
   <div>{{step.action}}</div>
  </li>
 </ol>
</template>
<style scoped>
.registration{padding:0;list-style:none;counter-reset:step;border:1px solid #cddfe2;border-radius:8px;overflow:hidden}
.registration li{position:relative;padding:12px 14px 12px 48px;line-height:1.65;counter-increment:step;break-inside:avoid}
.registration li+li{border-top:1px solid #d8e5e7}
.registration li::before{content:counter(step);position:absolute;left:12px;top:13px;width:24px;text-align:center;line-height:24px;border-radius:50%;color:#115954;background:#dff2ef;font-weight:600}
.registration span{display:inline-block;margin-left:12px;color:#476274;font-size:13px}
.registration div{margin-top:4px;font-size:14px}
</style>
