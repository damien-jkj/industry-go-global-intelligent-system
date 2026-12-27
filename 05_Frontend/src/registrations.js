export function summarize(periods) {
  const brands=new Map(), models=new Map()
  let total=0, ev=0
  for(const [all,rows] of periods){
    total+=all
    for(const [brand,rawModel,n] of rows){
      // Some sources encode a numeric model name as a number.
      const model=String(rawModel??'')
      ev+=n
      brands.set(brand,(brands.get(brand)||0)+n)
      const key=JSON.stringify([brand,model])
      const row=models.get(key)||{brand,model,n:0}
      row.n+=n
      models.set(key,row)
    }
  }
  const ranking=Array.from(brands,([brand,n])=>({brand,n,share:n/ev*100})).sort((a,b)=>b.n-a.n)
  const cr=k=>ranking.slice(0,k).reduce((s,r)=>s+r.share,0)
  return {ev,total,ranking,models:[...models.values()].sort((a,b)=>b.n-a.n),
    penetration:total?ev/total*100:null,cr3:ev?cr(3):null,cr5:ev?cr(5):null,
    hhi:ev?Math.round(ranking.reduce((s,r)=>s+r.share**2,0)):null}
}

export function compare(series,year){
  const keys=Object.keys(series).filter(k=>k.startsWith(String(year))).sort()
  const prior=keys.map(k=>series[String(Number(year)-1)+k.slice(4)])
  const current=summarize(keys.map(k=>series[k]))
  const prev=prior.length&&prior.every(Boolean)?summarize(prior):null
  const growth=prev?.ev?(current.ev/prev.ev-1)*100:null
  const before=new Map(prev?.ranking.map(r=>[r.brand,r.n]))
  const changes=current.ranking.map(({brand,n})=>({brand,delta:n-(before.get(brand)||0)}))
  const driver=prev&&changes.length?changes.sort((a,b)=>b.delta-a.delta)[0]:null
  return {...current,keys,prev,growth,driver:driver?.delta>0?driver:null}
}
