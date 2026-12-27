import markets from './brandCoverage.json'
import {summarize} from './registrations.js'
export {markets}
export const periods=code=>Object.keys(markets[code].series).sort().reverse()
export function batch(code,key){
 const {name,series}=markets[code]
 const keys=periods(code).filter(k=>k.startsWith(key)).reverse()
 if(!keys.length)return null
 const total=keys.reduce((sum,k)=>sum+series[k].total,0)
 const r=summarize(keys.map(k=>[0,series[k].rows]))
 const pct=n=>(100*n/total).toFixed(1)+'%'
 for(const b of r.ranking)b.share=b.n/total*100
 const thai=code==='TH'
 const period=thai?(key==='2026'?'2026 年 1–11 月':'2025 全年'):keys.length===1?keys[0]:keys[0]+' 至 '+keys.at(-1)+'（'+keys.length+' 期）'
 const source=thai?'evchu · 泰国 DLT':'Open EV Charts · 2026-12-15'
 const url=thai?series[key].source:'https://github.com/simonkrauter/Open-EV-Charts/blob/84eb96ab1a0d50eed63636beea70ee81f00f7adb/data/data-'+code+'.js'
 const note='已识别品牌占 '+pct(r.ev)+'，其余 '+(total-r.ev).toLocaleString()+' 辆未分配到品牌。下表按已披露数量排序，占比以来源纯电总量为分母，可能低于真实份额。'
 return {name,period,total,known:r.ev,ranking:r.ranking,models:r.models,source,url,note,pct,keys,
  refs:keys.map(k=>k+' · '+series[k].source),unit:['US','CN','AU'].includes(code)?'销量':'注册量'}
}
