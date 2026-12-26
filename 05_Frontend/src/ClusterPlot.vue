<script setup>
import {computed,inject} from 'vue'
import {money,percent} from './trade'
const props=defineProps({report:Object}),w=inject('workspace')
const points=computed(()=>{
 const rows=props.report.cloud
 const axis=fn=>{
  const values=rows.map(fn),lo=Math.min(...values),span=Math.max(...values)-lo
  return row=>span?(fn(row)-lo)/span:0.5
 }
 const x=axis(r=>Math.log(r.total))
 // Use tie-aware percentile ranks so extreme growth cannot squash the other markets.
 const growth=rows.map(r=>r.cagr).sort((a,b)=>a-b)
 const y=r=>growth.length<2?0.5:(growth.indexOf(r.cagr)+growth.lastIndexOf(r.cagr))/(2*(growth.length-1))
 return rows.map(r=>({...r,x:3+x(r)*94,y:96-y(r)*92}))
})
const mid=k=>{const a=points.value.map(r=>r[k]).sort((x,y)=>x-y);return (a[Math.floor(a.length/2)]+a[Math.floor((a.length-1)/2)])/2}
const colors=['#107778','#c37a24','#745bab','#3477b3']
</script>
<template>
<div class="market-scatter">
 <div><b>规模与增长</b>　<small>虚线为样本中位数，颜色表示 K-Means 分组。点击圆点查看市场。</small></div>
 <div class="axis-label">↑ 三年复合增速（样本百分位）</div>
 <div class="plot">
  <i :style="{left:mid('x')+'%'}"></i><em :style="{top:mid('y')+'%'}"></em>
  <button v-for="r in points" :key="r.code" :style="{left:r.x+'%',top:r.y+'%',background:colors[r.group-1]}" :title="r.name+' · '+money(r.total)+' · '+percent(r.cagr*100)" :aria-label="r.name" @click="w.inspect(r.code,report.plan.year)"></button>
 </div>
 <div class="axis-label right">进口额（对数刻度） →</div>
 <div class="cluster-key">
 <span v-for="g in [...new Set(points.map(r=>r.group))].sort()" :key="g" :style="{color:colors[g-1]}">● {{g}}　{{points.find(r=>r.group===g).segment}}　</span>
 </div>
</div>
</template>
<style scoped>
.market-scatter{display:grid;grid-template-columns:minmax(0,1fr);gap:10px;margin:24px 0 0;font-size:13px;line-height:1.6}
.market-scatter b{font-size:17px}
.market-scatter small,.axis-label{color:#55717e;font-size:12px}
.axis-label.right{text-align:right}
.cluster-key{display:flex;flex-wrap:wrap;gap:6px 22px}
.plot{height:clamp(260px,26vw,380px);isolation:isolate;position:relative;background:#f3f8fa;border-radius:10px}
.plot button{position:absolute;transform:translate(-50%,-50%);width:13px;height:13px;border:1px solid white;border-radius:50%;padding:0;cursor:pointer}.plot button:hover{scale:1.5;z-index:1}
i,em{position:absolute;inset:0;pointer-events:none;border-left:1px dashed #89a5b4;height:100%}em{width:100%;height:0;border-top:1px dashed #89a5b4}
</style>
