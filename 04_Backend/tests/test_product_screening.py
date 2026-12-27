import json
from pathlib import Path

import pytest
from test_auth_versions import session

FIXTURE=json.loads((Path(__file__).parent/'fixtures/report_cases.json').read_text(encoding='utf8'))
ENDPOINT='/api/compliance/screen'


def payload(index=0, **extra):
    return {**FIXTURE['defaults'],**FIXTURE['cases'][index]['input'],'review_mode':'explore',**extra}


def screen(client,index=0,**extra):
    return client.post(ENDPOINT,json=payload(index,**extra)).raise_for_status().json()


def ids(result):
    return {r['id'] for r in result['evidence']}


def test_three_cases():
    c=session('enterprise')
    car,battery,indonesia=[screen(c,i) for i in range(3)]
    assert 'TISI-3026-LICENCE-INDEX' in ids(car)-ids(battery)
    assert 'CUSTOMS-ACFTA-FORME' in ids(battery)
    assert 'BOI-EXCISE-CBU-20261120' not in ids(battery)
    assert '整车专属' in battery['boundary']
    assert ids(indonesia) and ids(indonesia).isdisjoint(ids(car)|ids(battery))
    assert all(r['source_id'].startswith('ID-') for r in indonesia['matched']+indonesia['excluded'])
    for result in (car,battery,indonesia):
        assert result['scope']=='product_triage'
        assert ids(result)=={r['source_id'] for r in result['matched']}
        assert not result['product_match_verified'] and result['eligibility'] is None
        assert result['tariff_rate'] is None and not result['model_used']
        assert all(not r['reviewed'] for r in result['matched'])
        assert all(r['reason'] and r['version'] for r in result['excluded'])


def test_mode_and_manual_review():
    c=session('admin')
    for mode in ['standard','strict',None]:
        result=screen(c,review_mode=mode)
        assert not result['evidence'] and not result['excluded'] and result['checklist']
    sid='TISI-3026-LICENCE-INDEX'
    path='/api/sources/'+sid
    rec=c.get(path).json()
    c.put(path,json=dict(expected_version=1,summary=rec['summary'],reviewStatus='已人工复核')).raise_for_status()
    result=screen(c,review_mode='standard')
    assert ids(result)=={sid} and result['matched'][0]['version']==2
    assert ids(screen(c,1,review_mode='strict'))==set()


def test_business_and_calendar():
    c=session('enterprise')
    assert 'BOI-REFRESH-2025' in ids(screen(c,business='当地生产投资'))
    assert 'BOI-REFRESH-2025' not in ids(screen(c))
    for month in ['2026-10','2027-09']:
        assert 'RD-VAT-807-2026' in ids(screen(c,import_month=month))
    for month in ['2026-09','2027-10']:
        assert 'RD-VAT-807-2026' not in ids(screen(c,import_month=month))
    assert 'BOI-EV35-2023' not in ids(screen(c))
    unknown=screen(c,import_month=None,origin_document='available')
    assert any('补充预计' in item['reason'] for item in unknown['matched'])
    assert unknown['eligibility'] is None
    assert not screen(c,country='新加坡')['evidence']


@pytest.mark.parametrize('change',[dict(import_month='2026-13'),dict(product_type='battery'),
                                   dict(powertrain='PHEV'),dict(form='CKD'),dict(review_mode='bad')])
def test_invalid_inputs(change):
    assert session('enterprise').post(ENDPOINT,json=payload(**change)).status_code==422


