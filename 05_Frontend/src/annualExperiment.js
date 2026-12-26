import data from './annualExperiment.json'
import {money,percent} from './trade'
const labels={imports_m:'进口规模',log_size:'进口额对数',growth_1y:'一年对数增速',growth_3y:'三年平均对数增速',volatility:'增长波动',acceleration:'增速变化',delta_m:'进口增量',china_m:'中国来源金额',share:'中国来源占比',share_change:'中国占比变化',china_delta_m:'中国来源增量',region_rank:'区域规模分位'}
export function experiment(study){
 if(study?.plan.year!==2025||study.version!==data.version)return null
 const rows=study.items.filter(r=>data.markets[r.code]).map(({code,name,total})=>{
  const {delta,drivers}=data.markets[code]
  return {code,name,total,delta,drivers:drivers.map(([k,v])=>[labels[k]||k,v])}
 })
 if(!rows.length)return null
 const m=data.metrics[data.model],b=data.metrics.size
 return {rows,note:'2025 年全球独立测试中，模型与规模基线的前五命中率分别为 '+percent(m.hit*100)+' 和 '+percent(b.hit*100)+'，NDCG@5 分别为 '+m.ndcg.toFixed(3)+' 和 '+b.ndcg.toFixed(3)+'。仅供研究。'}
}
export function experimentText(x){
 if(!x)return ''
 return ['2026 年进口额增量情景（LightGBM 离线实验，不参与排名）','仅列本次候选中与训练快照匹配的市场。采用截至 2025 年的年度数据。',...x.rows.map(r=>r.name+'　预计变化 '+money(r.delta)+'　主要模型贡献项 '+r.drivers.map(d=>d[0]).join('、')),x.note].join('\n')
}
