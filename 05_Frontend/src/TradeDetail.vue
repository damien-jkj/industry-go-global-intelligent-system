<script setup>
import {watch,ref,computed} from 'vue'
import {api} from './api'
import {money,percent} from './trade'
const props=defineProps({code:String,year:Number})
const d=ref(null),error=ref(false)
watch(()=>[props.code,props.year],async ([code,year],_,cleanup)=>{
 const controller=new AbortController()
 cleanup(()=>controller.abort())
 error.value=false;d.value=null
 try{
   const result=await api.get('/decision/trade/'+code+'/'+year,{signal:controller.signal})
   if(!controller.signal.aborted)d.value=result.data
 }catch{if(!controller.signal.aborted)error.value=true}
},{immediate:true})
const peak=computed(()=>Math.max(1,...Object.values(d.value?.heat||{}).flat().filter(Number.isFinite)))
const max=computed(()=>Math.max(...d.value.months,1))
const qty=(q,flag)=>q?q.toLocaleString('en-US')+' 辆':flag==='estimated'?'估算量未采用':'数量不可用'
</script>
<template>
<div class="deep" v-if="d&&d.total">
 <strong>{{d.name}} · {{year}} 年进口明细</strong>
 <details v-if="d.reliability"><summary>数据质量 {{d.reliability.score}} / 100 · 月度覆盖 {{d.reliability.months}} / 12</summary>
 <p v-for="warning in d.reliability.warnings" style="color:#a45220">{{warning}}</p>
 <p><span v-for="(value,k) in d.reliability.parts">{{k}} {{value}} 分　</span></p>
 <p>分项上限依次为 20、15、25、15、15、10 分。月度齐全且合计与全年偏差不超过 5% 才计一致性分。缺项不等于数据错误。</p></details>
 <p v-if="d.latest?.some(Number.isFinite)">2026 年已报月份（不计入年度排名）　<template v-for="(v,i) in d.latest"><span v-if="v!=null">{{i+1}} 月 {{money(v)}}　</span></template></p>
 <p>全球来源 {{qty(d.qty,d.quality)}}　单车均值 {{money(d.unitValue)}}　 /　 中国来源 {{qty(d.cnqty,d.cnquality)}}　单车均值 {{money(d.cnUnitValue)}}</p>
 <div v-if="d.months.some(n=>n!=null)" class="months"><div v-for="(n,i) in d.months" :key="i" :title="money(n)">
 <small>{{n==null?'—':(n/1e6).toFixed(2)}}</small><i :style="{height:(n||0)/max*80+'px'}"></i>{{i+1}} 月</div></div>
 <p v-if="d.months.some(n=>n!=null)">月度进口额 · 百万美元　{{d.deviation==null?'缺报月显示为 —，不外推全年':'月度合计与全年差异 '+percent(d.deviation*100)}}</p>
 <p v-if="d.hhi!=null">来源 HHI {{d.hhi}} · 前三占比 {{percent(d.cr3)}}　<span v-for="p in d.partners" :key="p.name">{{p.name}} {{percent(p.share)}}　</span></p>
 <p v-else>未取得可与年总额核对的完整来源分布，暂不计算集中度。</p>
 <details v-if="Object.keys(d.heat||{}).length"><summary>月度进口热力图 · 从一月至十二月，颜色越深金额越高</summary>
  <div v-for="(months,y) in d.heat" :key="y" class="heat"><span>{{y}}</span><span v-for="(n,i) in months" :key="i" :title="y+' 年 '+(i+1)+' 月 · '+money(n)" :style="{background:n==null?'#eff2f4':'rgba(6,117,120,'+(.12+.88*n/peak)+')',color:n>peak*.6?'white':'#163947'}">{{n==null?'—':i+1}}</span></div>
 </details>
 <p v-if="d.forecast">2026 年 1 月历史预测 {{money(d.forecast.forecast)}} · {{d.forecast.model}}。2025 年上半年选模，下半年滚动检验 WAPE {{d.forecast.wape}}%，上月值基线 {{d.forecast.baseline}}%。仅作回测参考。</p>
 <small>仅采用单位为件、非估算且数量为正整数的记录。均值按进口金额除以数量计算，不代表零售价格。</small>
</div>
<p v-if="error">明细服务暂不可用，年度快照仍可查询。</p>
</template>
<style scoped>
.deep{background:white;padding:20px;border:1px solid #deeaed;border-radius:16px;margin-top:14px;line-height:1.6}.months{display:flex;gap:10px;overflow:auto;align-items:flex-end}.months div{flex:1;text-align:center;min-width:58px;font-size:12px}.months i{display:block;margin:6px auto;border-radius:5px 5px 0 0;background:#178584;width:60%}p,small{color:#526e7c}
.heat{display:grid;grid-template-columns:38px repeat(12,minmax(0,1fr));gap:2px;font-size:11px;margin:5px 0;text-align:center;line-height:26px}.deep summary{cursor:pointer}</style>
