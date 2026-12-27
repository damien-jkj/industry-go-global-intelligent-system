<script setup>
import {computed,inject,ref,watch} from 'vue'
import {Search,ArrowUpRight} from 'lucide-vue-next'
import {money,years} from './trade'
const w=inject('workspace')
const year=ref(2025),region=ref('全球'),query=ref(''),status=ref('全部'),page=ref(0)
const monthly=computed(()=>year.value>=2023&&!!w.data?.coverage)
const markets=computed(()=>Object.entries(w.data?.markets||{}).map(([code,[name,area,,,series]])=>{
 const [total=null,cn=null]=series[year.value]||[]
 const m=w.data.coverage?.[code]?.[year.value]
 const missing=m?.missing||[]
 const conflict=total!=null&&cn>total
 const flag=conflict||m?.mismatch
 const annual=total==null||cn==null
 const state=flag?'需核对':annual?'缺年度值':missing.length?'缺月份':total===0?'总额为零':'齐全'
 return {code,name,area,total,cn,missing,state,annual,flag,conflict,mismatch:m?.mismatch}
}))
const regions=computed(()=>[...new Set(markets.value.map(r=>r.area))])
const scope=computed(()=>markets.value.filter(r=>region.value==='全球'||region.value===r.area))
const stats=computed(()=>[
 ['覆盖市场',scope.value.length,'所选地区的市场总数'],
 ['可计算中国来源占比',scope.value.filter(r=>r.total>0&&r.cn!=null&&!r.conflict).length,'总额为正，且来源金额有效'],
 ...(monthly.value?[['月度齐全',scope.value.filter(r=>!r.missing.length).length,'全年 12 个月均有记录']]:[]),
 ['金额需核对',scope.value.filter(r=>r.flag).length,'来源超总额或月年差异过大']
])
const options=computed(()=>['全部','齐全','缺年度值',...(monthly.value?['缺月份']:[]),'需核对','总额为零'])
const results=computed(()=>scope.value.filter(r=>
 (status.value==='全部'||(status.value==='缺月份'?r.missing.length:status.value==='缺年度值'?r.annual:r.state===status.value))&&
 (r.name+r.code).toLowerCase().includes(query.value.trim().toLowerCase())
).sort((a,b)=>(b.total??-1)-(a.total??-1)||a.code.localeCompare(b.code)))
const pages=computed(()=>Math.max(1,Math.ceil(results.value.length/10)))
watch(year,()=>{status.value='全部'})
watch([query,year,region,status,markets],()=>{page.value=0})
function repair(){
 w.repairPlan={year:year.value,region:region.value,profile:'均衡',minimum:10000000,limit:5}
 w.navigate('协作')
}
</script>
<template>
<main class="catalog">
 <div class="bar">
  <div><h1>数据中心</h1><p>纯电乘用车进口额　·　UN Comtrade　/　HS 870380</p></div>
  <div class="filters">
   <select aria-label="统计年份" v-model="year"><option v-for="y in [...years].reverse()" :value="y">{{y}} 年</option></select>
   <select aria-label="地区" v-model="region"><option>全球</option><option v-for="r in regions">{{r}}</option></select>
  </div>
 </div>
 <p v-if="w.problem">{{w.problem}} <button @click="w.refresh()">重试</button></p>
 <template v-if="w.data">
  <div class="summary">
   <div v-for="[label,value,hint] in stats" :key="label">{{label}}<b>{{value}}</b><small>{{hint}}</small></div>
  </div>
  <section>
   <div class="bar">
    <h2>市场数据明细</h2>
    <div class="filters">
     <label><Search :size="16"/><input type="search" v-model="query" placeholder="市场名称或 ISO 代码" aria-label="搜索市场"></label>
     <select aria-label="数据状态" v-model="status"><option v-for="o in options" :value="o">{{o==='全部'?'全部状态':o}}</option></select>
    </div>
   </div>
   <p v-if="!monthly">{{year<2023?'月度数据从 2023 年开始收录，本年仅检查年度数据。':'月度覆盖信息不可用，请重启新版后端。'}}</p>
   <div class="wrap">
    <table><thead><tr><th>市场</th><th>全球进口额</th><th>自中国进口额</th><th v-if="monthly">月度覆盖</th><th>核查结果</th><th>操作</th></tr></thead>
     <tbody><tr v-for="r in results.slice(page*10,page*10+10)" :key="r.code">
      <td>{{r.name}} <small>{{r.code}}</small></td><td>{{money(r.total)}}</td><td>{{money(r.cn)}}</td>
      <td v-if="monthly"><div class="months" :title="r.missing.length?'缺少 '+r.missing.join('、')+' 月':'全年齐全'"><i v-for="n in 12" :class="{blank:r.missing.includes(n)}"></i> {{12-r.missing.length}}/12</div></td>
      <td><span :class="{ok:r.state==='齐全',alert:r.flag}">{{r.state}}</span><small v-if="r.flag">{{r.conflict?'来源超总额':'月年差异超 5%'}}</small></td>
      <td><button class="link" @click="w.inspect(r.code,year)">查看 <ArrowUpRight :size="14"/></button></td>
     </tr></tbody>
    </table>
   </div>
   <p v-if="!results.length">没有匹配的市场，请调整搜索或筛选条件。</p>
   <div class="bar"><small>共 {{results.length}} 个市场 · 缺报显示为 —，不计作零</small>
    <div class="filters"><button @click="page--" :disabled="!page">上一页</button>{{page+1}} / {{pages}}<button @click="page++" :disabled="page+1>=pages">下一页</button></div>
   </div>
  </section>
  <div class="bar">
   <small>{{w.data.source}} · 全库 {{w.data.count.toLocaleString()}} 条记录 · 版本 {{w.data.version.slice(0,8)}}</small>
   <button v-if="year>=2020" class="action" @click="repair">检查{{region}} {{year}} 年补采任务 →</button>
  </div>
 </template>
 <p v-else-if="!w.problem">正在加载贸易数据…</p>
