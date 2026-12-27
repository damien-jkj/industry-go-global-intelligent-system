<script setup>
import {setupWorkspace} from './workspace'
import OpportunityStudy from './OpportunityStudy.vue'
import {ref,computed,onMounted,onUnmounted} from 'vue'
import EvidenceQA from './EvidenceQA.vue'
import {House, ShieldCheck, Workflow, ChartNoAxesCombined, MessagesSquare, FileText, Globe, ClipboardCheck, Database, Users, LogOut} from 'lucide-vue-next'
import SourceReview from './SourceReview.vue'
import UpdateCenter from './UpdateCenter.vue'
import {api,backendMode,setToken,hasSession,endSession} from './api'
import DataCenter from './DataCenter.vue'
import AgentHub from './AgentHub.vue'
import CountryStudy from './CountryStudy.vue'
import EvaluationCenter from './EvaluationCenter.vue'
import DecisionLab from './DecisionLab.vue'
import ReportWorkspace from './ReportWorkspace.vue'

const user=ref(null),account=ref(''),password=ref(''),error=ref(''),tab=ref('业务工作台'),show=ref(false)
const accounts=[{account:'enterprise',password:'Demo123!',role:'企业用户',name:'企业探索空间'},{account:'analyst',password:'Demo123!',role:'研究分析员',name:'产业研究空间'},{account:'admin',password:'Demo123!',role:'管理员',name:'平台管理空间'}]
const navigation=computed(()=>[
  ['工作空间',[['业务工作台','首页',House],['决策实验室','全球市场洞察',Globe],['评估','市场机会评估',ChartNoAxesCombined],['商品准入','商品准入',ShieldCheck],['AI 智能问答','AI 研究助手',MessagesSquare],['出海分析报告','我的研究报告',FileText]]],
  ['资料管理',[...(user.value?.role==='企业用户'?[]:[['资料审核','数据质量与审核',ClipboardCheck]]),
    ...(user.value?.role==='管理员'?[['协作','智能体协作',Workflow],['质量','数据中心',ChartNoAxesCombined],['资料更新中心','数据采集任务',Database],['账号与角色','账号与角色',Users]]:[])]],
].filter(([,items])=>items.length))
function navigate(value){
  tab.value=value
  window.scrollTo(0,0)
}
const w=setupWorkspace(user,tab,navigate)
const reportContext=ref({}),reviewPage=ref('资料复核')
const canDraftStudy=computed(()=>w.study&&!w.note&&!w.library.length&&w.reportType==='trade')
const reviewer=computed(()=>['管理员','研究分析员'].includes(user.value?.role))
function openReport(context){
  reportContext.value=context
  w.reportType='entry'
  navigate('出海分析报告')
}
const restoring=ref(hasSession()),restoreFailed=ref(false),signingIn=ref(false)
async function restore(){
  restoring.value=true
  restoreFailed.value=false
  try{
    const {data}=await api.get('/auth/me',{timeout:8000})
    user.value=data
  }catch{
    restoreFailed.value=hasSession()
  }finally{restoring.value=false}
}
function resetWorkspace(){
  user.value=null
  reviewPage.value='资料复核'
  reportContext.value={}
  account.value=password.value=error.value=''
  tab.value='业务工作台'
  show.value=restoreFailed.value=false
}
function expired(){
  resetWorkspace()
  error.value='登录已失效，请重新登录。'
}
onMounted(()=>{
  window.addEventListener('yuanhang:expired',expired)
  if(hasSession())restore()
})
onUnmounted(()=>window.removeEventListener('yuanhang:expired',expired))
async function login(){
  if(signingIn.value)return
  signingIn.value=true
  try{
    if(backendMode){
      const {data}=await api.post('/auth/login',{account:account.value.trim(),password:password.value})
      setToken(data.token)
      user.value=data.user
    }else{
      const found=accounts.find(a=>a.account===account.value.trim()&&a.password===password.value)
      if(!found){error.value='账号或密码不正确，请使用下方演示账号。';return}
      user.value={role:found.role,name:found.name,account:found.account}
    }
    password.value=error.value=''
  }catch{error.value='登录失败，请检查账号密码及后端连接'}
  finally{signingIn.value=false}
}
function logout(){
  if(backendMode)endSession().catch(()=>{})
  resetWorkspace()
}
</script>
<template>
<main v-if="restoring || restoreFailed" class="session-status" role="status">
  <p v-if="restoring">正在确认登录状态…</p>
  <template v-else>
    <p>暂时无法连接服务，请检查网络后重试。</p>
    <div><button @click="restore">重试</button><button @click="logout">切换账号</button></div>
  </template>