def test_policy_reading_notes():
    c = session('enterprise')
    car = screen(c)
    notes = {r['source_id']:r['note'] for r in car['matched'] if 'note' in r}
    assert 'CIF' in notes['RD-IMPORT-VAT-BASE']['text']
    assert '地方税' in notes['RD-VAT-807-2026']['text']
    assert '生产基地' in notes['BOI-EXCISE-CBU-20261120']['text']
    assert 'RD-IMPORT-VAT-BASE' not in ids(screen(c,business='当地生产投资'))
    for mode in ('strict', 'standard'):
        assert '6.3%' not in str(screen(c,review_mode=mode))
    idn = screen(c,2)
    ita = [r for r in idn['matched'] if r['source_id'].startswith('ID-GUIDE-')]
    assert len(ita) == 2 and all('美国商务部' in r['note']['locator'] for r in ita)
    expired = next(r for r in idn['excluded'] if r['source_id']=='ID-EV-PMK10-2024')
    assert '2025 年' in expired['note']['text']
    assert 'ID-EV-PMK10-2024' not in ids(idn)


def test_notes_bound_to_original_source():
    from app.policy_notes import reading_note
    row = dict(id='RD-IMPORT-VAT-BASE', version=1, reviewStatus='待人工复核',
               url='https://www.rd.go.th/english/6043.html')
    assert reading_note(row)
    for change in [dict(version=2),dict(snapshotHash='new'),dict(url='changed'),dict(reviewStatus='已人工复核')]:
        assert not reading_note(dict(row,**change))


def test_indonesia_official_import_guidance():
    c = session('enterprise')
    car = screen(c,2)
    battery = screen(c,1,country='印度尼西亚')
    general = {'ID-DJBC-NIB','ID-DJBC-CIF','ID-DJBC-PIB'}
    assert general <= ids(car) & ids(battery)
    assert 'ID-PM23-TYPE' in ids(car) - ids(battery)
    assert '逐车办理' in str(car['matched']) and '逐车办理' not in str(battery['matched'])
    assert 'SRUT' not in str(battery['checklist'])
    assert not ids(screen(c,2,business='当地生产投资')) & (general | {'ID-PM23-TYPE'})
    assert 'NIB' in str(screen(c,2,review_mode='standard')['checklist'])
    for mode in ('standard','strict'):
        assert not ids(screen(c,2,review_mode=mode))
    assert not ids(screen(c)) & general
    for row in car['matched']:
        if row['source_id'] in general:
            assert row['url'].startswith('https://www.beacukai.go.id/')
            assert row['note']['action'] in row['reason']
    assert car['tariff_rate'] is None and car['eligibility'] is None


def test_standard_process_guides_are_separate_from_approval():
    c = session('enterprise')
    th = screen(c, review_mode='standard')
    assert th['status'] == 'reference_only'
    guide, = th['process_guides']
    assert guide['source_id'] == 'RD-IMPORT-VAT-BASE' and not guide['reviewed']
    assert 'CIF' in guide['note']['text'] and len(guide['page_sha256']) == 64
    assert not th['matched'] and not th['evidence']
    assert th['eligibility'] is None and th['tariff_rate'] is None
    idn = screen(c, 2, review_mode='standard')
    assert {r['source_id'] for r in idn['process_guides']} == {
        'ID-DJBC-CIF', 'ID-DJBC-PIB', 'ID-DJBC-NIB'}
    assert not screen(c, review_mode='strict')['process_guides']
    assert not screen(c, review_mode='explore')['process_guides']
    assert not screen(c, review_mode='standard',business='当地生产投资')['process_guides']


def test_process_guide_suspended_on_changes(monkeypatch):
    from app import main
    from app.database import engine, watches
    from app.process_guides import PINS
    c = session('enterprise')
    sid = 'RD-IMPORT-VAT-BASE'
    row = next(r for r in main.records() if r['id'] == sid)
    assert screen(c, review_mode='standard')['process_guides']
    for change in [dict(summary='changed'),dict(version=2),dict(url='https://invalid.example'),
                   dict(snapshotHash='new'),dict(reviewStatus='已驳回')]:
        monkeypatch.setattr(main, 'records', lambda: [dict(row, **change)])
        assert not screen(c, review_mode='standard')['process_guides']
    monkeypatch.setattr(main, 'records', lambda: [row])
    with engine().begin() as db:
        db.execute(watches.insert().values(source_id=sid, enabled=0, interval_hours=168,
                                          next_due=0, lease_until=0, last_hash='changed'))
    assert not screen(c, review_mode='standard')['process_guides']
    with engine().begin() as db:
        db.execute(watches.update().where(watches.c.source_id==sid).values(
            last_hash=PINS[sid]['page_sha256'],last_success=10,last_checked=11))
    assert not screen(c, review_mode='standard')['process_guides']


