<script setup>
import {formatValue,driverName,tasks} from './forecastV2'
import ClusterPlot from './ClusterPlot.vue'
import {ref,reactive,computed,onActivated,onBeforeUnmount,inject} from 'vue'
import {api} from './api'
import {money,percent} from './trade'
defineProps({admin:Boolean})
const w=inject('workspace')
const defaults={year:2025,region:'全球',profile:'均衡',minimum:10000000,limit:5,growing:false,declining:false,falling:false,rising:false,competition:false,question:'',use_model:false}
const form=reactive({...defaults})
const report=ref(null),pending=ref(false),error=ref(''),note=ref(''),changed=ref(false)
const mode=ref('delta'),selected=ref('')
const outlook=computed(()=>report.value?.predictions?.[mode.value])
const pick=computed(()=>outlook.value?.rows[selected.value]||Object.values(outlook.value?.rows||{})[0])
const benchmark=ref(null),testing=ref(false),testError=ref('')
async function checkHistory(){
 const current=report.value
 testing.value=true;testError.value=''
 try{
  const {data}=await api.post('/decision/trade/benchmark',current.plan)
  if(current!==report.value)return
  if(data.version!==current.version){testError.value='数据已更新，请先重新执行研究。';return}
  benchmark.value=data
 }catch{testError.value='历史检验失败，请重试。'}
 finally{testing.value=false}
}
// 新的首页筛选或账号切换后，旧请求不能再写回可生成报告的评估结果。
let runId=0
onBeforeUnmount(()=>{runId++})
async function run(sync=false){
 if(pending.value)return
 const id=++runId
 if(!sync)w.study=null
 pending.value=true;error.value='';note.value=''
 try{
   if(sync){
     const {data}=await api.post('/decision/trade/sync')
     if(id!==runId)return
     await w.refresh()
     note.value=data.added?'已导入 '+data.added+' 条记录。':'此版本已入库。'
     return
   }
   const question=form.question.trim()
   const {data}=await api.post('/decision/trade/research',{...form})
   if(id!==runId)return
   report.value=data
   Object.assign(form,report.value.plan,{question:'',use_model:false})
   note.value=question?'已按“'+question+'”更新上方条件，请核对后再调整。':''
   w.study=report.value.items.length?report.value:null
   selected.value="";benchmark.value=null;testError.value='';changed.value=false
 }catch(e){
   if(id!==runId)return
   const msg=e.response?.data?.detail
   error.value=typeof msg==='string'?msg:'研究服务不可用，请确认已登录并重启新版后端。'
 }finally{if(id===runId)pending.value=false}
}
function download(){
 const a=document.createElement('a')
 const url=URL.createObjectURL(new Blob([JSON.stringify(report.value,null,2)],{type:'application/json'}))
 a.download='HS870380-'+report.value.plan.year+'.json';a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
onActivated(()=>{
 if(w.filter){
  pending.value=false
  report.value=null
  Object.assign(form,defaults,w.filter)
  w.filter=null
 }else if(report.value)return
 run()
})
</script>
<template>
<section class="research">
 <header><h1>出口市场优先级</h1><button v-if="admin" @click="run(true)" :disabled="pending">同步快照到数据库</button></header>
 <p>选择调研范围 → 核对排名与预测 → 生成报告。需要比较取舍时，可让 AI 解读。</p>
 <fieldset :disabled="pending" @input="changed=true;w.study=null" @change="changed=true;w.study=null">
 <input class="question" v-model="form.question" placeholder="例如：推荐 5 个欧洲市场，进口额至少 1 亿美元，进口增长，中国份额上升" aria-label="研究需求">
 <div class="tools">
 <select v-model="form.year" aria-label="研究年"><option v-for="n in 6" :value="2026-n">{{2026-n}} 年</option></select>
 <select v-model="form.region" aria-label="区域"><option v-for="x in ['全球','亚洲','欧洲','非洲','大洋洲','南美洲','北美洲']">{{x}}</option></select>
 <select v-model="form.profile" aria-label="偏好"><option v-for="x in ['均衡','规模','成长','中国基础','稳健']">{{x}}</option></select>
 <select v-model="form.minimum" aria-label="最低进口额"><option v-if="![0,10000000,100000000,1000000000].includes(form.minimum)" :value="form.minimum">至少 {{money(form.minimum)}}</option><option :value="0">不限规模</option><option :value="10000000">至少 1 千万美元</option><option :value="100000000">至少 1 亿美元</option><option :value="1000000000">至少 10 亿美元</option></select>
 <select v-model="form.limit" aria-label="推荐数"><option v-if="![3,5,10,20].includes(form.limit)" :value="form.limit">前 {{form.limit}} 个</option><option v-for="n in [3,5,10,20]" :value="n">前 {{n}} 个</option></select>
 </div>
 <div class="tools">
 <label><input type="checkbox" v-model="form.growing" @change="form.declining=false">进口增长</label>
 <label><input type="checkbox" v-model="form.declining" @change="form.growing=false">进口下降</label>
 <label><input type="checkbox" v-model="form.falling" @change="form.rising=false">中国份额下降</label>
 <label><input type="checkbox" v-model="form.rising" @change="form.falling=false">中国份额上升</label>
 <label><input type="checkbox" v-model="form.competition">纳入来源国集中度</label>
 <label><input type="checkbox" v-model="form.use_model">模型解析需求（可能计费）</label>
 <button class="go" @click="run()">{{pending?'处理中…':'执行研究 →'}}</button>
 </div></fieldset>
 <p role="alert" v-if="error">{{error}}</p><p role="status" v-if="note">{{note}}</p>
 <template v-if="report">
 <p v-if="changed">条件已修改，以下仍为上次结果。请点击“执行研究”更新后再生成报告。</p>
 <article><header><b>{{report.plan.year}} · {{report.plan.region}} · {{report.plan.profile}}偏好 · {{report.eligible}} 个有效市场</b></header>
 <p>{{report.planner}}　/　最低进口额 {{money(report.plan.minimum)}} {{report.plan.growing?' · 进口增长':''}} {{report.plan.declining?' · 进口下降':''}} {{report.plan.falling?' · 中国份额下降':''}} {{report.plan.rising?' · 中国份额上升':''}} {{report.plan.competition?' · 仅完整来源分布':''}}</p>
 <div v-if="!changed&&!pending" class="tools result-actions">
  <button v-if="admin" @click="w.repairPlan={...report.plan};w.navigate('协作')">检查缺口并补采</button>
  <button @click="download">导出研究记录</button>
  <template v-if="report.items.length">
  <button class="go" @click="w.draft(report)">生成研究报告</button>
  <button @click="w.ask('请按当前评估条件推荐'+report.plan.limit+'个'+report.plan.region+'市场，分析增长、供应基础和风险。',report)">让 AI 解读排名 →</button>
  </template>
 </div>
 <div v-if="report.items.length" class="lead-market">
  <small>优先调研 · {{report.items[0].name}}</small>
  <strong>{{money(report.items[0].total)}} 进口额　·　三年复合增速 {{percent(100*report.items[0].cagr)}}　·　中国来源占比 {{percent(100*report.items[0].share)}}</strong>
  <span>五种偏好下排第 {{report.items[0].best}}–{{report.items[0].worst}} 名。{{report.items[0].sensitive?'名次对偏好敏感，建议调整偏好后再比较。':'下一步核对来源结构、月度变化与当地注册量。'}}</span>
 </div>
 <details v-if="outlook" class="history-check outlook">
  <summary>市场预测 · 本地四模型融合 V2</summary>
  <div class="tools"><button v-for="(v,k) in tasks" :key="k" :aria-pressed="mode===k" @click="mode=k;selected=''">{{v.title}}</button></div>
  <p>{{tasks[mode].period}}，对比前 12 个月。覆盖 {{outlook.coverage}} 个市场，未覆盖的候选显示为灰色。预测不改变调研排名。</p>
  <div class="tools"><button v-for="r in report.items" :key="r.code" :disabled="!outlook.rows[r.code]" :aria-pressed="!!pick&&pick===outlook.rows[r.code]" @click="selected=r.code">{{r.name}}</button></div>
  <div v-if="pick" class="projection">
   <div><small>{{report.items.find(r=>outlook.rows[r.code]===pick)?.name}} · {{tasks[mode].title}}</small>
    <strong>{{formatValue(mode,pick.value)}}</strong>
    <div v-if="mode!=='growth'">预计进口额 {{pick.base+pick.value>=0?money(pick.base+pick.value):'推算为负，需复核'}}</div>
    <span>融合优先度 {{pick.score}} / 100</span></div>
   <div><b>LightGBM 单模型预测 {{formatValue(mode,pick.lgb)}}</b>
   <div v-for="d in pick.drivers" :key="d[0]">{{driverName(d[0])}}　{{formatValue(mode,d[1],true)}}</div></div>
  </div>
  <p v-else>本轮候选缺少匹配的连续数据，请切换预测任务或扩大市场范围。</p>
  <p>预测值取三种回归模型均值，优先度取三个回归模型与 LambdaRank 的平均名次百分位。SHAP 仅解释 LightGBM。各任务独立估计。</p>
  <p>单期留出检验 · {{outlook.n}} 个市场 · 融合前五命中率 {{percent(outlook.hit*100)}} · NDCG@5 {{outlook.ndcg}}。实验结果仅供调研。</p>
 </details>
 <p v-else-if="report.plan.year===2025&&report.items.length">本次数据版本或候选范围没有匹配的 V2 实验预测。</p>
 <ClusterPlot v-if="report.cloud?.length>1" :report="report"/>
 <h2 v-if="report.items.length" class="rank-heading">市场排名</h2>
 <div v-if="report.items.length" class="scroll">
 <table><thead><tr><th>市场</th><th>指标提示</th><th>相对得分</th><th>数据质量</th><th>偏好名次范围</th><th>进口额</th><th>三年复合增速</th><th>中国占比</th><th>同比变化</th><th>来源 HHI</th></tr></thead>
 <tbody><tr v-for="r in report.items" :key="r.code"><td>{{r.rank}}　<button @click="w.inspect(r.code,report.plan.year)">{{r.name}} ↗</button>
 <button v-if="w.supportsCountry(r.code)" @click="w.openCountry(r.code,report.plan.year)">国别分析 →</button>
 <small v-else>此处仅贸易数据</small></td><td>{{[r.pareto&&'前沿',r.small_base&&'小基数',r.sensitive&&'偏好敏感'].filter(Boolean).join(' · ')||'—'}}</td><td><b>{{r.score}}</b></td><td>{{r.reliability?.score??"—"}}</td><td>{{r.best}} – {{r.worst}}</td><td>{{money(r.total)}}</td><td>{{percent(100*r.cagr)}}</td><td>{{percent(100*r.share)}}</td><td>{{(100*r.change).toFixed(2)}} 个百分点</td><td>{{r.hhi??'—'}}</td></tr></tbody></table></div>
 <p v-else>可比样本不足或指标没有差异，请放宽筛选。来源分布仅覆盖部分 2025 年市场。</p>
 <p>数据质量满分 100，衡量资料覆盖与一致性，不参与排名。点击市场查看分项。</p>
 <details class="history-check">
  <summary>历史检验 · 排名能否选出次年进口额增量靠前的市场？</summary>
  <p>沿用本次筛选条件，逐年对照次年实际增量前 {{report.plan.limit}} 名。仅使用可观察到次年金额的市场计算指标，样本数不超过推荐数量的年份跳过。历史数据可能经过修订，结果不代表利润。</p>
  <button v-if="!benchmark" :disabled="testing||pending" @click="checkHistory">{{testing?'正在回测…':'运行历史检验'}}</button>
  <p v-if="testError">{{testError}}</p>
  <template v-if="benchmark">
   <p>{{benchmark.count}} 个有效年度 · 可验证数 / 入选数　<span v-for="f in benchmark.folds">{{f.year}} 年 {{f.observed}}/{{f.eligible}}　</span></p>
   <div v-if="benchmark.count" class="scroll"><table><thead><tr><th>排序方法</th><th>前列命中率</th><th>NDCG</th><th>Spearman</th></tr></thead>
   <tbody><tr v-for="(m,k) in benchmark.average"><td>{{k}}</td><td>{{percent(m.hit*100)}}</td><td>{{m.ndcg}}</td><td>{{m.rho}}</td></tr></tbody></table></div>
   <p v-else>历史样本不足，可放宽条件或减少推荐数量。</p>
   <p>实验方案按规模名次的两倍加偏好名次，从小到大排序，仅作对照。各年等权平均。命中率看前列重合比例，NDCG 更重视靠前的位置，Spearman 衡量全榜顺序。均衡偏好与熵权法相同。</p>
  </template>
 </details>
 <div class="tools"><span v-for="(w,k) in report.weights">{{k}} {{percent(w*100)}}</span></div>
 <details><summary>评分依据与排除原因</summary>
 <p>前沿指在进口规模、三年复合增速、中国来源占比三项上，没有其他市场同时不低于它且至少一项更优。小基数指三年前进口额不足 1000 万美元。偏好敏感指不同偏好下名次相差至少 10 位。</p>
 <p>聚类对进口额和增长倍数取对数并标准化，最多分四组。组名按中心与样本中位数比较得出，较快增长也可能是跌幅较小。</p>
 <p>只比较连续四年有正进口额、近两年中国来源金额有效的市场。指标两端各约 5% 缩尾，再按熵权与企业偏好加权，使用 TOPSIS 计算相对得分。稳定性取三次年度对数增长的标准差，越低越好。五种偏好下名次跨度越大，排序越依赖偏好。</p>
 <p>中国占比较高仅表示已有供货基础。来源 HHI 衡量进口来源的集中程度，无法替代品牌竞争数据。缺报不填零。</p>
 <span v-for="(n,k) in report.excluded">{{k}} {{n}}　</span>
 <p>UN Comtrade · HS 870380 · {{report.source}} · {{report.version.slice(0,12)}}</p>
 </details></article>
 </template>
</section>
</template>
<style scoped>
.lead-market,.projection{display:grid;gap:7px;background:#ecf6f5;padding:18px;border-radius:12px;color:#235367;line-height:1.6}
.lead-market small,.projection small{font-size:14px;font-weight:700;color:#096777}
.projection{grid-template-columns:repeat(auto-fit,minmax(min(250px,100%),1fr));background:white;padding:20px;line-height:2}
.projection strong{display:block;color:#096777;font-size:24px}
.outlook button:disabled{opacity:.45;cursor:default}.outlook button[aria-pressed=true]{background:#096777;color:white}
.history-check{margin:18px 0;padding:16px;background:#f4f9fa;border-radius:12px;line-height:1.7}
.history-check summary{cursor:pointer;color:#096676;font-weight:600}
.research{font-size:14px;color:#203d49}header,.tools{display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap}
.tools{justify-content:flex-start;margin:16px 0 4px}p,details{color:#536c77;line-height:1.8}
article,fieldset{background:white;border:1px solid #dce5ea;padding:20px;border-radius:16px;margin:16px 0;min-width:0}
button,select,.question{font:inherit;color:inherit;background:white;border:1px solid #d2dee4;border-radius:10px;padding:10px}
.question{width:100%;box-sizing:border-box}button,summary{cursor:pointer}.go{background:#096777;color:white;margin-left:auto;padding:11px 20px}
.scroll{overflow:auto}table{white-space:nowrap;width:100%;border-collapse:collapse}td,th{text-align:right;padding:14px 10px;border-bottom:1px solid #e9eef1}
td:first-child,th:first-child{text-align:left}b{color:#076978}.tools span{background:#edf6f7;padding:7px;border-radius:7px}details{margin-top:20px}
.research{max-width:1380px;margin:auto;padding:clamp(14px,3vw,44px);overflow-wrap:anywhere}.research header{height:auto;padding:0;border:0;flex-wrap:wrap}.research h1{font-size:28px;line-height:1.3}.research article{min-width:0}.tools>*{max-width:100%}
.result-actions{gap:10px}.result-actions .go{margin-left:0}
.rank-heading{border-top:1px solid #dce5ea;margin:24px 0 12px;padding-top:20px;font-size:17px}
.research th{background:#f3f8fa;font-size:13px;color:#48616d}
.research td button{padding:4px;border:0;color:#076978}
@media(max-width:660px){.research article,.research fieldset{padding:12px}.result-actions button{flex:1 1 150px}}
</style>
