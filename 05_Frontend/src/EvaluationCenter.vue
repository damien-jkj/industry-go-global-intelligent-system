<script setup>
import {computed,ref,onMounted} from 'vue'
import {api,backendMode} from './api'
const version=ref('academic-admission-v6'),tab=ref('盲标'),busy=ref(false),error=ref(''),note=ref('')
const data=ref(null),paper=ref(null),index=ref(0),message=ref('')
const result=computed(()=>data.value?.result),actual=computed(()=>result.value?.actual)
const errors=computed(()=>data.value?.completed.filter(p=>!!p.label!==(p.decision==='auto_publish'))||[])
const names={method:'研究方法',traceability:'书目可追溯性',applicability:'适用性',authority:'来源可追溯性',bibliography:'书目',evidence:'摘要证据',clarity:'研究明确度',relevance:'相关性',freshness:'时效性',consistency:'多源一致性',summary_quality:'忠实度',completeness:'完整性'}
const metrics={precision:'精确率',recall:'召回率',F1:'F1',accuracy:'准确率',rate:'自动入库率'}
const pct=x=>x==null?'—':(100*x).toFixed(1)+'%'
const params=()=>({params:{version:version.value}})
async function work(fn){
 if(busy.value)return
 busy.value=true;error.value='';message.value=''
 try{await fn()}catch(e){error.value=typeof e.response?.data?.detail==='string'?e.response.data.detail:'加载或提交未确认，请刷新核对。'}finally{busy.value=false}
}
async function next(){
 paper.value=null;note.value=''
 if(!data.value.pending.length)return
 index.value%=data.value.pending.length
 paper.value=(await api.get('/evaluation/paper/'+data.value.pending[index.value],params())).data
}
async function load(){
 data.value=null;paper.value=null
 data.value=(await api.get('/evaluation',params())).data
 await next()
}
function submit(label){
 const id=paper.value.id
 work(async()=>{
 await api.post('/evaluation/paper/'+id,{label,note:note.value},params())
 message.value='标注已保存';await load()
 })
}
onMounted(()=>{if(backendMode)work(load)})
</script>
<template>
<div class="evlab">
<header><div><h1>论文审核评测</h1><p>用人工盲标核对论文的历史入库决定。这里不调用模型，也不评估问答或报告的准确性。</p></div>
<div><select aria-label="审核规则版本" v-model="version" :disabled="busy" @change="index=0;work(load)"><option value="academic-admission-v6">V6 · 双模型 ≥ 65</option><option value="academic-admission-v5">V5 · 双模型 ≥ 70</option><option value="academic-admission-v4">V4 · 单模型 > 60</option></select>
<button :disabled="busy||!backendMode" @click="work(load)">刷新</button></div></header>
<p v-if="!backendMode">需要连接后端才能评估真实评分记录。</p>
<p role="alert" v-if="error">{{error}}</p>
<p role="status">{{busy?'处理中…':message}}</p>
<template v-if="data">
<p>回放门槛为 {{data.inclusive?'≥':'>'}} {{data.threshold}} 分，保留风险拦截。历史结果沿用当时的实际决定。</p>
<p v-if="!data.pending.length&&!data.completed.length">该版本暂无与当前原文匹配的完整评分，暂时无法评测。可切换历史版本，或到数据采集任务检查论文审核记录。</p>
<template v-else>
<nav><button v-for="t in ['盲标','评估结果','阈值实验','消融实验','误判复盘']" :key="t" :class="{on:tab===t}" @click="tab=t">{{t}}</button></nav>
<p>已标注 {{data.completed.length}} / {{data.pending.length+data.completed.length}} 篇 · 可直接入库 {{data.completed.filter(x=>x.label).length}} 篇 · 需人工处理 {{data.completed.filter(x=>!x.label).length}} 篇</p>
<progress :value="data.completed.length" :max="data.pending.length+data.completed.length||1"></progress>
<template v-if="tab==='盲标'">
<section v-if="paper"><small>{{paper.countries?.join(' / ')}} · 发表时间 {{paper.published}}</small>
<h2>{{paper.title}}</h2><a v-if="/^https?:\/\//i.test(paper.url)" :href="paper.url" target="_blank" rel="noopener noreferrer">核对来源 ↗</a>
<div class="pair"><article><h3>原始摘要</h3>{{paper.abstract}}</article><article><h3>待评中文摘要</h3>{{paper.summary}}</article></div>
<p>请检查业务相关性、关键数字、研究对象和结论边界。存在失实、重复或无法核实时选“需人工处理”。每条评分仅接受一份团队标签，提交后锁定，不影响资料库。</p>
<textarea aria-label="判断依据" v-model="note" maxlength="400" placeholder="判断依据（可选）"></textarea>
<button class="on" :disabled="busy" @click="submit(1)">可直接入库</button><button :disabled="busy" @click="submit(0)">需人工处理</button>
<button :disabled="busy||data.pending.length<2" @click="index++;work(next)">跳过此篇</button>
</section><p v-else-if="!data.pending.length">当前版本已全部标注，可查看评估结果。</p></template>
<p v-else-if="!result">请先完成至少一篇盲标。未标注资料不计入统计。</p>
<template v-else>
<p>仅反映已标注样本。缺少正例或负例时请补充标注。分母为零显示“—”。实验不改变线上规则。</p>
<section v-if="tab==='评估结果'">
<h2>历史分流表现</h2><div class="cards"><div v-for="(n,k) in metrics" :key="k">{{n}}<strong>{{pct(actual[k])}}</strong></div></div>
<h3>混淆矩阵 · 篇</h3>
<table><thead><tr><th>系统判断</th><th>人工允许入库</th><th>人工要求复核</th></tr></thead>
<tbody><tr><th>自动入库</th><td class="ok">TP · {{actual.TP}}</td><td class="bad">FP · {{actual.FP}}</td></tr>
<tr><th>转人工</th><td class="bad">FN · {{actual.FN}}</td><td class="ok">TN · {{actual.TN}}</td></tr></tbody></table>
<p>自动入库的 {{actual.TP+actual.FP}} 篇中，有 {{actual.FP}} 篇被人工判定需要复核。另有 {{actual.FN}} 篇可直接入库的论文被转交人工。</p>
</section>
<section v-else-if="tab==='误判复盘'"><h2>判断不一致 · {{errors.length}} 篇</h2>
<article v-for="p in errors" :key="p.id"><b>{{p.label?'漏放 FN':'误放 FP'}} · {{p.title}}</b><p>综合评分 {{p.score}} 分 · {{p.reason}}</p><p>{{p.actor}} · {{p.note||'未填写理由'}}</p></article></section>
<section v-else><h2>{{tab}}</h2>
<p>{{tab==='阈值实验'?'按历史得分重放不同门槛，保留原有风险拦截。':'每次移除一个有数据的维度，其余权重按比例放大，保留原有风险拦截。仅检验权重影响。'}} 蓝条表示 F1，当前历史基准为 {{pct(actual.F1)}}。</p>
<div class="scroll"><table><thead><tr><th>{{tab==='阈值实验'?'分数线':'移除维度'}}</th><th v-for="n in metrics" :key="n">{{n}}</th><th>误放</th></tr></thead>
<tbody><tr v-for="r in (tab==='阈值实验'?result.thresholds:result.ablation)" :key="r.t??r.key">
<th>{{r.t??names[r.key]??r.key}}<span v-if="r.t===data.threshold"> · 基准</span></th><td v-for="(n,k) in metrics" :key="k" :style="k==='F1'?{background:'linear-gradient(to right,#cceaf5 '+100*r.F1+'%,transparent 0)'}:{}">{{pct(r[k])}}</td><td>{{r.FP}}</td></tr></tbody></table></div></section>
</template></template></template></div></template>
<style scoped>
.evlab{max-width:1180px;margin:36px auto;padding:0 24px 50px;color:#18364a;line-height:1.65;overflow-wrap:anywhere}
header,nav,.cards{display:flex;align-items:center;flex-wrap:wrap;gap:8px}header{justify-content:space-between}h1,h2,h3,p{margin:8px 0 14px}p,small{color:#587080;font-size:14px}
button,select,textarea{font:inherit;border:1px solid #ccdae1;background:white;color:inherit;border-radius:9px;padding:8px 15px;margin:4px 5px 4px 0;cursor:pointer}button.on{background:#155a76;color:white}button:disabled{opacity:.5}textarea{width:100%;box-sizing:border-box;cursor:text}
progress{width:100%;height:9px;accent-color:#14799a}section{border:1px solid #dae5eb;border-radius:16px;padding:22px;margin-top:16px}
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,350px),1fr));gap:16px;margin:18px 0}article,.cards div{background:#f4f8fa;border-radius:12px;padding:16px;margin-bottom:8px;white-space:pre-wrap}.pair article{max-height:420px;overflow:auto}.cards div{flex:1;min-width:105px}.cards strong{display:block;font-size:25px}.scroll{overflow:auto}table{width:100%;border-collapse:collapse}th,td{text-align:center;padding:12px;border-bottom:1px solid #e0e8ec}th{font-weight:600}.scroll table{min-width:670px}.ok{background:#e4f5f0}.bad{background:#fff1e4}[role=alert]{color:#ad4123}
</style>