</main>
<div v-else-if="!user" class="login-screen"><section class="login-story"><div class="login-brand">远航<span>™</span></div><p class="eyebrow">GO GLOBAL, WITH CONFIDENCE.</p><h1>发现新市场。<br>连接新可能。</h1><p>全球纯电乘用车进口分析、市场筛选与研究报告，<br>在同一个工作空间展开。</p><div class="login-orbit">◎ <span>GLOBAL TRADE · HS 870380</span></div><small>第 1 组 · 产业出海智能服务系统 / 终期演示</small></section><section class="login-form"><span class="prototype">{{backendMode?'服务端账号登录 · 会话有效期 1 小时':'本地演示 · 不提供真实身份认证'}}</span><h2>欢迎回到远航</h2><p>登录你的产业出海工作空间</p><form @submit.prevent="login"><label for="account">账号</label><input id="account" v-model="account" autocomplete="username" required placeholder="请输入账号"><label for="password">密码</label><div class="password-field"><input id="password" v-model="password" :type="show?'text':'password'" autocomplete="current-password" required placeholder="请输入密码"><button type="button" @click="show=!show">{{show?'隐藏':'显示'}}</button></div><p v-if="error" role="alert" class="login-error">{{error}}</p><button class="primary login-submit">登录工作空间 →</button></form><div class="demo-accounts"><details><summary style="cursor:pointer">使用演示账号</summary><p>统一密码：Demo123!</p><button v-for="a in accounts" @click="account=a.account;password=a.password;error=''">{{a.role}} <code>{{a.account}}</code><span>填入 →</span></button></details></div><small>角色由演示账号确定。正式角色须由服务器验证并返回，不能由用户自行指定。</small></section></div>
<div v-else class="voyage-layout">
  <aside class="voyage-sidebar">
    <button class="voyage-brand" @click="navigate('业务工作台')"><span>远航</span><i aria-hidden="true"></i></button>
    <nav aria-label="工作空间导航">
      <section v-for="[group,items] in navigation" :key="group">
        <h2>{{group}}</h2>
        <button v-for="[id,name,icon] in items" :key="id" :aria-current="(tab==='国别分析'?'决策实验室':tab)===id?'page':undefined" @click="navigate(id)">
          <component :is="icon" :size="19" aria-hidden="true"/>{{name}}
        </button>
      </section>
    </nav>
    <footer class="voyage-account">
      <span class="voyage-avatar" aria-hidden="true">{{(user.name || user.account || '远').slice(0,1)}}</span>
      <div class="voyage-identity"><strong>{{user.account}}</strong><small>{{user.role}}</small></div>
      <button class="voyage-logout" aria-label="退出登录" title="退出登录" @click="logout"><LogOut :size="17"/></button>
    </footer>
  </aside>
  <div class="voyage-content">
    <main v-if="tab==='业务工作台'" class="voyage-home">
      <section class="voyage-intro">
       <p>全球纯电乘用车进口研究　 /　 HS 870380</p>
       <h1>下一站，去哪个市场？</h1>
       <form @submit.prevent="w.assess({question:w.question.trim()||'推荐 5 个欧洲市场'})">
        <input v-model="w.question" maxlength="500" aria-label="研究问题" placeholder="推荐 5 个欧洲市场，比较进口规模、增长潜力和中国供应基础">
        <button>筛选市场 →</button>
       </form>
       <small>先核对筛选条件与排名，再选择 AI 解读或直接生成报告。默认使用本地算法。</small>
      </section>
      <p v-if="w.data" class="numbers">{{Object.keys(w.data.markets).length}} 个市场　 /　 {{w.data.count.toLocaleString()}} 条贸易记录　 /　 年度 2017–2025　 ·　 {{w.data.source}}</p>
      <p v-if="w.problem">{{w.problem}}</p>
      <div class="voyage-actions">
       <button @click="navigate('决策实验室')"><Globe/><strong>浏览进口地图</strong><span>查看进口趋势、品牌与车型</span></button>
       <button @click="navigate('评估')"><ChartNoAxesCombined/><strong>筛选潜力市场</strong><span>比较排名、偏好影响与市场预测</span></button>
       <button @click="navigate('商品准入')"><ShieldCheck/><strong>核查商品准入</strong><span>查看关税、认证和原产地要求</span></button>
       <button @click="canDraftStudy?w.draft(w.study):navigate('出海分析报告')"><FileText/><strong>整理研究报告</strong><span>{{canDraftStudy?'从本次评估生成报告':'编辑、保存版本与导出'}}</span></button>
      </div>
      <section v-if="w.library.length" class="recent"><h2>最近保存</h2><button v-for="r in w.library.slice(0,5)" :key="r.id" @click="w.open(r.id)">{{r.title}}　·　{{new Date(r.created*1000).toLocaleDateString()}} ↗</button></section>
    </main>
    <KeepAlive><EvidenceQA v-if="tab==='AI 智能问答'&&backendMode"/></KeepAlive>
    <p v-if="tab==='AI 智能问答'&&!backendMode">请连接后端服务后使用。</p>
    <KeepAlive><DecisionLab v-if="tab==='决策实验室'"/></KeepAlive>
    <KeepAlive><OpportunityStudy v-if="tab==='评估'" :admin="user.role==='管理员'"/></KeepAlive>
    <KeepAlive>
      <CountryStudy v-if="tab==='国别分析'||tab==='商品准入'" :context="w.countryRequest" :entry="tab==='商品准入'"
        :reviewer="reviewer" @report="openReport" @navigate="navigate"/>
    </KeepAlive>
    <AgentHub v-if="tab==='协作'&&user.role==='管理员'"/>
    <UpdateCenter v-if="tab==='资料更新中心'&&user.role==='管理员'"/>
    <section v-if="tab==='资料审核'&&reviewer">
      <div class="review-pages" role="group" aria-label="数据质量与审核">
        <button v-for="item in (user.role==='管理员'?['资料复核','指标维护','论文审核评测']:['资料复核','指标维护'])"
          :key="item" :aria-pressed="reviewPage===item" @click="reviewPage=item">{{item}}</button>
      </div>
      <KeepAlive>
        <SourceReview v-if="reviewPage==='资料复核'"/>
        <CountryStudy v-else-if="reviewPage==='指标维护'" maintenance reviewer :admin="user.role==='管理员'"/>
        <EvaluationCenter v-else-if="user.role==='管理员'&&backendMode"/>
      </KeepAlive>
    </section>
    <ReportWorkspace :context="reportContext" v-if="tab==='出海分析报告'"/>
    <KeepAlive><DataCenter v-if="tab==='质量'&&user.role==='管理员'"/></KeepAlive>
    <main v-if="tab==='账号与角色'" class="extension"><h1>账号与角色</h1><p class="intro">演示权限矩阵；真实账号增删和授权需接入服务端。</p><el-table :data="accounts.map(a=>({account:a.account,role:a.role,permission:a.role==='企业用户'?'市场浏览、评估、问答、报告':a.role==='研究分析员'?'企业功能、资料审核':'全部演示入口、角色概览'}))"><el-table-column prop="account" label="账号"/><el-table-column prop="role" label="角色"/><el-table-column prop="permission" label="可见功能"/></el-table><p class="notice">前端隐藏入口不构成安全权限控制。服务端须逐个接口校验身份和角色。</p></main></div></div>