def test_pending_change_blocks_only_that_reference(monkeypatch):
    from app import refresh_service
    c = session('enterprise')
    sid = 'ID-DJBC-CIF'
    def visible():
        return {g['source_id'] for g in screen(c, 2, review_mode='standard')['process_guides']}

    before = visible()
    assert sid in before
    monkeypatch.setattr(refresh_service, 'fetch_text', lambda url: ('Revised official text ' * 20, url))
    calls = []
    monkeypatch.setattr(refresh_service, 'make_summary', lambda *args, **kwargs: calls.append(args))
    assert refresh_service.check_source(sid, 'test', True)['status'] == 'candidate'
    assert not calls
    assert visible() == before - {sid}
    assert sid in ids(screen(c, 2))


def test_indonesia_bev_physical_tests_are_vehicle_only():
    from app.policy_notes import reading_note
    c = session('enterprise')
    sid = 'ID-PM87-BEV'
    car = screen(c, 2)
    item, = [m for m in car['matched'] if m['source_id'] == sid]
    assert 'PM 87/2020' in item['note']['locator']
    assert '充电指示器' in item['note']['text'] and '实验室认可' in item['reason']
    assert not item['reviewed'] and car['eligibility'] is None
    row, = [r for r in car['evidence'] if r['id'] == sid]
    for change in [dict(snapshotHash='changed'),dict(version=2),dict(url='https://example.org')]:
        assert reading_note({**row, **change}) is None
    for other in [screen(c), screen(c,1,country='印度尼西亚'), screen(c,2,product='整车散件',product_type='parts',form='CKD'),
                  screen(c,2,business='当地生产投资'), screen(c,2,import_month='2020-11'),
                  screen(c,2,review_mode='strict'),screen(c,2,review_mode='standard')]:
        assert sid not in ids(other)


def test_thai_type_approval_is_separate_from_tisi_directory():
    from app.policy_notes import reading_note
    c = session('enterprise')
    sid = 'TH-DLT-EV-TYPE-2565'
    directory = 'TISI-3026-LICENCE-INDEX'
    before = screen(c, import_month='2022-12')
    assert directory in ids(before) and sid not in ids(before)
    car = screen(c, import_month='2023-01')
    items = {m['source_id']:m for m in car['matched']}
    assert '一般标准' in items[directory]['note']['text']
    assert '自用' in items[sid]['note']['text'] and 'COP' in items[sid]['note']['text']
    assert '25 km/h' in items[sid]['note']['text']
    assert not items[sid]['reviewed'] and car['eligibility'] is None
    row, = [r for r in car['evidence'] if r['id'] == sid]
    for change in [dict(version=2),dict(url='https://example.org'),dict(snapshotHash='changed')]:
        assert reading_note({**row, **change}) is None
    for other in [screen(c,1),screen(c,2),screen(c,review_mode='standard'),
                  screen(c,review_mode='strict'),screen(c,product_type='parts',product='整车散件',form='CKD')]:
        assert sid not in ids(other)


