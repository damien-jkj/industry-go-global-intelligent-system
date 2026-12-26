<script setup>
import {defineAsyncComponent,ref,onActivated,inject} from 'vue'
const GlobalTrade=defineAsyncComponent(()=>import('./GlobalTrade.vue'))
const RegistrationMarket=defineAsyncComponent(()=>import('./RegistrationMarket.vue'))
const workspace=inject('workspace')
const brands=ref(false)
onActivated(()=>{if(workspace.focus)brands.value=false})
</script>
<template>
 <main class="decision-studio">
  <button v-if="brands" class="back" @click="brands=false">← 返回进口地图</button>
  <KeepAlive>
   <RegistrationMarket v-if="brands"/>
   <GlobalTrade v-else @brands="brands=true"/>
  </KeepAlive>
 </main>
</template>
<style scoped>
.decision-studio{max-width:1440px;margin:auto;padding:clamp(16px,3vw,36px) clamp(14px,3vw,36px) 64px}
.back{background:none;color:#096977;border:none;cursor:pointer;margin-bottom:20px;padding:0;font:inherit}
.decision-studio :deep(.reg header){height:auto;padding:0;border:0}
</style>
