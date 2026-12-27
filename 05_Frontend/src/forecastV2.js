import {money} from './trade'
export const tasks={
 delta:{title:'全球进口增量',period:'2026 年 7 月至 2027 年 6 月'},
 growth:{title:'全球进口增速',period:'2026 年 7 月至 2027 年 6 月'},
 china:{title:'中国来源进口增量',period:'2026 全年'}
}
export function formatValue(k,v,driver=false){
 return (v>0?'+':'')+(k==='growth'?(100*v).toFixed(2)+(driver?' 个百分点':'%'):money(v))
}
export function driverName(k){
 if(k.startsWith('lag'))return '距窗口末第 '+k.slice(3)+' 个月占比'
 if(/^q\d$/.test(k))return '窗口第 '+k[1]+' 季度占比'
 return ({size_m:'进口规模',log_size:'对数规模',cv:'月度波动',peak:'峰值占比',trough:'低谷占比',momentum:'季度动量',half:'半年动量',last:'最近一期指标',active:'活跃月数',month:'截止月份',trend:'三年趋势',vol:'年度波动',cn_m:'中国来源金额',share:'中国来源占比',share_change:'占比变化',cn_delta:'中国来源增量'})[k]||k
}
export function scenarioText(report){
 if(!report.predictions)return ''
 const lines=['本地模型情景 V2（不参与当前排名）','三种回归模型取均值，各任务独立预测。缺报不填零。']
 for(const [k,t] of Object.entries(tasks)){
  lines.push(t.title+' · '+t.period+'，相较前 12 个月')
  lines.push(report.items.map(r=>r.name+' '+(report.predictions[k].rows[r.code]?formatValue(k,report.predictions[k].rows[r.code].value):'未覆盖')).join('　'))
 }
 return lines.join('\n')
}
