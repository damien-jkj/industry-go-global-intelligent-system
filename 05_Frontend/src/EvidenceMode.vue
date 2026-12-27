<script setup>
import {modeNames} from './reviewLabels'
defineProps({modelValue:String, disabled:Boolean})
defineEmits(['update:modelValue'])
</script>
<template>
  <div class="evidence-mode">
    <label>资料范围
      <select :disabled="disabled" :value="modelValue" @change="$emit('update:modelValue',$event.target.value)">
        <option v-for="(name,key) in modeNames" :value="key" :key="key">{{name}}</option>
      </select>
    </label>
    <small v-if="modelValue==='standard'">含人工复核资料、规则校验的年度统计及 AI 审核通过的学术摘要</small>
    <small v-else-if="modelValue==='strict'">仅使用已人工复核资料，可能没有结果</small>
    <small v-else class="warning">包含未经核验的资料，仅供探索</small>
  </div>
</template>
<style scoped>
.evidence-mode{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;color:#456078;font-size:13px}
.evidence-mode select{margin-left:6px;border:1px solid #ccd7de;border-radius:7px;padding:7px;color:#21455a;background:white}
.evidence-mode small{font-size:12px;line-height:1.5}
.warning{color:#914500}
</style>
