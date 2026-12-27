<script setup>
import {computed,ref} from 'vue'

const props=defineProps({country:String,form:Object,documents:Array,schedule:Object})
const investment=computed(()=>props.form.business==='当地生产投资')
const car=computed(()=>props.form.type==='vehicle')
const has=id=>props.documents.some(d=>d.source_id===id && d.version===1 && !d.historical && (d.key_points||d.note?.text))
const mit=computed(()=>has('BOI-GUIDE-2026-MIT'))
const tests=computed(()=>{
 const rows=[]
 if(has('BOI-GUIDE-2026-EV-STANDARDS'))rows.push(
  ['电驱安全','UN R100','对应车型的电驱安全试验报告'],
  ['制动系统','UN R13H','ABS、ESC 配置与制动试验报告'],
  ['正面 / 侧面碰撞','UN R94 / R95','正碰与侧碰试验报告'])
 if(has('TH-DLT-EV-TYPE-2565'))rows.push(['M1 电驱系统','泰国陆运厅型式批准','车型版本、系统批准证及生产一致性资料'])
 if(has('TISI-3026-LICENCE-INDEX'))rows.push(['电气安全','TIS 3026-2563（一般标准）','技术文件与试验记录，不能替代车型批准'])
 if(has('ID-PM23-TYPE'))rows.push(['车型试验','车架、电机识别','车架编号、电机编号及型号'])
 if(has('ID-PM87-BEV'))rows.push(['纯电附加试验','电池与充电检查','电池性能证明、充电指示器测试记录'])
 if(has('ID-POLRI-CBU-2021'))rows.push(['首次登记','BPKB / STNK','车型登记凭证、SUT、SRUT 和海关进口证明'])
 return rows
})
const materials=computed(()=>{
 const product={
  vehicle:['车型配置、座位数和动力参数','车型试验报告与批准文件'],
  battery:['电芯、模组或电池包的规格与用途','安全测试资料与运输条件说明'],
  parts:['零件明细、拆解程度与装箱方案','装配工序及责任方说明']
 }[props.form.type]
 const items=investment.value
  ? ['投资主体、选址及计划产能','本地生产工序与投产时间表',...product,'供应商、原料产地和采购金额']
  : [...product,'商业发票与装箱单','运输单据与保险凭证','申请协定优惠时的原产证明']
 if(mit.value)items.push('申请本地零部件激励的 MiT 证明')
 if(has('ID-TRADE-API-2025'))items.push('进口方 NIB 及对应 API 资格资料')
 if(has('ID-POLRI-CBU-2021'))items.push('整车登记用 SUT、SRUT 与海关进口证明')
 return items
})
const checked=ref([])
const next=computed(()=>{
 if(investment.value)return mit.value?'先按供应商拆分原料采购金额，再核对本地原料比例和 MiT 证明。':'先列出本地工序和进口件，分别核算建厂与进口成本。'
 if(!car.value)return props.form.type==='battery'?'先确认电池形态和运输方式，单独核对税目及承运条件。':'先确认分批装运及当地装配方式，再判断按成套还是分件申报。'
 if(has('ID-TRADE-API-2025'))return '计划在印尼转售时，先确认进口方的 NIB 是否载明 API-U 资格。'
 if(props.schedule)return props.form.document==='available'?'把原产证明、车型和运输路线交给进口方，确认能否按协定申报。':'先向车厂确认能否提供原产证明，报价暂不计入协定优惠。'
 return '请进口方按车型和预计申报日期查询当地税目、税率及登记要求。'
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
 <div class="lead"><b>优先办理</b><span>{{next}}</span></div>
 <section v-if="schedule" class="block">
  <div class="head"><h3>单车进口关税测算</h3><span class="tag">2022 年历史税表 · 非现行报价</span></div>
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
 </section>
 <section v-if="mit||has('BOI-REFRESH-2025')" class="block">
  <h3>投资激励与时间节点</h3>
  <div class="figures">
   <div v-if="mit"><span>本地原料价值占比 · 额外激励</span><strong>≥ 40%</strong></div>
   <div v-if="mit"><span>额外激励申请截止</span><strong>2026 年最后工作日</strong></div>
   <div v-if="has('BOI-REFRESH-2025')"><span>EV3.5 本地产车登记期限</span><strong>2028 年 1 月</strong></div>
  </div>
  <p v-if="mit">MiT 证明须在免税期届满前提交，最晚不超过 2027 年最后一个工作日。</p>
 </section>
 <div class="work">
  <section v-if="tests.length" class="block">
   <h3>{{investment?'投资项目与上市要求':'车型准入与登记'}}</h3>
   <div class="test" v-for="[name,rule,proof] of tests" :key="name">
    <b>{{name}}</b><div><strong>{{rule}}</strong><p>{{proof}}</p></div>
   </div>
  </section>
  <section class="block">
   <div class="head"><h3>材料准备清单</h3><b data-progress>{{checked.length}} / {{materials.length}}</b></div>
   <progress :value="checked.length" :max="materials.length" aria-label="材料准备进度"/>
   <label v-for="item in materials" :key="item" class="item"><input type="checkbox" :value="item" v-model="checked"><span>{{item}}</span></label>
   <p>仅供自查，切换条件或离开页面后重置。</p>
  </section>
 </div>
</div>
</template>
<style scoped>
.plan{display:grid;gap:16px;margin:16px 0;font-size:14px;color:#183749}
.lead,.head,.price,.item{display:flex;align-items:center;gap:12px}
.lead{padding:13px 18px;border-radius:9px;background:#e3f2f6}
.lead b,.head b,.price button{color:#036981;white-space:nowrap}
.block{border:1px solid #dce6eb;border-radius:12px;background:#fff;padding:18px 22px;min-width:0}
.head{justify-content:space-between;flex-wrap:wrap}
.plan h3{margin:0;font-size:17px}
.plan p{font-size:13px;color:#516979;margin:6px 0 0}
.plan [role=alert]{color:#973c0b}
.tag{font-size:13px;color:#8c5014;background:#fff4e5;padding:3px 9px;border-radius:5px}
.price{margin-top:14px;flex-wrap:wrap}
.price input,.price button{border:1px solid #bfd1da;background:#fff;border-radius:7px;font:inherit;padding:7px 12px}
.price input{width:175px;font-variant-numeric:tabular-nums}
.price button{cursor:pointer;background:#f5fafb}
.price button:hover{background:#e3f2f6}
.figures,.work{display:grid;gap:14px;grid-template-columns:repeat(3,minmax(0,1fr))}
.figures{margin:14px 0 10px;gap:1px;border-radius:9px;overflow:hidden;background:#dae7ed}
.figures>div{padding:12px 16px;background:#f4f8fa;color:#426074;font-size:13px}
.figures strong{display:block;color:#183749;font-size:clamp(18px,1.55vw,24px);font-variant-numeric:tabular-nums}
.figures .delta{background:#e2f3f3}
.delta strong{color:#016966}
.work{grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr))}
.item{cursor:pointer;padding:5px 0;line-height:1.5}
.item input{flex:none;width:16px;height:16px;accent-color:#076984;margin:0}
.item input:checked+span{color:#50726a;text-decoration:line-through}
progress{width:100%;height:6px;accent-color:#076984;margin:10px 0}
.test{display:grid;grid-template-columns:30% 1fr;gap:8px;border-top:1px solid #e3ebef;padding:10px 0;margin-top:8px}
.test p{margin:2px 0 0}
.test strong{font-weight:600;color:#066681}
</style>
