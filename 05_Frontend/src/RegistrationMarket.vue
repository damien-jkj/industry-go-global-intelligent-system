<script setup>
import {computed,ref,watch,onMounted,onBeforeUnmount} from 'vue'
import * as echarts from 'echarts/core'
import {BarChart,LineChart} from 'echarts/charts'
import {TooltipComponent,GridComponent,LegendComponent} from 'echarts/components'
import {SVGRenderer} from 'echarts/renderers'
import {markets,periods,batch} from './brandCoverage'
import recent from './recentBrands.json'
import archive from './registrationHistory.json'
import snapshot from './registrationMarket.json'
import {summarize,compare} from './registrations.js'
echarts.use([BarChart,LineChart,TooltipComponent,GridComponent,LegendComponent,SVGRenderer])
const market=ref('MYS'), year=ref(Object.keys(snapshot.MYS).sort().at(-1).slice(0,4)), brand=ref(''), chart=ref(null)
const my=computed(()=>market.value==='MYS')
const bucket=ref('')
const coverage=computed(()=>markets[market.value]?batch(market.value,bucket.value||periods(market.value)[0]):null)
const current=computed(()=>coverage.value?{...coverage.value,total:null,rows:[]}:recent[market.value])
const unit=computed(()=>current.value?.unit||'注册量')
const brandOnly=computed(()=>market.value==='SGP'||!!coverage.value&&!coverage.value.models.some(r=>r.model))
const showArchive=ref(false)
const historical=computed(()=>archive[market.value])
const series=computed(()=>current.value?{2026:[current.value.total||0,current.value.rows]}:historical.value?.series??snapshot[market.value])
const years=computed(()=>[...new Set(Object.keys(series.value).map(x=>x.slice(0,4)))].sort().reverse())
const report=computed(()=>coverage.value?{...coverage.value,keys:coverage.value.keys,ev:coverage.value.total}:compare(series.value,year.value))
const months=computed(()=>report.value.keys.length)
const period=computed(()=>current.value?.period||year.value+(my.value&&months.value<12?' 年 1–'+months.value+' 月':' 全年'))
const fmt=n=>n==null?'—':n.toLocaleString('zh-CN')
const pct=n=>n==null?'—':n.toFixed(2)+'%'
const models=computed(()=>report.value.models.filter(x=>!brand.value||x.brand===brand.value))
const latest=computed(()=>Object.keys(series.value).sort().at(-1))
const next=computed(()=>new Date(Date.UTC(+latest.value.slice(0,4),+latest.value.slice(5),1)).toISOString().slice(0,7))
const lead=computed(()=>{
  const {ranking,prev,growth,hhi,driver}=report.value
  if(!ranking.length)return '该期没有纯电注册记录。'
  const top=ranking[0]
  if(coverage.value)return coverage.value.name+'已披露记录中，'+top.brand+' 合计 '+fmt(top.n)+' 辆，占该期纯电总量的 '+pct(top.share)+'。'
  let s=top.brand+' 以 '+fmt(top.n)+' 辆居首，占纯电'+unit.value+'的 '+pct(top.share)+'。'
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
  bucket.value=markets[code]?periods(code)[0]:''
  market.value=code
  year.value=years.value[0]
  brand.value=''
}
function exportCsv(){
  const quote=s=>'"'+String(s).replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"'
  const rows=[['市场','期间','品牌','车型','纯电'+unit.value,'占纯电'+unit.value+'(%)','来源','统计说明']]
  for(const {brand:b,model,n} of models.value)rows.push([market.value,period.value,b,model,n,(100*n/report.value.ev).toFixed(4),current.value?.url||market.value,current.value?.note||''])
  const url=URL.createObjectURL(new Blob(['\ufeff'+rows.map(row=>row.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}))
  const a=document.createElement('a')
  a.href=url
  a.download=market.value+'-'+(bucket.value||year.value)+'-BEV.csv'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}
let plot,observer
function draw(){
  if(!plot)return
  if(current.value){
    const top=report.value.ranking.slice(0,6).reverse()
    plot.setOption({animation:false,grid:{left:8,right:72,top:8,bottom:8,containLabel:true},xAxis:{type:'value',show:false},yAxis:{type:'category',data:top.map(r=>r.brand)},series:[{type:'bar',barMaxWidth:18,itemStyle:{color:'#087d83',borderRadius:4},label:{show:true,position:'right',formatter:p=>fmt(p.value)},data:top.map(r=>r.n)}]},true)
    return
  }
  const keys=my.value?report.value.keys:Object.keys(series.value).sort().filter(k=>k<=year.value)
  const value=k=>series.value[k]?summarize([series.value[k]]).ev:null
  const lines=[{name:my.value?year.value+' 年':'纯电注册量',type:'bar',barMaxWidth:34,itemStyle:{borderRadius:[4,4,0,0]},data:keys.map(value)}]
  if(my.value&&report.value.prev)lines.push({name:(+year.value-1)+' 年',type:'line',data:keys.map(k=>value((+year.value-1)+k.slice(4)))})
  plot.setOption({animation:false,color:['#087d83','#d58833'],tooltip:{trigger:'axis'},legend:{right:0},grid:{left:6,right:14,bottom:4,top:46,containLabel:true},xAxis:{type:'category',data:keys.map(k=>my.value?+k.slice(5)+'月':k)},yAxis:{type:'value',minInterval:1},series:lines},true)
}
onMounted(()=>{plot=echarts.init(chart.value,null,{renderer:'svg'});draw();observer=new ResizeObserver(()=>plot.resize());observer.observe(chart.value)})
watch([market,year,bucket],()=>{brand.value='';draw()})
onBeforeUnmount(()=>{observer?.disconnect();plot?.dispose()})
</script>

<template>
<section class="reg">
  <header><div><small>市场深度研究 / 纯电汽车</small><h1>市场需求与品牌竞争</h1></div>
    <div class="controls"><select aria-label="市场" :value="market" @change="selectMarket($event.target.value)"><option value="MYS">马来西亚 · 至 2026-11</option><option value="GBR">英国 · 至 2025</option><option v-for="(entry,code) in recent" :key="code" :value="code">{{entry.name}} · {{entry.period}}</option><optgroup label="多国纯电品牌 · 按来源最新期"><option v-for="(item,code) in markets" :key="code" :value="code">{{item.name}} · {{code==='TH'?'2026-11':periods(code)[0]}}</option></optgroup><optgroup v-if="showArchive" label="欧洲历史档案 · 最晚 2019 年"><option v-for="(item,code) in archive" :key="code" :value="code">{{item.name}} · 历史</option></optgroup></select>
    <select v-if="coverage" aria-label="数据期" v-model="bucket"><template v-if="market!=='TH'"><option value="2026">2026 累计</option><option v-if="periods(market).some(p=>p.startsWith('2025'))" value="2025">2025 累计</option></template><option v-for="p in periods(market)" :key="p" :value="p">{{market==='TH'&&p==='2026'?'2026 年 1–11 月':p}}</option></select>
    <label><input v-model="showArchive" type="checkbox" @change="!showArchive&&historical&&selectMarket('MYS')"> 显示历史档案</label><select v-if="!current" aria-label="统计年度" v-model="year"><option v-for="y in years" :key="y">{{y}}</option></select></div>
  </header>
  <p v-if="current">{{current.note}}</p>
  <p v-if="historical">欧洲历史档案 · {{historical.name}} · {{years.at(-1)}}–{{latest}} 年间有记录的年度。2019 年为初步数据，仅作历史比较，不能代表当前份额。</p>
  <p class="insight"><b>{{period}}</b>　{{lead}}</p>
  <div class="metrics">
    <div><small>纯电{{unit}} · 辆</small><strong>{{fmt(report.ev)}}</strong><small v-if="!current">同比 {{pct(report.growth)}}</small></div>
    <div v-if="current && !current.total"><small>纯电品牌数</small><strong>{{report.ranking.length}}</strong><small>{{coverage?'已披露品牌':'加州轻型车'}}</small></div><div v-else><small>纯电注册占比</small><strong>{{pct(report.penetration)}}</strong><small>全部动力 {{fmt(report.total)}} 辆</small></div>
    <template v-if="coverage"><div><small>已识别品牌记录</small><strong>{{fmt(coverage.known)}}</strong><small>辆</small></div><div><small>品牌识别覆盖率</small><strong>{{coverage.pct(coverage.known)}}</strong><small>按纯电总量计算</small></div></template>
    <template v-else><div><small>前三品牌份额 · CR3</small><strong>{{pct(report.cr3)}}</strong><small>前五品牌 {{pct(report.cr5)}}</small></div>
    <div><small>品牌集中度 · HHI</small><strong>{{fmt(report.hhi)}}</strong><small>上年同期 {{fmt(report.prev?.hhi)}}</small></div></template>
  </div>
  <article><h2>{{coverage?'已披露品牌前六 · '+unit:current?'前六品牌'+unit:my?'月度注册对比':'历年首次注册趋势'}} <small>辆</small></h2><div ref="chart" class="plot"></div></article>
  <div class="lists" :style="brandOnly?{gridTemplateColumns:'1fr'}:{}">
    <article><h2>{{coverage?'已披露品牌占比':'品牌份额'}} <button v-if="brandOnly" @click="exportCsv">导出品牌 CSV</button><small v-else>选择品牌查看车型</small></h2>
      <div class="scroll"><button :disabled="brandOnly" v-for="r in report.ranking" :key="r.brand" :aria-pressed="brand===r.brand" @click="brand=brand===r.brand?'':r.brand">
        <span>{{r.brand}}</span><span class="bar"><i :style="{width:r.share+'%'}"></i></span><span>{{fmt(r.n)}}</span><b>{{pct(r.share)}}</b>
      </button><p v-if="!report.ev">暂无纯电品牌记录</p></div>
    </article>
    <article v-if="!brandOnly"><header><h2>{{brand||'全部品牌'}} · 车型</h2><div><button v-if="brand" @click="brand=''">全部</button><button :disabled="!models.length" @click="exportCsv">导出 CSV</button></div></header>
      <div class="scroll"><table><thead><tr><th>品牌 / 车型</th><th>{{unit}}</th><th>占纯电总量</th></tr></thead>
      <tbody><tr v-for="r in models" :key="JSON.stringify([r.brand,r.model])"><td>{{r.model.startsWith(r.brand)?r.model:r.brand+' '+(r.model||'其他未细分车型')}}</td><td>{{fmt(r.n)}}</td><td>{{pct(r.n/report.ev*100)}}</td></tr></tbody></table></div>
    </article>
  </div>
  <article v-if="my&&year===years[0]&&snapshot.forecast">
    <h2>{{next}} 注册量基线预测 · {{fmt(snapshot.forecast.value)}} 辆</h2>
    <p>使用截至 {{latest}} 的数据，按最近 12 个月逐月回测，选择 WAPE 最低的「{{snapshot.forecast.model}}」。预测值不计入实际注册量。</p>
    <small v-for="(v,k) in snapshot.forecast.wape" :key="k">{{k}} {{pct(v)}}　</small>
  </article>
  <footer>
    <details v-if="coverage" style="overflow-wrap:anywhere"><summary>查看各期来源</summary><p v-for="line in coverage.refs" :key="line">{{line}}</p></details>
    <p v-if="current"><a :href="current.url" target="_blank" rel="noopener">{{current.source}} 来源 ↗</a>　{{current.period}}</p>
    <p v-else-if="my"><a href="https://data.gov.my/data-catalogue/registration_transactions_car" target="_blank" rel="noopener">马来西亚 JPJ · CC BY 4.0 ↗</a>　按注册月汇总，纯电取 electric，已核对同源月度总表。覆盖至 {{latest}}。</p>
    <p v-else-if="historical"><a href="https://github.com/gpinvestigativ/EEA-CO2-emissions-passenger-cars" target="_blank" rel="noopener">EEA 新车注册历史汇总 · Greenpeace Investigativ ↗</a>　按 Electric 类别统计，合并部分品牌别名。车型沿用登记名称，未标明品牌合并统计，可能影响集中度。</p>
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
