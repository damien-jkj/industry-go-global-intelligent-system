"""Historical schedules for comparison, kept outside live rates and eligibility."""
import json
from pathlib import Path

TABLES = json.loads((Path(__file__).resolve().parents[1] / 'data/tariff_history.json').read_text('utf8'))
CODES = {
    '87038097': '轿车（Sedan）',
    '87038098': '其他乘用车（含旅行车、跑车，不含厢式客车）',
}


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
    return dict(table, country=q.country, codes=codes, checked_on='2026-12-26',
                usage='historical_comparison_only', reviewed=False,
                origin_hint={
                    'unknown': '原产证明尚未确认。请向车厂核对生产地与可提供的证明。',
                    'available': '已有证明。请核对其是否覆盖本批车型、原产标准和对应协定。',
                    'unavailable': '暂无法提供原产证明。报价时先不计协定优惠。',
                }[q.origin_document])
