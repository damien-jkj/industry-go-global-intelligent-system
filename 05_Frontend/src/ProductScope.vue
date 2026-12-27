<script setup>
defineProps({info:Object,coverage:Object,country:String})
</script>
<template>
 <details class="product-scope">
  <summary><b>HS 870380</b> · {{info.products['870380'].label}}的乘用车　<span>不含插电混动</span></summary>
  <p>若拟售车型可外接充电且发动机也参与驱动，请另查 {{info.products['870360'].label}} 870360 或 {{info.products['870370'].label}} 870370。不能沿用本页纯电整车的税号和测算。</p>
  <p>{{country}}的 WTO 数据覆盖至　最惠国税则 {{info.coverage.MFN.year}} 年 · 非最惠国税则 {{info.coverage['NON-MFN'].year}} 年。覆盖年份不能证明某辆车适用协定优惠。</p>
  <p v-if="coverage?.latest_year">该国税则通知最近收录到 {{coverage.latest_year}} 年。<template v-if="coverage.target_year&&coverage.target_flag!=='Yes'">未确认 {{coverage.target_year}} 年通知覆盖。</template>{{coverage.stale?'上次成功同步':'同步'}}于 {{coverage.checked}}。</p>
  <a href="https://ttd.wto.org/en/api-docs/ttd-standard" target="_blank" rel="noopener noreferrer">WTO 商品目录与覆盖表 ↗</a> · {{info.version}} · {{info.as_of}}
 </details>
</template>
<style scoped>
.product-scope{font-size:13px;color:#516979}
.product-scope summary{cursor:pointer;color:#17384b;font-size:14px}
.product-scope b,.product-scope a{color:#086885}
.product-scope span{color:#526779}
.product-scope p{margin:9px 0;max-width:76ch}
</style>
