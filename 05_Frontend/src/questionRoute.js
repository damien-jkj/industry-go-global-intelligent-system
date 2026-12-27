import {money,growthText} from './trade.js'
import catalog from './globalMarkets.json' with {type:'json'}

// Keep large brand datasets lazy. Include archived markets outside the trade catalog.
const brandMarkets=new Set('中国 丹麦 以色列 保加利亚 克罗地亚 冰岛 匈牙利 卢森堡 塞浦路斯 奥地利 巴西 希腊 德国 意大利 拉脱维亚 挪威 捷克 斯洛伐克 斯洛文尼亚 新加坡 比利时 法国 波兰 泰国 澳大利亚 爱尔兰 爱沙尼亚 瑞典 瑞士 立陶宛 罗马尼亚 美国 芬兰 英国 荷兰 葡萄牙 西班牙 马来西亚 马耳他'.split(' '))
const marketNames=[...new Set([...Object.values(catalog).map(item=>item.name),...brandMarkets])]
export function registrationCountry(text,fallback=''){
 const q=text.replaceAll('印尼','印度尼西亚').replace(/(?:美国)?加州/g,'美国')
 const matches=marketNames.filter(name=>q.includes(name))
 const unique=matches.filter(name=>!matches.some(other=>other!==name&&other.includes(name)))
 return unique.length===1?unique[0]:matches.length?'':fallback
}

// Route narrow data questions only. Policy and mixed questions need evidence retrieval.
export function routeQuestion(text, country, previous, override=''){
 if(override)return override
 const q=text.trim()
 if(/关税|进口税|准入|上牌|许可|政策|法规|认证|清关|补贴|价格|销量|供需|售后/.test(q))return ''
 if(/(?:推荐|筛选|选出|优先调研|优先进入|值得进入).{0,16}(?:国家|市场)|(?:市场|国家).{0,12}(?:优先进入|值得进入|优先调研)|市场机会评估|排名解读|哪些市场值得|调研优先级/.test(q))return 'advice'
 const market=registrationCountry(q,country)
 // Thai model registrations by month/quarter use the backend DLT data.
 if(brandMarkets.has(market)&&!/进口|为什么|建议|预测|风险/.test(q)&&
   (/品牌(?:排名|份额|注册|占比|集中度)|哪个品牌|哪些品牌|车型排名|HHI|CR[35]/i.test(q)||
    (market!=='泰国'&&/登记量|注册量|纯电注册|品牌数据/.test(q))))return 'registration'
 if(/进口额|进口规模|进口总额|中国来源占比|中国来源份额|进口排名/.test(q)&&!/原因|为什么|建议|风险|分析|预测/.test(q))return 'trade'
 if(/^(?:那|那么|换成)?(?:[\u4e00-\u9fff]{1,6}|20\d\d年?)呢[?？]?$/.test(q)){
  if(previous==='registration'&&(brandMarkets.has(registrationCountry(q))||/20\d\d/.test(q)))return previous
  if(previous==='trade'&&!/电池|渠道|成本|利润/.test(q))return previous
 }
 return ''
}

// Only short, unqualified follow-ups inherit the previous selection. A new
// region, year, country or other screening criteria must get a fresh plan.
export function previousRanking(text,previous){
 if(previous?.state!=='done'||!previous.result?.study?.items?.length)return
 if(/^(?:(?:针对|基于)?(?:这批|这些|上述|刚才的)(?:候选)?市场[，, ]*)?(?:那|那么)?(?:下一步(?:应该|该)?(?:怎么做|做什么|怎么推进|如何推进)?|接下来怎么做|如何落地|怎么落地|(?:请)?(?:给出|给我)?(?:具体的?)?行动建议)[呢吗？?！!。]*$/.test(text.trim()))return previous.result.study
}

export function rankingSummary(study){
 const {items,plan,eligible,version}=study
 const conclusion=study.comparison||(items.length?'优先调研'+items.map(r=>r.name).join('、')+'。':'没有市场符合当前筛选条件。')
 const rationale=items.map(r=>r.rank+'. '+r.name+' '+r.score+' 分，进口额 '+money(r.total)+'，同比 '+growthText(r.growth)+'，三年复合增速 '+growthText(r.cagr)+'，中国来源占比 '+(r.share*100).toFixed(1)+'%。').join('\n')
 return {study,version,tools:[],model_used:false,rankingText:rationale,
  scope_note:plan.year+' 年 · '+plan.region+' · '+plan.profile+'偏好 · 最低进口额 '+plan.minimum.toLocaleString()+' 美元 · '+eligible+' 个可比市场',
  assessment:{basis:'trade',source_ids:[],conclusion,rationale:items.length?'综合评分最高的市场是'+items[0].name+'。':'可尝试扩大地区范围或降低最低进口额。',
  limitations:['按纯电乘用车进口数据计算调研顺序，不能据此推断销量或利润。']}}
}

export function recoverRanking(detail,version){
 const {study,code,stage}=detail||{}
 if(stage!=='市场解读'||!study?.items?.length||!study.plan||!study.version||
    (version&&version!==study.version))return null
 const reason={MODEL_TIMEOUT:'AI 解读超时',MODEL_RESPONSE_INVALID:'AI 解读未通过校验',MODEL_OUTPUT_TRUNCATED:'AI 解读未完整返回'}[code]
 if(!reason)return null
 return {...rankingSummary(study),model_attempted:true,
  notice:reason+'。以下仅展示本次筛选的本地排名，可点击“重新生成”再次请求解读。'}
}