</main>
</template>
<style scoped>
.catalog{max-width:1440px;margin:auto;padding:clamp(14px,3vw,44px);font-size:14px;line-height:1.55;color:#203b49}
h1,h2{margin:0;font-size:28px;line-height:1.35;letter-spacing:0}h2{font-size:17px}
p,small{color:#627a88;margin:6px 0 0}small{font-size:12px}
.bar,.filters,label,.months,.link{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.bar{justify-content:space-between;margin:16px 0}.filters{max-width:100%}
button,select,label{box-sizing:border-box;background:white;border:1px solid #d7e3e8;color:#244759;padding:8px 12px;border-radius:9px;font:inherit;max-width:100%}
button,select{cursor:pointer}button:hover{background:#eef7fa}button:disabled{opacity:.4;cursor:default}
label{flex-wrap:nowrap}label:focus-within{border-color:#128286}input{width:164px;min-width:0;padding:0;border:0;outline:none;background:none;font:inherit}
.summary,section{background:white;border:1px solid #dfe8eb;border-radius:15px;margin:22px 0}
.summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(188px,100%),1fr));gap:1px;background:#e5edf0;overflow:hidden}
.summary>div{background:white;padding:20px}b{display:block;font-size:31px;color:#086979;font-variant-numeric:tabular-nums}
section{padding:0 clamp(12px,2vw,24px)}.wrap{overflow:auto}table{width:100%;white-space:nowrap;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:12px 8px;border-bottom:1px solid #ebf0f2}th{background:#f5f8fa;color:#516c7a;font-weight:500}
td:nth-child(2),td:nth-child(3),th:nth-child(2),th:nth-child(3){text-align:right;padding-right:20px}
td small{margin-left:6px}.months{gap:2px;flex-wrap:nowrap;font-size:12px;color:#58717a}
i{width:6px;height:13px;background:#3b9995;border-radius:2px}i:last-child{margin-right:6px}i.blank{background:#e1e9ed}
span{padding:4px 8px;font-size:12px;border-radius:6px;background:#fff5e5;color:#935817}.ok{background:#edf7f3;color:#21765f}.alert{background:#ffeded;color:#a33332}
.link{border:0;color:#096978;padding:4px;gap:3px;flex-wrap:nowrap}.action,.action:hover{background:#08677b;color:white}
@media(max-width:680px){.summary{grid-template-columns:1fr 1fr}.summary>div{padding:10px;font-size:12px}.summary small{display:none}b{font-size:24px}.filters{font-size:12px}label{width:100%}input{width:100%}}
</style>
