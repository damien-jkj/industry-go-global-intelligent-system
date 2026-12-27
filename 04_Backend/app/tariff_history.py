"""Historical schedules for comparison, kept outside live rates and eligibility."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'
TABLES = json.loads((DATA / 'tariff_history.json').read_text('utf8'))
ORIGIN = json.loads((DATA / 'acfta_vehicle_origin.json').read_text('utf8'))
FILING = json.loads((DATA / 'acfta_filing.json').read_text('utf8'))
VERIFICATION = json.loads((DATA / 'tariff_verification.json').read_text('utf8'))
VEHICLES = json.loads((DATA / 'vehicle_evidence.json').read_text('utf8'))
CODES = {
    '87038097': '轿车（Sedan）',
    '87038098': '其他乘用车（含旅行车、跑车，不含厢式客车）',
}


def project_window(month):
    # Month precision cannot resolve the mid-February effective date.
    if not month:
        return '进口月未定。原项目零关税截至 2025 年 12 月 31 日，先不计入报价。'
    if month < '2024-02':
        return '计划月份早于 PMK 10/2024 生效时间，不能引用该项目优惠。'
    if month > '2025-12':
        return '已过项目优惠期。PMK 62/2025 保留了 2025 年 12 月 31 日的截止日，不能据此按零关税报价。'
    return ('PMK 10/2024 自 2024 年 2 月 15 日生效。该项目零关税仅面向符合条件的投资企业，'
            '请核对申报日适用条文、批准函、车型和剩余额度。仅有原产证明不足以享受项目优惠。')


def filing_guide(q):
    guide = FILING.get(q.country)
    if not guide:
        return None
    # Suppress the entire transition month when the filing day is unknown.
    if q.import_month and q.import_month + '-01' < guide['since']:
        return None
    return {k: v for k, v in guide.items() if k != 'actions'} | {
        'action': guide['actions'][q.origin_document],
    }


def origin_checks(q, filing):
    return [
        dict(role='车厂', action='按最终税目核对产品特定规则。若适用区域价值成分法，请提供离岸价、非原产材料价值及最终生产工序所在地。'),
        dict(role='物流方', action='提供全程运输单据。如有中转，说明路线原因、途中未进入当地贸易或消费，以及仅做装卸或保全货物所需操作。'),
        dict(role='进口方', action=filing['action'] if filing else {
            'available':'核对原产证明是否属于中国—东盟协定、是否覆盖本批货物，并确认申报手续。',
            'unknown':'先比较申报日一般税率与协定税率，再确认是否需要向车厂申请原产证明。',
            'unavailable':'先按未享惠情景准备报价，再向进口地海关核实能否补交证明和办理期限。',
        }[q.origin_document]),
    ]


def verification(q, codes):
    guide = VERIFICATION[q.country]
    candidates = '、'.join(row['code'].replace('.', '') for row in codes)
    period = q.import_month or '尚未确定'
    proof = {'available':'已有原产文件，适用性待核对', 'unknown':'原产文件情况未定',
             'unavailable':'目前无法提供原产文件'}[q.origin_document]
    inquiry = (
        f'拟从中国出口全新纯电乘用整车至{q.country}，预计进口月份为{period}。{proof}。\n'
        f'1. 请按实际车型、座位数、用途及整车配置核对商品归类。候选税号 {candidates}，请说明最终税号及依据。\n'
        f'2. 请注明本次估价采用的日期和适用条件。进口时请凭{guide["evidence"]}复核。\n'
        '3. 请分列一般进口关税税率、中国—东盟协定税率、享惠所需材料及其他税费，附官方依据和有效期。'
        '若无法确认享惠，请同时提供不享惠方案。\n'
        f'4. {guide["advance"]["question"]}'
    )
    return dict(guide, inquiry=inquiry, candidates=candidates, month=q.import_month,
                status='date_rate_unverified')


def schedule_comparison(q, kind, mode):
    table = TABLES.get(q.country)
    if (not table or kind != 'vehicle' or mode != 'explore' or q.business != '一般贸易出口'
            or q.dispatch_country != '中国' or q.origin not in (None, '中国')
            or q.manufacture_country not in (None, '中国')
            or (q.import_month and q.import_month < table['since'])):
        return None
    # A national suffix may change scope. Only compare the exact listed lines.
    codes = [dict(code='8703.80.'+code[-2:], description=desc)
             for code, desc in CODES.items() if q.hs in (None, '870380', code)]
    if not codes:
        return None
    filing = filing_guide(q)
    return dict(table, verification=verification(q, codes), filing=filing, origin_checks=origin_checks(q, filing), origin_rule=ORIGIN,
                origin_source=ORIGIN['sources'][0]['url'],
                project_window=project_window(q.import_month) if q.country=='印度尼西亚' else None,
                country=q.country, codes=codes, checked_on='2026-12-26',
                usage='historical_comparison_only', reviewed=False,
                origin_hint={
                    'unknown': '原产证明尚未确认。请向车厂核对生产地与可提供的证明。',
                    'available': '已有证明。请核对其是否覆盖本批车型、原产标准和对应协定。',
                    'unavailable': '暂无法提供原产证明。报价时先不计协定优惠。',
                }[q.origin_document])


def vehicle_brief(q, history, matched):
    """Freeze the comparison basis and only reuse policy notes admitted for this request."""
    if not history:
        return None
    source = VEHICLES[q.country]
    notes = {r['source_id']: r for r in matched if r.get('note') and not r.get('historical')}
    checks = []
    for step in source['checks']:
        if 'url' not in step:
            item = notes.get(step['source_id'])
            if item:
                checks.append(dict(step, title=item['note']['locator'], url=item['url'],
                                   version=item['version'], reviewed=item['reviewed'],
                                   display_from=item['start'], display_until=item['end']))
        elif not q.import_month or q.import_month >= step['display_from']:
            checks.append(dict(step))
    cross = source['crosscheck']
    if q.import_month and q.import_month < cross['display_from']:
        cross = None
    ordinary = history['ordinary']['percent']
    treaty = history['acfta']['percent']
    checked = '2026-12-27'
    if not q.import_month:
        timing = '尚未选择进口月份。确定运输计划后，再按实际计税日期查询。'
    elif q.import_month > checked[:7]:
        timing = f'{q.import_month} 晚于资料核对月。报价先保留普通税率预算，实际计税时再查有效税表。'
    else:
        timing = f'{q.import_month} 仅为计划月份。尚无该批次实际计税日的税则回执。'
    return dict(checked_on=checked, timing=timing, checks=checks, crosscheck=cross,
                country=q.country, business=q.business, product_type='vehicle',
                import_month=q.import_month, candidate_codes=[r['code'] for r in history['codes']],
                formula='关税情景金额 = 计税价格 × 对应原表百分数 ÷ 100，差额 = 一般情景 − 协定情景',
                status='planning_only', currency=source['currency'],
                ordinary_percent=ordinary, treaty_percent=treaty,
                difference_points=ordinary-treaty,
                decision=('按原表，优先核实协定原产资格和证明。未确认前不要按免税向买方承诺。'
                          if ordinary > treaty else
                          '按原表，协定没有关税价差。先核实整车归类和进口方资格，再评估试销成本。'))