</template>
<style>
.review-workspace>h1,.report-integration>h1,.extension>h1,.lab-heading h1{font-size:30px;line-height:1.35}.review-workspace>.intro,.report-integration>.intro,.extension>.intro,.lab-heading .intro{font-size:14px;line-height:1.8}.login-screen{min-height:100vh;display:grid;grid-template-columns:1.1fr 1fr}.login-story{background:#eef6f6;padding:65px 9%;display:flex;flex-direction:column;justify-content:center}.login-brand{font-size:35px;font-weight:700;margin-bottom:55px}.login-brand span{font-size:14px;color:#129ac5;margin-left:6px}.login-story h1{font-size:48px}.login-story>p:not(.eyebrow){color:#76858a;font-size:14px}.login-orbit{font-size:100px;color:#31a1b9;margin:30px 0}.login-orbit span{font-size:10px;letter-spacing:2px;display:block}.login-form{max-width:470px;width:100%;padding:65px 38px;margin:auto}.login-form h2{font-size:28px;margin:26px 0 10px}.login-form>p{color:#858b92;font-size:13px;margin-bottom:28px}.login-form label,.extension label{display:block;font-size:13px;margin:17px 0 9px}.login-form input{width:100%;border:1px solid #d8dfe2;border-radius:9px;padding:13px;font-size:14px}.password-field{display:flex;position:relative}.password-field input{padding-right:60px}.password-field button{position:absolute;right:10px;top:13px;background:none;border:0;color:#737e86;font-size:12px}.login-submit{width:100%;justify-content:center;margin:24px 0}.login-error{color:#b42b2b;font-size:12px}.demo-accounts{border-top:1px solid #eee;padding:20px 0}.demo-accounts strong{font-size:13px}.demo-accounts p{font-size:12px;color:#838b91}.demo-accounts button{display:flex;gap:16px;width:100%;padding:10px 0;border:0;background:none;text-align:left;font-size:12px}.demo-accounts span{margin-left:auto;color:#1589ac}.session-bar{display:flex;align-items:center;gap:20px;padding:11px 28px;background:#202124;color:white;font-size:12px}.session-bar span{margin-left:auto;color:#ddd}.session-bar button{background:none;border:1px solid #777;color:white;border-radius:15px;padding:5px 12px}.workspace-tabs{display:flex;align-items:center;padding:10px 28px;gap:12px;border-bottom:1px solid #ddd;background:white}.workspace-tabs button{border:0;background:none;padding:9px 15px;font-size:13px;border-radius:18px}.workspace-more{white-space:nowrap}.workspace-tabs .chosen{background:#e9f4f8;color:#1685a6}.shell aside{height:calc(100vh - 100px)}.extension{max-width:1150px;padding:30px;margin:auto}.extension .primary{margin-top:22px}.extension .el-input,.extension .el-select{width:100%}@media(max-width:700px){.login-screen{grid-template-columns:1fr}.login-story{padding:28px}.login-brand{margin-bottom:10px}.login-story h1{font-size:30px}.login-orbit{display:none}.login-form{padding:30px}.session-bar{padding:10px;gap:8px}.workspace-tabs{padding:8px;overflow:auto;white-space:nowrap}.extension{padding:20px}.login-story .eyebrow{margin-top:10px}}
</style>
<style scoped>
.session-status{min-height:100dvh;display:grid;place-content:center;text-align:center;color:#425b69}
.session-status button{padding:10px 16px;margin:4px;background:#e4f1f7;color:#126380;border-radius:8px}
.session-status{min-height:100dvh;display:grid;place-content:center;text-align:center;color:#425b69}
.session-status button{padding:10px 16px;margin:4px;background:#e4f1f7;color:#126380;border-radius:8px}

.review-pages{display:flex;gap:8px;padding:22px 3% 0}
.review-pages button{padding:9px 16px;border:1px solid #dce7ed;border-radius:8px;background:white;color:#425b69;cursor:pointer}
.review-pages button[aria-pressed=true]{background:#e4f2f7;color:#076686;font-weight:600}
.voyage-home .recent button{border:1px solid #dbe6eb;background:white;color:#17455a;border-radius:10px;padding:14px;margin-bottom:8px;cursor:pointer}
.voyage-home .recent button:hover{border-color:#1685a6}
.voyage-layout{min-height:100dvh;display:grid;grid-template-columns:230px minmax(0,1fr);background:#fafbfc;color:#172e3b}
.voyage-sidebar{position:sticky;top:0;height:100dvh;box-sizing:border-box;display:flex;flex-direction:column;padding:25px 15px 18px;background:#fff;border-right:1px solid #e1e9ed;overflow:auto}
.voyage-sidebar .voyage-brand{appearance:none;display:inline-flex;align-items:center;gap:7px;align-self:flex-start;margin:0 0 26px 5px;padding:5px 8px;background:transparent;border:0;border-radius:8px;color:#172e3b;font-size:30px;font-weight:800;line-height:1.15;letter-spacing:-.06em}
.voyage-brand i{display:block;width:7px;height:7px;border-radius:50%;background:#0e87ac}
.voyage-sidebar nav section{margin-bottom:20px}
.voyage-sidebar h2{font-size:12px;letter-spacing:.07em;color:#617682;margin:0 0 7px 12px}
.voyage-sidebar nav button{display:flex;align-items:center;gap:11px;text-align:left;padding:10px 12px;border-radius:9px;color:#425b69;width:100%;min-height:41px}
.voyage-sidebar button:hover{background:#f0f5f7}
.voyage-sidebar button[aria-current=page]{background:#e4f1f7;color:#126380;font-weight:680}
.voyage-account{margin-top:auto;padding:12px 4px 1px;border-top:1px solid #e5edf0;display:flex;gap:9px;align-items:center}
.voyage-avatar{display:grid;place-items:center;flex:0 0 30px;height:30px;border-radius:50%;background:#e6f1f5;color:#175c77;font-size:12px;font-weight:650}
.voyage-identity{min-width:0;flex:1;line-height:1.35}
.voyage-identity strong,.voyage-identity small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.voyage-identity strong{font-size:13px}.voyage-identity small{color:#647985;font-size:11px}
.voyage-sidebar .voyage-logout{appearance:none;display:grid;place-items:center;flex:0 0 32px;height:32px;border:0;border-radius:8px;background:transparent;color:#516c7a;padding:0}
.voyage-sidebar button:focus-visible{outline:2px solid #147fa5;outline-offset:2px}
.voyage-sidebar .voyage-brand:hover,.voyage-sidebar .voyage-logout:hover{background:#edf5f8}
.voyage-content{min-width:0}
.voyage-intro form{display:flex;align-items:center;flex-wrap:wrap;background:#fff;gap:8px;padding:7px;border-radius:13px;margin:24px 0 12px}.voyage-intro form input{min-width:0;flex:1 1 250px;border:none;padding:12px;font-size:15px;color:#153448}.voyage-intro form button{margin:0;background:#0b6a78;color:white}.numbers,.recent{margin-top:28px;color:#456674}.recent button{display:block;text-align:left;padding:15px 0;border-bottom:1px solid #dee9ed;width:100%}.recent h2{font-size:20px}
.voyage-home{max-width:1110px;margin:auto;padding:clamp(20px,5vw,64px);container-type:inline-size}
.voyage-intro{padding:clamp(24px,5vw,64px);border-radius:20px;background:linear-gradient(120deg,#102e42,#176582);color:white}
.voyage-intro h1{font-size:clamp(31px,5vw,54px);line-height:1.2;margin:10px 0 14px}
.voyage-intro p{color:#daedf5;line-height:1.7}
.voyage-intro button{margin-top:14px;background:white;color:#125571;border-radius:9px;padding:12px 16px;font-weight:650}
.voyage-actions{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin-top:20px}
@container (max-width:880px){.voyage-actions{grid-template-columns:repeat(2,minmax(0,1fr))}}
@container (max-width:420px){.voyage-actions{grid-template-columns:1fr}}
.voyage-actions button{display:grid;gap:9px;justify-items:start;text-align:left;border:1px solid #dfe9ed;background:white;border-radius:14px;padding:20px}
.voyage-actions button:hover{border-color:#7bb2c5}
.voyage-actions span{color:#566e7a;line-height:1.6}
.voyage-content :deep(.evidence-chat){height:100dvh}
@media(max-width:740px){.voyage-layout{grid-template-columns:120px minmax(0,1fr)}.voyage-sidebar{padding:16px 7px}.voyage-sidebar .voyage-brand{font-size:24px;margin-left:0}.voyage-avatar{display:none}.voyage-sidebar nav button{font-size:12px;padding:8px 5px;gap:5px}.voyage-sidebar nav svg{width:15px;flex-shrink:0}.voyage-home{padding:13px}.voyage-intro{padding:17px}}
</style>
