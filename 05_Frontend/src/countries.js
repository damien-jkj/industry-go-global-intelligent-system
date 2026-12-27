import catalog from './globalMarkets.json'
const regional=[
{name:'泰国',en:'THAILAND',capital:'曼谷',currency:'泰铢 THB',color:'#dfeee5',desc:'区域汽车产业链与制造业布局',x:46,y:40},
{name:'印度尼西亚',en:'INDONESIA',capital:'雅加达',currency:'印尼盾 IDR',color:'#e9e7fa',desc:'新能源汽车消费与电池产业链',x:65,y:77},
{name:'越南',en:'VIETNAM',capital:'河内',currency:'越南盾 VND',color:'#ffedce',desc:'新能源汽车制造与销售渠道',x:61,y:43},
{name:'马来西亚',en:'MALAYSIA',capital:'吉隆坡',currency:'林吉特 MYR',color:'#e1edf8',desc:'新能源汽车产业协作与市场资料',x:39,y:62},
{name:'新加坡',en:'SINGAPORE',capital:'新加坡',currency:'新加坡元 SGD',color:'#f7e4df',desc:'新能源汽车贸易与充电配套',x:48,y:76},
{name:'菲律宾',en:'PHILIPPINES',capital:'马尼拉',currency:'菲律宾比索 PHP',color:'#f1edd8',desc:'群岛市场、消费与进口准备',x:80,y:30}
]
export const featured=['德国','美国','巴西','泰国','澳大利亚','南非']
export const countries=Object.entries(catalog).map(([code,c],i)=>({
 code,color:['#dfeee5','#e9e7fa','#ffedce','#e1edf8','#f7e4df','#f1edd8'][i%6],
 desc:'电动乘用车销量与新车市场渗透率',...c,...regional.find(r=>r.name===c.name)
}))
export const regions=[...new Set(countries.map(c=>c.region))]
export const countryNames=countries.map(c=>c.name)
