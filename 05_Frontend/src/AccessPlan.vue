<script setup>
import RateVerification from './RateVerification.vue'
import {computed,ref} from 'vue'

const props=defineProps({country:String,form:Object,documents:Array,schedule:Object,coverage:Object})
const investment=computed(()=>props.form.business==='当地生产投资')
const car=computed(()=>props.form.type==='vehicle')
const has=id=>props.documents.some(d=>d.source_id===id && d.version===1 && !d.historical && (d.key_points||d.note?.text))
const mit=computed(()=>has('BOI-GUIDE-2026-MIT'))
// Each row connects a business check to a document and the party to ask.
// Include only the scenario's matching, original-version reference notes.
const materials=computed(()=>{
 const rows=[]
 if(investment.value){
  rows.push(['项目范围','投资主体、选址及计划产能','项目负责人'],
            ['本地生产','当地工序与投产时间表','生产部门'])
  if(mit.value)rows.push(['本地采购','分供应商的原料产地、金额和泰国制造证明（MiT）','采购部门'])
  else rows.push(['成本拆分','当地采购与进口零件明细','采购部门'])
 }
 if(car.value){
  rows.push(['车型识别','具体配置、座位数和动力参数','车厂'])
  const baseCount=rows.length
  if(has('BOI-GUIDE-2026-EV-STANDARDS'))rows.push(
   ['电驱安全','UN R100 电驱安全试验报告','车厂或检测机构'],
   ['制动性能','防抱死和车身稳定系统配置、UN R13H 试验报告','车厂或检测机构'],
   ['碰撞安全','正面碰撞 UN R94、侧面碰撞 UN R95 试验报告','检测机构'])
  if(!investment.value && has('TH-DLT-EV-TYPE-2565'))rows.push(
   ['电驱型式批准','对应车型的批准文件（TIS 3026-2563 或 UN R100 第 02 系列及以上适用版本）','车厂认证部门'],
   ['生产一致性','批准文件与量产车配置一致的证明','车厂质量部门'])
  else if(has('TISI-3026-LICENCE-INDEX'))rows.push(['泰国标准','对照 TIS 3026-2563 的电驱技术文件','车厂认证部门'])
  if(has('ID-PM23-TYPE'))rows.push(['车型试验','车架编号、电机编号与型号','车厂'])
  if(has('ID-PM87-BEV'))rows.push(['纯电附加试验','电池性能证明、充电指示器测试记录','车厂或检测机构'])
  if(has('ID-POLRI-CBU-2021'))rows.push(['首次登记','车型登记凭证、车型试验证书（SUT）、单车登记证书（SRUT）与海关进口证明','印尼进口商'])
  if(rows.length===baseCount)rows.push(['车型准入','车型试验报告与当地批准文件清单','车厂及当地合作方'])
 }else if(props.form.type==='battery'){
  rows.push(['电池归类','电芯、模组或电池包的规格与用途','供应商'],['运输安全','安全测试资料及拟用运输方式的承运条件','供应商与承运人'])
 }else{
  rows.push(['散件归类','零件明细、拆解程度和分批装箱方案','供应商'],['装配条件','装配工序与责任方说明','当地装配厂'])
 }
 if(!investment.value){
  if(has('ID-TRADE-API-2025'))rows.push(['转售资格','企业识别号（NIB）载明的一般进口商资格（API-U）','印尼进口商'])
  rows.push(['申报货值','商业发票与装箱单','出口方'],['运输费用','运输单据及适用的保险凭证','货代或保险公司'],
   ['申请协定优惠',props.form.document==='available'?'本批原产证明与实际货物、运输路线的核对记录':'与本批货物匹配的协定原产证明','出口方与进口商'])
 }
 return rows
})
const checked=ref([])
const next=computed(()=>{
 if(investment.value)return mit.value
  ? ['先判断能否申请额外激励','请采购部门核算本地原料价值占比，再向泰国投资促进委员会确认申请期限。']
  : ['先明确本地生产范围','请生产部门列出当地工序，采购部门按进口件和本地件分别估算成本。']
 if(!car.value)return props.form.type==='battery'
  ? ['电池需单独归类','向供应商确认电池形态与用途，再请承运人确认运输要求。']
  : ['先确定散件申报方式','将分批装箱清单及装配方案交给报关方，确认按成套还是分件申报。']
 if(has('ID-TRADE-API-2025'))return [
  '优先接洽有整车转售经验的印尼进口商',
  '当地转售要先看进口资格。筛选能提供一般进口商资格（API-U）和车辆登记方案的渠道。',
  '若对方只有生产自用资格（API-P），先暂停转售洽谈。资格和登记路径明确后，再比较落地成本。']
 if(has('TH-DLT-EV-TYPE-2565'))return [
  '值得先接洽能办理车型批准的泰国进口商',
  '至少四轮、含驾驶员不超过 9 座的 M1 乘用车，进口试销也要核对电驱系统型式批准。',
  '车厂能提供覆盖拟售配置的批准文件时，再比较渠道报价。若缺少文件，先让进口商估算补测费用和周期。']
 return ['先核实车型准入，再决定是否接洽渠道','请车厂整理车型参数和试验报告，按目的地查询批准和登记条件。']
})
const thai=props.country==='泰国'
const currency=thai?'泰铢':'印尼盾'
const example=thai?'500000':'500000000'
const price=ref('')
const amount=computed(()=>{
 const input=price.value.trim()
 if(!/^(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?$/.test(input))return null
 const n=Number(input.replaceAll(',',''))
 return n>0 && n<=1e12?n:null
})
const fmt=new Intl.NumberFormat('zh-CN',{maximumFractionDigits:2})
const money=rate=>amount.value===null?'—':fmt.format(Math.round(amount.value*rate)/100)
const diff=computed(()=>Math.abs(props.schedule.ordinary.percent-props.schedule.acfta.percent))
</script>
<template>
<div class="plan">
 <div class="lead">
  <strong>{{next[0]}}</strong>
  <span>{{next[1]}}</span>
  <p v-if="next[2]">{{next[2]}}</p>
 </div>
 <slot v-if="schedule" name="classification">
  <p v-if="coverage" class="wto">
   <a href="https://ttd.wto.org/en/api-docs/ttd-standard" target="_blank" rel="noopener noreferrer">WTO 税则通知 ↗</a>
   · {{coverage.latest_year?'最近收录 '+coverage.latest_year+' 年':'暂无已通知年份'}}<template v-if="coverage.target_year&&coverage.target_flag!=='Yes'">，未确认 {{coverage.target_year}} 年覆盖</template>。仅说明国家年度覆盖，不能确定本车税率。
   <small>{{coverage.stale?'上次成功同步':'同步'}} {{coverage.checked}}</small>
  </p>
 </slot>
 <details v-if="schedule?.verification" class="block quote">
  <summary>已有询盘，核对进口税率与报价</summary>
  <div class="head"><h3>报价前还需确认进口税率</h3>
   <a :href="schedule.verification.portal_url" target="_blank" rel="noopener noreferrer">{{schedule.verification.portal}} ↗</a>
  </div>
  <p class="codes">候选税号（2022 年税表）<span v-for="c in schedule.codes" :key="c.code">　<b>{{c.code.replaceAll('.','')}}</b> {{c.description}}</span></p>
  <p>{{form.document==='available'?'已有原产文件，需确认协定资格。':'原产资格未确认，先按无优惠方案询价。'}}</p>
  <RateVerification compact :guide="schedule.verification"/>
 </details>
 <section v-if="mit||has('BOI-REFRESH-2025')" class="block">
  <h3>投资激励与时间节点</h3>
  <div class="figures">
   <div v-if="mit"><span>本地原料价值占比 · 额外激励</span><strong>≥ 40%</strong></div>
   <div v-if="mit"><span>额外激励申请截止</span><strong>2026 年最后工作日</strong></div>
   <div v-if="has('BOI-REFRESH-2025')"><span>EV3.5 本地产车登记期限</span><strong>2028 年 1 月</strong></div>
  </div>
  <p v-if="mit">40% 仅适用于该项额外激励。泰国制造证明（MiT）须在免税期满前提交，最迟为 2027 年最后一个工作日。</p>
 </section>
 <details class="block materials">
  <summary>材料准备清单<b data-progress>{{checked.length}} / {{materials.length}}</b></summary>
  <progress :value="checked.length" :max="materials.length" aria-label="材料准备进度"/>
  <table aria-label="材料准备清单">
   <thead><tr><th scope="col">核对事项</th><th scope="col">准备什么</th><th scope="col">找谁获取</th></tr></thead>
   <tbody>
    <tr v-for="[topic,item,owner] in materials" :key="topic">
     <th scope="row"><label class="item"><input type="checkbox" :aria-label="item" :value="item" v-model="checked"><span>{{topic}}</span></label></th>
     <td>{{item}}</td><td>{{owner}}</td>
    </tr>
   </tbody>
  </table>
  <p>仅供自查，切换条件或离开页面后重置。</p>
 </details>
 <details v-if="schedule" class="block cost">
  <summary>按 2022 年历史税表试算单车关税<span class="tag">不用于当前报价</span></summary>
  <p>候选税目 {{schedule.codes.map(c=>c.code).join(' / ')}}　·　仅计算进口关税，不含其他税费</p>
  <div class="price">
   <label for="access-price">计税价格（{{currency}} / 辆）</label>
   <input id="access-price" v-model="price" inputmode="decimal" placeholder="输入金额" maxlength="24" :aria-invalid="!!price&&amount===null">
   <button type="button" @click="price=example">试算 {{fmt.format(+example)}} {{currency}}</button>
  </div>
  <p v-if="price&&amount===null" role="alert">请输入大于 0 且不超过 1 万亿的金额，最多两位小数。</p>
  <div class="figures">
   <div v-for="[key,title] in [['ordinary','一般税表'],['acfta','中国—东盟协定']]" :key="key">
    <span>{{title}} · {{schedule[key].percent}}%</span>
    <strong>{{money(schedule[key].percent)}}</strong>
   </div>
   <div class="delta"><span>关税差额（{{currency}} / 辆）</span><strong>{{money(diff)}}</strong></div>
  </div>
  <p>{{diff?'两种情景相差 '+diff+' 个百分点。取得原产证明后仍需确认协定资格。':'两份历史税表税率相同，按此比较没有关税差额。'}}</p>
 </details>
</div>
</template>
<style scoped>
.plan{display:grid;gap:16px;margin:16px 0;font-size:14px;color:#183749}
.head,.price,.item{display:flex;align-items:center;gap:12px}
.lead{padding:13px 18px;border-radius:9px;background:#e3f2f6}
.lead strong{display:block;color:#065f76;font-size:16px;margin-bottom:4px}
.head b,.price button{color:#036981;white-space:nowrap}
.block{border:1px solid #dce6eb;border-radius:12px;background:#fff;padding:18px 22px;min-width:0}
.head{justify-content:space-between;flex-wrap:wrap}
.plan h3{margin:0;font-size:17px}
.plan p{font-size:13px;color:#516979;margin:6px 0 0}
.quote a{font-weight:600;color:#086885;text-decoration:none}
.quote a:hover{text-decoration:underline}
.plan .codes{color:#203f51;font-size:14px}
.plan .wto{font-size:12px}
.wto small{font-size:inherit;margin-left:6px}
.plan [role=alert]{color:#973c0b}
details.block{padding:0 18px}
details.block[open]{padding-bottom:16px}
details.block summary{cursor:pointer;color:#086885;font-weight:600;padding:11px 0}
details.block summary::marker{font-size:12px}
.materials summary b{margin-left:12px;font-variant-numeric:tabular-nums}
.plan .lead p{font-size:14px;color:#25475c}
.plan p.wto{margin:0}
.tag{margin-left:14px;font-weight:400;font-size:13px;color:#8c5014;background:#fff4e5;padding:3px 9px;border-radius:5px}
.price{margin-top:14px;flex-wrap:wrap}
.price input,.price button{border:1px solid #bfd1da;background:#fff;border-radius:7px;font:inherit;padding:7px 12px}
.price input{width:175px;font-variant-numeric:tabular-nums}
.price button{cursor:pointer;background:#f5fafb}
.price button:hover{background:#e3f2f6}
.figures{display:grid;gap:14px;grid-template-columns:repeat(3,minmax(0,1fr))}
.figures{margin:14px 0 10px;gap:1px;border-radius:9px;overflow:hidden;background:#dae7ed}
.figures>div{padding:12px 16px;background:#f4f8fa;color:#426074;font-size:13px}
.figures strong{display:block;color:#183749;font-size:clamp(18px,1.55vw,24px);font-variant-numeric:tabular-nums}
.figures .delta{background:#e2f3f3}
.delta strong{color:#016966}
.plan table{width:100%;text-align:left;border-collapse:collapse;table-layout:fixed;font-size:14px}
.plan th,.plan td{padding:8px 12px;border-bottom:1px solid #e3ebef;text-align:left}
.plan thead th{background:#f1f7f9;color:#486573;font-size:13px}
.plan th:first-child{width:24%}
.plan th:last-child{width:22%}
.plan td:last-child{color:#526779}
.item{cursor:pointer;line-height:1.5;gap:8px}
.item input{flex:none;width:16px;height:16px;accent-color:#076984;margin:0}
.item input:checked+span{color:#50726a;text-decoration:line-through}
progress{width:100%;height:6px;accent-color:#076984;margin:10px 0}
</style>
