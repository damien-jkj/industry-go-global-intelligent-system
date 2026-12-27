<script setup>
import {inject,onActivated,onMounted,ref,computed,watch} from 'vue'
import db from './tradeSnapshot.json'
import TradeDetail from './TradeDetail.vue'
import {backendMode} from './api'
import {rows,rank,years,measure,insight,money,percent,baseline,signal} from './trade'
defineEmits(['brands'])
const w=inject('workspace')
const analysis=ref('横向')
const direction=ref('')
function restore(){
 if(!w.focus)return
 const {code,year:y}=w.focus
 analysis.value='横向'
 region.value='';search.value='';floor.value=0;direction.value='';year.value=y;selected.value=code
 w.focus=null
}
onMounted(restore);onActivated(restore)
const year=ref(2025),region=ref(''),metric=ref('total'),search=ref(''),floor=ref(0),page=ref(0)
const selected=ref('GBR'),basket=ref(['GBR','DEU','THA']),hover=ref(null)
const labels={total:'进口总额',delta:'进口额增量',growth:'同比增速',cagr:'三年复合增速',cn:'中国来源金额',share:'中国来源占比',change:'占比变化'}
const fmt=(key,n)=>n==null?'—':key==='change'?n.toFixed(2)+' 个百分点':['growth','share','cagr'].includes(key)?percent(n):money(n)
const list=computed(()=>rows(w.data?.markets||db.markets,year.value))
const areas=[...new Set(list.value.map(r=>r.region))]
const scope=computed(()=>list.value.filter(r=>(!direction.value||signal(r)===direction.value)&&(!region.value||r.region===region.value)&&(!floor.value||r.total>=floor.value)&&(!search.value||[r.name,r.code].join(' ').toLowerCase().includes(search.value.trim().toLowerCase()))))
const forecast=computed(()=>current.value&&baseline(current.value.series,year.value))
const sorted=computed(()=>rank(scope.value,metric.value))
const missing=computed(()=>scope.value.filter(r=>r[metric.value]==null))
const entries=computed(()=>[...sorted.value,...missing.value].slice(page.value*10,page.value*10+10))
const current=computed(()=>list.value.find(r=>r.code===selected.value))
const picks=computed(()=>basket.value.map(c=>list.value.find(r=>r.code===c)))
const timeline=computed(()=>years.filter(y=>y<=year.value))
const trend=computed(()=>picks.value.map(r=>timeline.value.map(y=>measure(r.series,y)[metric.value])))
const bounds=computed(()=>{const a=trend.value.flat().filter(v=>v!=null);return [Math.min(0,...a),Math.max(0,...a)]})
const colors=['#087c80','#dd842e','#655ab2','#ba4b68','#4378b2']
const tx=i=>115+i*580/Math.max(1,timeline.value.length-1)
const ty=n=>170-145*(n-bounds.value[0])/(bounds.value[1]-bounds.value[0]||1)
function toggle(c){basket.value=basket.value.includes(c)?basket.value.filter(x=>x!==c):[...basket.value,c].slice(0,5)}
watch([region,year,metric,search,floor,direction],()=>{page.value=0;hover.value=null;if(!scope.value.includes(current.value)&&scope.value.length)selected.value=(sorted.value[0]||scope.value[0]).code})
function csv(){
 const fields=Object.keys(labels)
 const table=[['统计年','市场','ISO',...Object.values(labels),'来源'],...[...sorted.value,...missing.value].map(r=>[year.value,r.name,r.code,...fields.map(k=>r[k]??''),'UN Comtrade HS870380 USD / % / pp'])]
 const url=URL.createObjectURL(new Blob(['\ufeff'+table.map(row=>row.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(',')).join('\r\n')],{type:'text/csv'}))
 const el=document.createElement('a');el.href=url;el.download='HS870380-'+year.value+'.csv';el.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
</script>
<template>
<section class="trade">
 <header><div><small>UN COMTRADE　 /　 HS 870380</small><h1>全球市场洞察</h1></div><div class="tools"><button @click="$emit('brands')">全球品牌与车型</button><button @click="csv">导出筛选结果 ↓</button></div></header>
 <nav class="analysis-switch" aria-label="分析视角"><button v-for="mode in ['横向','纵向']" :key="mode" :aria-pressed="analysis===mode" @click="analysis=mode">{{mode==='横向'?'横向 · 市场对比':'纵向 · 历年趋势'}}</button></nav>
 <div class="tools">
 <select v-model="year" aria-label="年份"><option v-for="y in [...years].reverse()" :value="y">{{y}} 年</option></select>
 <select v-model="region" aria-label="大洲"><option value="">全部地区</option><option v-for="a in areas">{{a}}</option></select>
 <select v-model="metric" aria-label="排序指标"><option v-for="(label,k) in labels" :value="k">{{label}}</option></select>
 <select v-model="floor" aria-label="最低年进口额"><option :value="0">不限规模</option><option :value="1e7">进口 ≥ 1 千万美元</option><option :value="1e8">进口 ≥ 1 亿美元</option><option :value="1e9">进口 ≥ 10 亿美元</option></select>
 <select v-model="direction" aria-label="进口变化"><option value="">全部变化</option><option value="up">进口增长 · 中国占比上升</option><option value="down">进口增长 · 中国占比下降</option><option value="counter">进口下降 · 中国占比上升</option></select>
 <input type="search" v-model="search" aria-label="查找市场" placeholder="市场名称或 ISO 代码">
 </div>
 <p class="meta">当前范围 {{scope.length}} 个市场　·　{{sorted.length}} 个可比较{{labels[metric]}}　·　{{missing.length}} 个缺少可比数据</p>
 <template v-if="analysis==='横向'"><div v-if="scope.length" class="trade-overview">
 <div class="map">
 <header><h2>{{labels[metric]}}分布</h2><small>圆点越大，排名越靠前</small></header>
 <svg viewBox="0 0 360 148" aria-label="全球市场分布示意">
 <path :d="db.land" fill="#dfe9eb"/>
 <circle v-for="(r,i) in [...sorted].reverse()" :key="r.code" :cx="r.x+180" :cy="85-r.y" :r="r===current?3.4:1.25+2.1*(i/sorted.length)**6" :fill="r===current?'#db7725':'#087b80'" opacity=".83" stroke="white" stroke-width=".35" @mouseenter="hover=r" @mouseleave="hover=null" @click="selected=r.code"><title>{{r.name}} {{fmt(metric,r[metric])}}</title></circle>
 </svg>
 <small>{{(hover||current).name}}　{{fmt(metric,(hover||current)[metric])}}　·　点击圆点查看详情</small>
 </div>
 <div class="market-summary"><small>{{year}}　 /　 {{current.code}}</small><h2>{{current.name}}</h2><strong>{{fmt(metric,current[metric])}}</strong>
 <p>{{insight(current,year)}}</p>
 <details v-if="forecast" style="margin-bottom:14px;font-size:13px"><summary style="cursor:pointer">{{year+1}} 年进口额基线估算</summary><p>{{money(forecast.value)}} · {{forecast.name}}。截至 {{year}} 年最近三次逐年回测，WAPE 为 {{percent(forecast.wape)}}。仅对比上年值和三年均值，不含政策变化，非实绩。</p></details>
 <button @click="toggle(current.code)" :disabled="basket.length>=5&&!basket.includes(current.code)">{{basket.includes(current.code)?'移出对比':basket.length>=5?'已选满 5 个市场':'加入趋势对比'}}</button></div>
 </div>
 <div v-if="scope.length" class="tools" style="margin:16px 0">
  <button v-if="year>=2020" @click="w.assess({year,region:region||'全球',minimum:floor,growing:['up','down'].includes(direction),rising:['up','counter'].includes(direction),declining:direction==='counter',falling:direction==='down'})">按年度、地区、规模与变化评估 →</button>
  <button v-if="w.supportsCountry(current.code)" @click="w.openCountry(current.code,year)">查看{{current.name}}国别分析 →</button>
  <small v-else>该市场暂无国别分析</small>
  <button @click="w.ask(current.name+year+' 年纯电乘用车进口额及中国来源占比如何？',null,'trade')">查询{{current.name}}进口数据</button>
  <button v-if="w.supportsCountry(current.code)" @click="w.ask('请分析'+current.name+'的纯电乘用车市场，重点关注进口趋势与风险')">让 AI 分析{{current.name}}</button>
 </div>
 <TradeDetail v-if="backendMode&&scope.length" :code="current.code" :year="year"/>
 <p v-if="!scope.length">当前筛选没有匹配市场。</p></template>
 <template v-else><article v-if="scope.length">
 <header><h2>选择趋势对比市场</h2><small>按所选年度排序，最多勾选 5 个市场</small></header>
 <div class="scroll"><table><thead><tr><th>对比</th><th>市场</th><th v-for="(label,k) in labels"><button :class="{active:metric===k}" @click="metric=k">{{label}}{{metric===k?' ↓':''}}</button></th></tr></thead>
 <tbody><tr v-for="(r,i) in entries" :key="r.code" :class="{chosen:selected===r.code}"><td><input type="checkbox" :aria-label="'对比'+r.name" :disabled="basket.length>=5&&!basket.includes(r.code)" :checked="basket.includes(r.code)" @change="toggle(r.code)"></td><td><button @click="selected=r.code">{{r[metric]==null?'—':page*10+i+1}}　{{r.name}}</button></td><td v-for="(_,k) in labels" :class="{active:metric===k}">{{fmt(k,r[k])}}</td></tr></tbody></table></div>
 <div class="pages"><button :disabled="!page" @click="page--">上一页</button>{{page+1}} / {{Math.ceil(scope.length/10)}}<button :disabled="(page+1)*10>=scope.length" @click="page++">下一页</button></div>
 </article>
 <p v-else>没有符合条件的市场，请调整搜索或规模范围。</p>
 <article><header><h2>{{labels[metric]}}趋势</h2><small>已选市场独立保留 · 缺报年份断线</small></header>
 <div class="tools"><button v-for="(r,i) in picks" :style="{color:colors[i]}" @click="toggle(r.code)">{{r.name}}　{{fmt(metric,r[metric])}} ×</button></div>
 <p v-if="!picks.length">请勾选市场。</p>
 <div class="scroll" v-else><svg class="trend" viewBox="0 0 740 205">
 <g v-for="j in [0,.5,1]"><path :d="'M115 '+(25+145*j)+'H695'" stroke="#e0e8eb"/><text x="106" :y="29+145*j" text-anchor="end">{{fmt(metric,bounds[1]*(1-j)+bounds[0]*j)}}</text></g>
 <text v-for="(y,i) in timeline" :x="tx(i)" y="195" text-anchor="middle">{{y}}</text>
 <g v-for="(line,j) in trend" :stroke="colors[j]" :fill="colors[j]"><template v-for="(v,i) in line"><g v-if="v!=null"><line v-if="i&&line[i-1]!=null" :x1="tx(i-1)" :x2="tx(i)" :y1="ty(line[i-1])" :y2="ty(v)" stroke-width="2"/><circle :cx="tx(i)" :cy="ty(v)" r="3.6"><title>{{picks[j].name}} {{timeline[i]}} · {{fmt(metric,v)}}</title></circle></g></template></g></svg></div>
 </article>
 </template>
 <footer><a href="https://comtradeplus.un.org/" target="_blank" rel="noopener">联合国商品贸易数据库 ↗</a>　2017–2025 年进口方报告，按当年美元计，不含中国内地作为进口市场。中国来源占比 = 自中国进口额 ÷ 全球来源进口额。占比变化与增量均对比上年，复合增速按三年间隔计算。进口额受价格、汇率及转口影响，不能等同于终端销量或中国品牌份额。底图为 Natural Earth 示意。</footer>
</section>
</template>
<style scoped>
.analysis-switch{display:flex;flex-wrap:wrap;gap:5px;margin:0 0 16px}.analysis-switch button[aria-pressed="true"]{background:#086675;color:white;border-color:#086675}
.trade{color:#183445;font-size:14px;font-variant-numeric:tabular-nums;min-width:0;container-type:inline-size}
header,.tools,.pages{display:flex;align-items:center;gap:10px;flex-wrap:wrap}header{justify-content:space-between;height:auto;padding:0;border:0}
.trade>header{margin-bottom:20px}.meta{margin:14px 0 20px}.tools>*{min-width:0}.tools input{flex:1 1 170px}
h1{font-size:clamp(23px,3vw,34px);margin:4px 0 0}h2{font-size:18px;margin:0}
small,footer,.meta,text{color:#607684;fill:#607684;font-size:13px;line-height:1.8}
select,input,button{font:inherit;background:white;color:inherit;border:1px solid #d7e2e6;border-radius:10px;padding:9px 12px;max-width:100%}
button,a{cursor:pointer;color:#066d74}button:hover,.chosen{background:#eef8f8}button:disabled{opacity:.5;cursor:default}
.trade-overview{display:grid;grid-template-columns:minmax(0,1.85fr) minmax(280px,1fr);gap:16px}
article,.map,.market-summary{border:1px solid #dfe8eb;border-radius:18px;padding:20px;background:white;min-width:0}
.map svg{width:100%;display:block;margin:10px 0}circle{cursor:pointer}
.market-summary{background:#143f4d;color:white;display:flex;flex-direction:column;align-items:flex-start;justify-content:center}.market-summary small{color:#b0d8da}.market-summary p{line-height:1.8}.market-summary h2{font-size:23px;margin:6px 0}strong{font-size:25px;color:#95e6d5}
article,footer{margin-top:18px}article header{margin-bottom:14px}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;white-space:nowrap;text-align:right}td,th{border-bottom:1px solid #edf1f2;padding:10px 8px}td:nth-child(2){text-align:left}table button{border:none;background:none;padding:0}th button{color:#586d79}.active{color:#047675;font-weight:700}.pages{margin-top:12px;justify-content:flex-end}
.trend{width:100%;min-width:620px}text{font-size:11px}
@container (max-width:800px){.trade-overview{grid-template-columns:1fr}}@container (max-width:620px){article,.map,.market-summary{padding:12px}.tools>*{flex:1 1 130px}}
</style>
