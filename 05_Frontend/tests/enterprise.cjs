// Run only against scripts/preview_isolated.py --report-snapshots.
const { chromium } = require('playwright')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const origin = 'http://127.0.0.1:8173'
const byId = (list, id) => list.some(item => item.source_id === id)

async function verify(browser) {
  const page = await browser.newPage({viewport:{width:1440,height:980}})
  page.setDefaultTimeout(18000)
  const marker = await page.request.get(origin+'/api/preview/enterprise-test')
  assert.deepEqual(await marker.json(), {isolated:true, snapshots:true, model:false})
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  await page.goto(origin)
  const nav = name => page.locator('.voyage-sidebar').getByText(name,{exact:true}).click()
  const w = page.locator('.reports')
  const panel = page.locator('.screening')
  async function request(path, method, action) {
    const response = page.waitForResponse(r => r.url()===origin+'/api/'+path && r.request().method()===method)
    await action()
    const r = await response
    assert.equal(r.status(),200,path)
    return r.json()
  }
  async function login(account) {
    await page.fill('#account',account)
    await page.fill('#password','Demo123!')
    const result = await request('auth/login','POST',()=>page.click('.login-submit'))
    return {Authorization:'Bearer '+result.token}
  }
  async function generate() {
    const data = await request('reports','POST',()=>w.locator('.go').click())
    await w.locator('.document .tag').filter({hasText:'第 '+data.version+' 版'}).waitFor()
    assert.equal(data.model_used,false)
    assert.equal(data.screening.tariff_rate,null)
    assert.equal(data.screening.eligibility,null)
    return data
  }
  const auth = await login('enterprise')
  assert.equal((await page.request.get(origin+'/api/updates/sources',{headers:auth})).status(),403)
  await request('decision/scan','POST',()=>nav('决策实验室'))
  await page.locator('select option[value="2025"]').first().waitFor({state:'attached'})
  await page.getByLabel('统计年度').selectOption('2025')
  await page.getByText('商品壁垒筛查',{exact:true}).click()
  await page.locator('.evidence-mode select:visible').selectOption('explore')
  await page.getByLabel('企业关注点').fill('曼谷通勤市场')
  await page.getByLabel('快速选择市场').selectOption('全部市场')
  const start = page.locator('.studio-filter-top .studio-primary')
  const compile = page.locator('.studio-heading .studio-primary')
  assert(await compile.isDisabled())
  await request('decision/scan','POST',()=>start.click())
  await page.locator('.studio-market-switch').getByText('泰国',{exact:true}).click()
  await panel.getByLabel(/预计进口/).fill('2027-01')
  const screened = await request('compliance/screen','POST',()=>panel.getByText('开始筛查').click())
  const vat='RD-VAT-807-2026'
  assert(byId(screened.matched,vat) && byId(screened.excluded,'BOI-EV35-2023'))
  await compile.click()
  assert.equal(await w.getByLabel('资料范围').inputValue(),'explore')
  assert.equal(await w.locator('input[type=month]').inputValue(),'2027-01')
  assert.equal(await w.locator('textarea').inputValue(),'曼谷通勤市场')
  const first = await generate()
  assert.equal(first.inputs.market_year,2025)
  assert.equal(first.inputs.business_note,'曼谷通勤市场')
  assert.equal(first.inputs.country,'泰国')
  assert.deepEqual(first.screening.matched,screened.matched)
  assert.deepEqual(first.screening.excluded,screened.excluded)
  assert.equal(first.metrics[4].value,11900)
  console.log('PASS TH 2027-01',screened.matched.length,'matches,',screened.excluded.length,'exclusions; 11900 charging points')
  await w.locator('input[type=month]').fill('2027-10')
  await w.locator('textarea').fill('只考虑曼谷，先试销十辆')
  await w.locator('#supplement summary').click()
  await w.getByLabel(/买方上限/).fill('490000')
  await w.getByLabel(/我方底价/).fill('510000')
  await w.getByLabel(/共同交付地点/).fill('曼谷到店，每辆含运费')
  const next = await generate()
  assert.equal(next.version,2)
  assert.equal(next.series,first.series)
  assert.equal(next.pricing.gap,-20000)
  assert(!byId(next.screening.matched,vat) && byId(next.screening.excluded,vat))
  assert(next.updated_sections.includes('screening'))
  const download = page.waitForEvent('download')
  await w.getByText('导出 JSON').click()
  assert.deepEqual(JSON.parse(fs.readFileSync(await (await download).path(),'utf8')),next)
  const path = 'reports/'+first.series+'/1'
  const saved = await request(path,'GET',()=>w.getByLabel('查看历史版本').selectOption(first.series+'/1'))
  assert.deepEqual(saved,first)
  await w.getByText('第 1 版 · 历史版本').waitFor()
  assert.equal(await w.locator('.go').count(),0)
  console.log('PASS TH 2027-10 VAT excluded; gap -20000 THB; JSON and frozen v1 exact')
  await w.getByText('新建报告').click()
  await w.getByLabel('资料范围').selectOption('strict')
  const strict = await generate()
  assert(Object.keys(strict.sources).length===0)
  assert(strict.metrics.every(m=>m.value===null))
  assert.equal(strict.screening.retail_references.length,0)
  assert.equal(strict.screening.process_guides.length,0)
  console.log('PASS strict missing data stays null')
  await w.getByText('新建报告').click()
  await w.getByLabel('目标市场').selectOption('印度尼西亚')
  await w.getByLabel('统计年度').fill('2025')
  const indo = await generate()
  assert.equal(indo.metrics[0].value,115300)
  assert.equal(indo.inputs.currency,'IDR')
  assert(!/泰国|曼谷|THB/.test(JSON.stringify(indo)))
  // Delay only the old logout response to simulate switching accounts on a slow connection.
  let release
  const gate = new Promise(resolve=>{release=resolve})
  await page.route('**/api/auth/logout', async route=>{
    const response = await route.fetch()
    await gate
    await route.fulfill({response})
  })
  const loggedOut = page.waitForResponse(r=>r.url()===origin+'/api/auth/logout')
  await page.click('.voyage-logout')
  const analyst = await login('analyst')
  release()
  assert.equal((await loggedOut).status(),200)
  const list = await request('reports','GET',()=>nav('出海分析报告'))
  assert.deepEqual(list,[])
  for(const [headers,expected] of [[analyst,404],[auth,401]]) {
    assert.equal((await page.request.get(origin+'/api/'+path,{headers})).status(),expected)
  }
  assert.deepEqual(errors,[])
  console.log('PASS IDN 115300 sales, no TH traces; analyst 404, revoked session 401, enterprise admin 403')
}

;(async()=>{
  const browser = await chromium.launch({headless:true,...(process.env.CHROME_CHANNEL?{channel:process.env.CHROME_CHANNEL}:{})})
  try { await verify(browser) } finally { await browser.close() }
})().catch(e=>{console.error(e); process.exitCode=1})
