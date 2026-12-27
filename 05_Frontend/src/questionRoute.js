// Route narrow data questions only. Policy and mixed questions need evidence retrieval.
export function routeQuestion(text, country, previous, override=''){
 if(override)return override
 const q=text.trim()
 if(/关税|进口税|准入|上牌|许可|政策|法规|认证|清关|补贴|价格|销量|供需|售后/.test(q))return ''
 if(/推荐.{0,12}(?:国家|市场)|筛选.{0,12}(?:市场|国家)|市场机会评估|排名解读|哪些市场值得|调研优先级/.test(q))return 'advice'
 const registrationMarket=/英国|马来西亚/.test(q)||['英国','马来西亚'].includes(country)
 if(registrationMarket&&!/泰国|印尼|印度尼西亚|进口|为什么|建议/.test(q)&&/登记量|注册|品牌|车型排名/.test(q))return 'registration'
 if(/进口额|进口规模|进口总额|中国来源占比|中国来源份额|进口排名/.test(q)&&!/原因|为什么|建议|风险|分析|预测/.test(q))return 'trade'
 if(/^(?:那|那么|换成)?(?:[\u4e00-\u9fff]{1,6}|20\d\d年?)呢[?？]?$/.test(q)){
  if(previous==='registration'&&/英国|马来西亚|20\d\d/.test(q))return previous
  if(previous==='trade'&&!/电池|渠道|成本|利润/.test(q))return previous
 }
 return ''
}

export function rankingSummary(study){
 const {items,plan,eligible,version}=study
 const conclusion=items.length?'优先调研'+items.map(r=>r.name).join('、')+'。':'没有市场符合当前筛选条件。'
 const rationale=items.map(r=>r.rank+'. '+r.name+' '+r.score+' 分，进口额 '+(r.total/1e8).toFixed(2)+' 亿美元，中国来源占比 '+(r.share*100).toFixed(1)+'%。').join('\n')
 return {study,version,tools:[],model_used:false,
  scope_note:plan.year+' 年 · '+plan.region+' · '+plan.profile+'偏好 · 最低进口额 '+plan.minimum.toLocaleString()+' 美元 · '+eligible+' 个可比市场',
  assessment:{basis:'trade',source_ids:[],conclusion,rationale:rationale||'可尝试扩大地区范围或降低最低进口额。',
  limitations:['按纯电乘用车进口数据计算调研顺序，不能据此推断销量或利润。']}}
}