def test_historical_tariffs_never_set_actual_rate():
    c = session('enterprise')
    for i, month, rates in [(0,'2022-01',(80,0)),(2,'2022-04',(50,50))]:
        result = screen(c,i,import_month=month,origin_document='available')
        history = result['tariff_history']
        assert (history['ordinary']['percent'],history['acfta']['percent']) == rates
        assert [r['code'] for r in history['codes']] == ['8703.80.97','8703.80.98']
        assert not history['reviewed'] and '已有证明' in history['origin_hint']
        assert result['tariff_rate'] is result['eligibility'] is None
    only = screen(c,hs='87038098',origin_document='unavailable')['tariff_history']
    assert len(only['codes']) == 1 and '厢式客车' in only['codes'][0]['description']
    assert '不计' in only['origin_hint']
    for extra in [dict(hs='87038099'),dict(hs='8703809801'),dict(origin='日本'),
                  dict(dispatch_country='日本'),dict(manufacture_country='日本'),
                  dict(import_month='2021-12'),dict(review_mode='strict'),
                  dict(review_mode='standard'),dict(business='当地生产投资')]:
        assert screen(c,**extra)['tariff_history'] is None
    assert screen(c,1)['tariff_history'] is None
    assert screen(c,2,import_month='2022-03')['tariff_history'] is None


@pytest.mark.parametrize('month,matched,phrase', [
    ('2024-01',False,'早于'),('2024-02',True,'2 月 15 日'),
    ('2025-12',True,'批准函'),('2026-01',False,'已过项目优惠期'),
    (None,True,'未定'),
])
def test_indonesian_investment_not_origin_relief(month,matched,phrase):
    c = session('enterprise')
    result = screen(c,2,import_month=month,origin_document='available')
    assert ('ID-EV-PMK10-2024' in ids(result)) == matched
    info = result['tariff_history']
    assert phrase in info['project_window'] and len(info['revisions'])==4
    assert info['acfta']['percent']==50
    assert result['eligibility'] is result['tariff_rate'] is None


def test_origin_checklist_follows_documents_and_country():
    c = session('enterprise')
    for state,phrase in [('unknown','比较'),('available','覆盖本批'),('unavailable','补交')]:
        table = screen(c,origin_document=state)['tariff_history']
        assert table['project_window'] is None and 'revisions' not in table
        assert [r['role'] for r in table['origin_checks']]==['车厂','物流方','进口方']
        assert phrase in table['origin_checks'][-1]['action']


def test_acfta_country_filing_guide():
    c = session('enterprise')
    th = screen(c,origin_document='unavailable')['tariff_history']['filing']
    assert '放行前' in th['action'] and '正常税率' in th['action']
    assert 'deadlines' not in th and 'actions' not in th
    for state,keyword in [('available','PIB'),('unknown','电子证书'),('unavailable','补交')]:
        result = screen(c,2,origin_document=state)
        info = result['tariff_history']['filing']
        assert keyword in info['action'] and '扫描件不等于' in info['detail']
        assert [d['days'] for d in info['deadlines']]==[1,3,5]
        assert 'SPJM' in info['deadlines'][0]['trigger']
        assert all('SPPB' in d['trigger'] for d in info['deadlines'][1:])
        assert result['eligibility'] is result['tariff_rate'] is None
    assert screen(c,2,import_month='2023-04')['tariff_history']['filing'] is None
    assert screen(c,2,import_month='2023-05')['tariff_history']['filing']['since']=='2023-04-28'


def test_date_verification_matches_country_month_and_candidate():
    c = session('enterprise')
    for i,mark,other in [(0,'卸货港','PIB'),(2,'PIB','卸货港')]:
        result = screen(c,i,hs='87038097',import_month='2027-01',origin_document='available')
        guide = result['tariff_history']['verification']
        assert mark in guide['event'] and other not in str(guide)
        assert guide['candidates']=='87038097' and '87038098' not in guide['inquiry']
        assert '2027-01' in guide['inquiry'] and '已有原产文件' in guide['inquiry']
        assert '%' not in guide['inquiry']
        assert result['tariff_rate'] is result['eligibility'] is None
    for status,phrase in [('unknown','情况未定'),('unavailable','无法提供')]:
        guide = screen(c,import_month=None,origin_document=status)['tariff_history']['verification']
        assert '尚未确定' in guide['inquiry'] and phrase in guide['inquiry']


