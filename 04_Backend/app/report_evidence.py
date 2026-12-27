"""Build the research context exclusively from one stored report, never live rows."""
from hashlib import sha256
import json


def market_revision(country, mode, rows):
    """Compare admitted source versions, including additions and withdrawals."""
    stamps = sorted((r['id'], r.get('version', 1), r.get('reviewStatus') or '',
                     r.get('admission') or '') for r in rows)
    return sha256(json.dumps([country, mode, stamps], separators=(',', ':')).encode()).hexdigest()


def evidence_context(report):
    inputs = report['inputs']
    scope = {k: inputs[k] for k in
             ('country', 'market_year', 'product_type', 'business', 'import_month', 'review_mode')}
    screening = report['screening']
    facts, missing, sources = [], [], {}
    for cell in [*report['metrics'], report['previous_sales']]:
        ids = cell['sources']
        if cell['value'] is None or not ids or not all(
                report['sources'].get(sid, {}).get('version') for sid in ids):
            missing.append({'name': cell['name'], 'year': cell['year']})
            continue
        facts.append(cell)
        sources.update({sid: report['sources'][sid] for sid in ids})

    # A matched entry is a lead, never a finding of legal applicability.
    records = {(r['id'], r['version']): r for r in screening['evidence']}
    leads, historical, undated = [], [], []
    for item in screening['matched']:
        record = records.get((item['source_id'], item['version']))
        if not record or not record['version']:
            continue
        pair = dict(match=item, source=record)
        if item.get('historical') or '仅供历史或草案对照' in item['reason']:
            historical.append(pair)
        elif not scope['import_month'] and (item['start'] or item['end']):
            undated.append(pair)
        else:
            leads.append(pair)

    tariff = screening.get('tariff_history')
    if tariff:
        tariff = {k: tariff[k] for k in ('country', 'codes', 'checked_on', 'usage', 'ordinary', 'acfta') if k in tariff}
    return dict(series=report['series'], version=report['version'], scope=scope,
                scan_revision=report.get('scan_revision'),
                market=dict(metrics=facts, sources=sources, missing=missing),
                policy_leads=leads, process_only=screening['process_guides'],
                retail_only=screening['retail_references'],
                excluded=screening['excluded'], month_required=undated,
                historical_only=dict(policies=historical, tariff=tariff),
                unresolved=screening['gaps'])
