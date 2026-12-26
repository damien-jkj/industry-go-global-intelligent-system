<script setup>
import {computed,ref,watch,onMounted,onBeforeUnmount} from 'vue'
import * as echarts from 'echarts/core'
import {BarChart,LineChart} from 'echarts/charts'
import {TooltipComponent,GridComponent,LegendComponent} from 'echarts/components'
import {SVGRenderer} from 'echarts/renderers'
import snapshot from './registrationMarket.json'
import {summarize,compare} from './registrations.js'
echarts.use([BarChart,LineChart,TooltipComponent,GridComponent,LegendComponent,SVGRenderer])
const market=ref('MYS'), year=ref(Object.keys(snapshot.MYS).sort().at(-1).slice(0,4)), brand=ref(''), chart=ref(null)
const my=computed(()=>market.value==='MYS')
const series=computed(()=>snapshot[market.value])
const years=computed(()=>[...new Set(Object.keys(series.value).map(x=>x.slice(0,4)))].sort().reverse())
const report=computed(()=>compare(series.value,year.value))
const months=computed(()=>report.value.keys.length)
const period=computed(()=>year.value+(my.value&&months.value<12?' 年 1–'+months.value+' 月':' 全年'))
const fmt=n=>n==null?'—':n.toLocaleString('zh-CN')
const pct=n=>n==null?'—':n.toFixed(2)+'%'
const models=computed(()=>report.value.models.filter(x=>!brand.value||x.brand===brand.value))
const latest=computed(()=>Object.keys(series.value).sort().at(-1))
const next=computed(()=>new Date(Date.UTC(+latest.value.slice(0,4),+latest.value.slice(5),1)).toISOString().slice(0,7))
const lead=computed(()=>{
  const {ranking,prev,growth,hhi,driver}=report.value
  if(!ranking.length)return '该期没有纯电注册记录。'
  const top=ranking[0]
  let s=top.brand+' 以 '+fmt(top.n)+' 辆居首，占纯电注册量的 '+pct(top.share)+'。'
  if(growth!=null)s+='市场注册量同比'+(growth>=0?'增长':'下降')+pct(Math.abs(growth))+'。'
  if(driver){
    const rest=report.value.ev-prev.ev-driver.delta
    s+=driver.brand+' 增量最大，同比增加 '+fmt(driver.delta)+' 辆，其他品牌合计'+(rest===0?'持平':(rest>0?'增加 ':'减少 ')+fmt(Math.abs(rest))+' 辆')+'。'
  }
  if(prev?.hhi!=null){
    const delta=hhi-prev.hhi
    s+='品牌集中度（HHI）同比'+(delta===0?'持平':(delta>0?'上升':'下降')+Math.abs(delta)+' 点')+'。'
  }
  return s
})
function selectMarket(code){
  market.value=code
  year.value=years.value[0]
  brand.value=''
}
function exportCsv(){
  const quote=s=>'"'+String(s).replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"'
  const rows=[['市场','期间','品牌','车型','纯电注册量','占全部纯电注册量(%)']]
  for(const {brand:b,model,n} of models.value)rows.push([market.value,period.value,b,model,n,(100*n/report.value.ev).toFixed(4)])
  const url=URL.createObjectURL(new Blob(['\ufeff'+rows.map(row=>row.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}))
  const a=document.createElement('a')
  a.href=url
  a.download=market.value+'-'+year.value+'-BEV.csv'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}
let plot,observer
function draw(){
  if(!plot)return
  const keys=my.value?report.value.keys:Object.keys(series.value).sort().filter(k=>k<=year.value)
  const value=k=>series.value[k]?summarize([series.value[k]]).ev:null
  const lines=[{name:my.value?year.value+' 年':'纯电注册量',type:'bar',barMaxWidth:34,itemStyle:{borderRadius:[4,4,0,0]},data:keys.map(value)}]
  if(my.value&&report.value.prev)lines.push({name:(+year.value-1)+' 年',type:'line',data:keys.map(k=>value((+year.value-1)+k.slice(4)))})
  plot.setOption({animation:false,color:['#087d83','#d58833'],tooltip:{trigger:'axis'},legend:{right:0},grid:{left:6,right:14,bottom:4,top:46,containLabel:true},xAxis:{type:'category',data:keys.map(k=>my.value?+k.slice(5)+'月':k)},yAxis:{type:'value',minInterval:1},series:lines},true)
}
onMounted(()=>{plot=echarts.init(chart.value,null,{renderer:'svg'});draw();observer=new ResizeObserver(()=>plot.resize());observer.observe(chart.value)})
watch([market,year],()=>{brand.value='';draw()})
onBeforeUnmount(()=>{observer?.disconnect();plot?.dispose()})
</script>

<template>
<section class="reg">
  <header><div><small>市场深度研究 / 纯电汽车</small><h1>市场需求与品牌竞争</h1></div>
    <div class="controls"><select aria-label="市场" :value="market" @change="selectMarket($event.target.value)"><option value="MYS">马来西亚 · JPJ</option><option value="GBR">英国 · DfT</option></select>
    <select aria-label="统计年度" v-model="year"><option v-for="y in years" :key="y">{{y}}</option></select></div>
  </header>
  <p class="insight"><b>{{period}}</b>　{{lead}}</p>
  <div class="metrics">
    <div><small>纯电注册量 · 辆</small><strong>{{fmt(report.ev)}}</strong><small>同比 {{pct(report.growth)}}</small></div>
    <div><small>纯电注册占比</small><strong>{{pct(report.penetration)}}</strong><small>全部动力 {{fmt(report.total)}} 辆</small></div>
    <div><small>前三品牌份额 · CR3</small><strong>{{pct(report.cr3)}}</strong><small>前五品牌 {{pct(report.cr5)}}</small></div>
    <div><small>品牌集中度 · HHI</small><strong>{{fmt(report.hhi)}}</strong><small>上年同期 {{fmt(report.prev?.hhi)}}</small></div>
  </div>
  <article><h2>{{my?'月度注册对比':'历年首次注册趋势'}} <small>辆</small></h2><div ref="chart" class="plot"></div></article>
  <div class="lists">
    <article><h2>品牌份额 <small>选择品牌查看车型</small></h2>
      <div class="scroll"><button v-for="r in report.ranking" :key="r.brand" :aria-pressed="brand===r.brand" @click="brand=brand===r.brand?'':r.brand">
        <span>{{r.brand}}</span><span class="bar"><i :style="{width:r.share+'%'}"></i></span><span>{{fmt(r.n)}}</span><b>{{pct(r.share)}}</b>
      </button><p v-if="!report.ev">暂无纯电品牌记录</p></div>
    </article>
    <article><header><h2>{{brand||'全部品牌'}} · 车型</h2><div><button v-if="brand" @click="brand=''">全部</button><button :disabled="!models.length" @click="exportCsv">导出 CSV</button></div></header>
      <div class="scroll"><table><thead><tr><th>品牌 / 车型</th><th>注册量</th><th>市场份额</th></tr></thead>
      <tbody><tr v-for="r in models" :key="JSON.stringify([r.brand,r.model])"><td>{{r.model.startsWith(r.brand)?r.model:r.brand+' '+r.model}}</td><td>{{fmt(r.n)}}</td><td>{{pct(r.n/report.ev*100)}}</td></tr></tbody></table></div>
    </article>
  </div>
  <article v-if="my&&year===years[0]&&snapshot.forecast">
    <h2>{{next}} 注册量基线预测 · {{fmt(snapshot.forecast.value)}} 辆</h2>
    <p>使用截至 {{latest}} 的数据，按最近 12 个月逐月回测，选择 WAPE 最低的「{{snapshot.forecast.model}}」。预测值不计入实际注册量。</p>
    <small v-for="(v,k) in snapshot.forecast.wape" :key="k">{{k}} {{pct(v)}}　</small>
  </article>
  <footer>
    <p v-if="my"><a href="https://data.gov.my/data-catalogue/registration_transactions_car" target="_blank" rel="noopener">马来西亚 JPJ · CC BY 4.0 ↗</a>　按注册月汇总，纯电取 electric，已核对同源月度总表。覆盖至 {{latest}}。</p>
    <p v-else><a :href="snapshot.ukFile">英国 DfT · VEH0270 原始表 ↗</a>　按 Cars 首次注册统计，纯电取 BATTERY ELECTRIC，车型按 GenModel 合并。覆盖至 {{latest}} 年。</p>
    <p>注册量不等同于销量或进口量。同比仅比较相同月份。HHI 为全部品牌百分比份额的平方和，越高表示越集中。品牌按原始登记名称区分，不合并母公司。两国统计范围不同。</p>
  </footer>
</section>
</template>
<style scoped>
.reg{color:#193443;font-variant-numeric:tabular-nums}
header,.controls{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
h1{font-size:clamp(24px,3vw,34px);margin:6px 0}h2{font-size:17px;margin:0 0 12px}small,footer{color:#566e7c;font-weight:400;font-size:13px}
select,article,.metrics>div{background:white;border:1px solid #dce5e9;border-radius:16px;padding:20px;min-width:0}
select{padding:10px 14px;border-radius:10px;font-size:15px}
.insight{background:#e6f5f3;color:#165759;padding:16px 20px;border-radius:12px;line-height:1.8}
.metrics,.lists{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}
.lists{grid-template-columns:1fr 1fr}article{margin-top:16px}
strong{display:block;font-size:clamp(22px,2vw,30px);margin:8px 0}
.plot{height:280px}.scroll{max-height:338px;overflow:auto}
button,a{background:none;border:none;color:#086975;cursor:pointer;font-size:14px}
.scroll button{display:grid;width:100%;grid-template-columns:1.3fr 1fr 65px 70px;align-items:center;text-align:right;padding:12px 4px;border-bottom:1px solid #edf1f3;color:inherit}
.scroll button:hover,button[aria-pressed=true]{background:#eaf6f5}
.bar,i{display:block;height:7px;border-radius:8px;background:#edf3f5}i{background:#0c8587}
table{width:100%;border-collapse:collapse;font-size:14px;text-align:right}th,td{padding:11px 4px;border-bottom:1px solid #edf1f3}
th{position:sticky;top:0;background:white}td:first-child,th:first-child,button span:first-child{text-align:left;overflow-wrap:anywhere}
footer,p{line-height:1.75}footer{margin-top:18px}
@media(max-width:1100px){.metrics{grid-template-columns:1fr 1fr}.lists{grid-template-columns:1fr}}
@media(max-width:600px){.metrics>div,article{padding:12px}.bar{display:none}.scroll button{grid-template-columns:1fr 62px 68px}}
</style>