def test_indonesia_cbu_registration_scope():
    from app.policy_notes import reading_note
    c = session('enterprise')
    car = screen(c, 2)
    key = 'ID-POLRI-CBU-2021'
    note = next(r['note'] for r in car['matched'] if r['source_id'] == key)
    assert [s['stage'] for s in note['steps']] == ['车型文件', '进口与验车', '申请 BPKB', '申请 STNK']
    assert 'BPKB 登记凭据' in note['steps'][-1]['action']
    assert car['eligibility'] is None and car['tariff_rate'] is None
    raw = json.loads((Path(__file__).parents[1]/'data/sources.json').read_text())
    row = dict(next(r for r in raw if r['id'] == key), version=1)
    assert reading_note(row) == note
    for change in [dict(version=2), dict(url='changed'), dict(snapshotHash='new'), dict(reviewStatus='已人工复核')]:
        assert not reading_note({**row, **change})
    for other in [screen(c,1,country='印度尼西亚'), screen(c,2,business='当地生产投资'),
                  screen(c,2,form='CKD',product_type='parts',product='整车散件'),
                  screen(c,2,import_month='2021-04'), screen(c,2,review_mode='standard'),
                  screen(c,2,review_mode='strict'), screen(c,0)]:
        assert key not in ids(other)
        assert '申请 STNK' not in str(other)


def test_indonesia_importer_purpose_is_a_reference_not_a_permit():
    from app.policy_notes import reading_note
    c = session('enterprise')
    key = 'ID-TRADE-API-2025'
    for result in [screen(c,2,import_month='2025-09'), screen(c,1,country='印度尼西亚'),
                   screen(c,2,form='CKD',product_type='parts',product='整车散件')]:
        item = next(x for x in result['matched'] if x['source_id'] == key)
        assert all(k in item['note']['text'] for k in ('API-U','API-P','例外'))
        assert '有效 NIB' in item['reason'] and not item['reviewed']
        assert result['eligibility'] is None and result['tariff_rate'] is None
    for other in [screen(c,0), screen(c,2,business='当地生产投资'),
                  screen(c,2,review_mode='standard'),screen(c,2,review_mode='strict'),
                  screen(c,2,import_month='2025-07'),screen(c,2,import_month='2025-08')]:
        assert key not in ids(other)
        assert 'API-U' not in str(other['matched'] + other['excluded'])
    raw = json.loads((Path(__file__).parents[1]/'data/sources.json').read_text())
    row = dict(next(r for r in raw if r['id'] == key), version=1)
    assert reading_note(row)
    for change in [dict(version=2),dict(snapshotHash='new'),dict(url='changed'),dict(reviewStatus='已人工复核')]:
        assert not reading_note({**row, **change})


def test_advance_classification_distinguishes_filing_from_decision():
    c = session('enterprise')
    for i, domain, timing, request, excluded in [
        (0, 'customs.go.th', '进口前 30 个工作日', '泰文材料', 'PKSI'),
        (2, 'kemenkeu.go.id', '最长 30 个工作日内作出决定或驳回', 'PKSI', '泰文材料'),
    ]:
        result = screen(c, i, import_month=None)
        guide = result['tariff_history']['verification']
        advance = guide['advance']
        assert timing in advance['timing'] and domain in advance['url']
        assert request in guide['inquiry'] and excluded not in str(guide)
        assert guide['status'] == 'date_rate_unverified'
        assert result['eligibility'] is None and result['tariff_rate'] is None
        assert screen(c, i, review_mode='standard')['tariff_history'] is None


