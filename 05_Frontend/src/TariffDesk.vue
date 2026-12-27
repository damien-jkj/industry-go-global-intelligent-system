<script setup>
import {computed,onMounted,onBeforeUnmount,ref} from 'vue'
import {api} from './api'
const panel=ref(null),error=ref(''),filter=ref('all'),busy=ref(false)
const labels={conflict:'税率冲突',unread:'首次或新版',refresh:'需更新',seen:'已阅'}
const reasons={network:'连接失败或超时',not_pdf:'未取得完整 PDF',layout:'税表列格式变化',ambiguous:'税号缺失或重复',no_key:'未配置密钥',size:'空文件或超限',format:'数据列异常',incomplete:'缺少目标国家',parse_failed:'无法解析原文'}
const stamp=v=>v?new Date(v).toLocaleString('zh-CN',{hour12:false}):'暂无'
const items=computed(()=>panel.value?.items||[])
const shown=computed(()=>items.value.filter(r=>filter.value==='all'||r.priority===filter.value))
let timer,disposed=false
function years(row){return Object.keys(row).filter(y=>row[y]==='Yes').sort().reverse().join('、')||'未发现已确认年份'}
async function load(path='',data={}){
 if(busy.value)return
 busy.value=true
 clearTimeout(timer)
 error.value=''
 try{
  if(path)await api.post('/updates/tariffs/'+path,data)
  panel.value=(await api.get('/updates/tariffs')).data
 }catch(e){error.value=e.response?.status===409?'任务正在执行、刚刚运行过，或内容已变化。请刷新后重试。':'读取失败，请检查管理员登录和后端服务。'}
 finally{
  busy.value=false
  if(!disposed&&items.value.some(x=>x.busy))timer=setTimeout(()=>load(),5000)
 }
}
onMounted(()=>load())
onBeforeUnmount(()=>{disposed=true;clearTimeout(timer)})
</script>
<template>
<section class="tariffs" aria-label="关税资料核验">
 <header><h2>整车关税资料核验</h2><button type="button" :disabled="busy" @click="load()">刷新记录</button></header>
 <p>中国发往泰国、印尼的纯电乘用整车 · 87038097 / 87038098。仅对照已收录的历史文件，核查结果不会自动改写报告税率。</p>
 <p v-if="error" role="alert">{{error}}</p>
 <template v-if="panel">
  <div class="meta">WTO {{panel.wto_configured?'已配置密钥':'未配置密钥'}}　·　{{panel.schedule_requested?'已配置每周检查，需调度进程运行':'本服务未设置定时检查'}}　·　最近成功读取超过 30 天标为需更新</div>
  <nav aria-label="核验状态">
   <button v-for="(title,k) in {all:'全部',...labels}" :key="k" :aria-pressed="filter===k" @click="filter=k">{{title}} {{k==='all'?items.length:items.filter(r=>r.priority===k).length}}</button>
  </nav>
  <p v-if="!shown.length">当前没有此类记录。</p>
  <article v-for="r in shown" :key="r.key">
   <header><h3>{{r.country}} · {{r.title}}</h3><strong :class="r.priority">{{r.busy?'检查中':labels[r.priority]}}</strong></header>
   <p class="meta">上次检查 {{stamp(r.checked)}}　·　成功读取 {{stamp(r.success)}}{{r.sample.bundled?'（随包快照）':r.sample.local?'（本地文件）':''}}</p>
   <p v-if="r.status==='failed'||r.status==='no_key'" class="warn">{{r.status==='no_key'?'在后端配置 WTO_TTD_KEY 后重试。':'最近一次采集失败。'}}{{r.success?'下方保留上次成功结果。':''}}</p>
   <div v-if="r.sample.rates" class="scroll">
    <table><thead><tr><th>商品税号</th><th>原表基准</th><th>提取值</th><th>对照结果</th></tr></thead>
    <tbody><tr v-for="(rate,hs) in r.sample.rates" :key="hs">
     <td>{{hs}}</td><td>{{r.baseline}}%</td><td>{{rate}}%</td>
     <td>{{r.issues.includes(hs)?'与原表基准不符':r.disagreements?.includes(hs)?'印尼两份文件不一致':'与基准一致'}}</td>
    </tr></tbody></table>
   </div>
   <p v-if="r.scheme==='coverage'">WTO 年度通知只说明是否有税则资料，不代表覆盖具体税号。
    <a href="https://ttd.wto.org/en/download-api" target="_blank" rel="noopener">申请订阅 ↗</a></p>
   <p v-for="(v,k) in r.sample.years" :key="k">{{k}} · {{years(v)}}</p>
   <details><summary>原文与采集记录</summary>
    <div v-for="(u,i) in r.urls" :key="u"><a :href="u+(r.page?'#page='+r.page:'')" target="_blank" rel="noopener">{{i?'备用':'主'}}来源 · {{u.split('/')[2]}} {{r.page?'第 '+r.page+' 页':''}} ↗</a>{{r.sample.url===u?' · 最近成功来源':''}}</div>
    <div v-for="(e,i) in r.attempts" :key="i">{{e.url.split('/')[2]}} · {{reasons[e.reason]||e.reason}}</div>
    <div v-for="(line,hs) in r.sample.excerpts" :key="hs">{{line}}</div>
    <small v-if="r.sample.digest">SHA-256 {{r.sample.digest}}</small>
   </details>
   <footer><button :disabled="busy||r.busy||(r.scheme==='coverage'&&!panel.wto_configured)" @click="load(r.key+'/check')">检查来源</button>
    <button v-if="r.priority==='unread'" :disabled="busy" @click="load(r.key+'/seen',{digest:r.sample.digest})">标记本版已阅</button>
    <small v-if="r.priority==='conflict'">请对照原文复查，冲突项不会自动采纳。</small>
    <small v-else-if="r.sample.digest">已阅仅记录阅读状态，不授予人工审核通过。</small>
   </footer>
  </article>
 </template>
</section>
</template>
<style scoped>
.tariffs{line-height:1.65;color:#203743;font-size:14px;min-width:0}
.tariffs header,.tariffs footer,.tariffs nav{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.tariffs header{justify-content:space-between}
.tariffs h3,.tariffs h2{margin:0;line-height:1.5}
.tariffs h3{font-size:16px}
.tariffs p{margin:6px 0}
.tariffs article{padding:18px;border:1px solid #ccdbe1;border-radius:12px;background:#fff;margin:12px 0;overflow-wrap:anywhere}
.tariffs nav{margin:15px 0}
.tariffs button{font:inherit;background:white;color:#165769;border:1px solid #92b5c1;border-radius:7px;padding:6px 12px;cursor:pointer}
.tariffs button:disabled{opacity:.5;cursor:default}
.tariffs button[aria-pressed=true],.tariffs footer button:first-child{background:#125974;color:#fff}
.tariffs details{margin:12px 0;padding:8px 12px;background:#f1f6f8}
.tariffs summary,.tariffs a{color:#115d7b;cursor:pointer}
.tariffs .scroll{overflow:auto}
.tariffs table{width:100%;border-collapse:collapse;min-width:380px;text-align:left}
.tariffs th,.tariffs td{border:1px solid #d3e0e6;padding:6px 10px;text-align:left;font-variant-numeric:tabular-nums}
.tariffs th{background:#eef5f7}
.tariffs .meta,.tariffs small{color:#516774;font-size:13px}
.tariffs .conflict,.tariffs [role=alert]{color:#ab302e}
.tariffs .refresh,.tariffs .warn{color:#91540c}
.tariffs .seen{color:#146349}
</style>