def test_vehicle_evidence_country_date_and_admission():
    c = session('enterprise')
    for i, delta, stages, domain in [
        (0, 80, ['标准局许可','车型批准','整车报关'], 'customs.go.th'),
        (2, 0, ['进口方用途','车型与变型登记','上路前登记'], 'peraturan.go.id'),
    ]:
        r = screen(c, i)
        b = r['vehicle_brief']
        assert b['status']=='planning_only' and '2027-01' in b['timing']
        assert b['difference_points']==delta and domain in b['crosscheck']['url']
        assert [s['stage'] for s in b['checks']]==stages
        for s in b['checks']:
            assert s['url'].startswith('https://')
            assert s['version'] == 1 and s['source_id'] and not s['reviewed']
            if 'display_until' in s:
                assert s['source_id'] in ids(r)
        assert b['country']==r['conditions']['country']
        assert b['import_month']=='2027-01'
        assert b['crosscheck']['version']==1 and not b['crosscheck']['reviewed']
        assert r['tariff_rate'] is None and r['eligibility'] is None
        assert '尚未选择' in screen(c,i,import_month=None)['vehicle_brief']['timing']
        assert screen(c,i,import_month='2022-05')['vehicle_brief']['crosscheck'] is None
        for kw in [dict(review_mode='standard'),dict(review_mode='strict'),
                   dict(business='当地生产投资'),dict(hs='87038099'),dict(manufacture_country='日本')]:
            assert screen(c,i,**kw)['vehicle_brief'] is None
    assert screen(c,1)['vehicle_brief'] is None
    assert screen(c,2,form='CKD',product_type='parts',product='整车散件')['vehicle_brief'] is None


def test_thai_investment_screen_keeps_promotions_out_of_standard_and_imports():
    client = session('enterprise')
    options = dict(business='当地生产投资', import_month=None)
    standard = screen(client, review_mode='standard', **options)
    assert not ids(standard)
    assert '投产与登记' in {r['title'] for r in standard['checklist']}
    assert '整车归类' not in {r['title'] for r in standard['checklist']}
    policies = {'BOI-GUIDE-2026-MIT','BOI-GUIDE-2026-EV-STANDARDS','BOI-REFRESH-2025'}
    assert policies <= ids(screen(client, **options))
    assert not policies & ids(screen(client))
    assert not policies & ids(screen(client, 1, **options))
    assert not policies & ids(screen(client, 2, **options))


def test_optional_directory_is_separate_from_reviewed_evidence():
    c = session('enterprise')
    args = payload(review_mode='standard', business='当地生产投资')
    res = c.post(ENDPOINT+'?directory=true', json=args).raise_for_status().json()
    assert not res.pop('has_historical_schedule')
    links = res.pop('directory')
    assert links and all(d['url'] and d['publisher'] and 'summary' not in d for d in links)
    assert any('UN R100' in (d['key_points'] or '') for d in links)
    assert any('40%' in (d['key_points'] or '') for d in links)
    assert not ids(res).intersection(d['source_id'] for d in links)
    assert res == c.post(ENDPOINT, json=args).json()
    args['review_mode'] = 'strict'
    assert 'directory' not in c.post(ENDPOINT+'?directory=true',json=args).raise_for_status().json()


@pytest.mark.parametrize('index,ordinary,agreement', [(0,80,0),(2,50,50)])
def test_historical_scenario_only_for_standard_directory(index,ordinary,agreement):
    c = session('enterprise')
    def query(mode, directory=True, **fields):
        url = ENDPOINT + ('?directory=true' if directory else '')
        return c.post(url,json=payload(index,review_mode=mode,**fields)).raise_for_status().json()
    result = query('standard')
    info = result['classification']
    assert info['products']['870380']['id']=='hs22-870380'
    assert set(info['coverage'])=={'MFN','NON-MFN'}
    assert 'classification' not in query('strict')
    assert 'classification' not in query('standard',business='当地生产投资')
    ref = result['reference_schedule']
    assert ref['usage']=='historical_comparison_only'
    assert (ref['ordinary']['percent'],ref['acfta']['percent'])==(ordinary,agreement)
    assert result['tariff_history'] is result['tariff_rate'] is result['eligibility'] is None
    assert 'reference_schedule' not in query('strict')
    assert 'reference_schedule' not in query('standard',False)
    assert 'reference_schedule' not in query('standard',business='当地生产投资')
    assert 'reference_schedule' not in query('standard',import_month='2020-01')
