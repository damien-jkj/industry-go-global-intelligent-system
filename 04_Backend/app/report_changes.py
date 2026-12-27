"""Explain changes using two saved versions in the same series. Never sent to the model."""

PRICE_FIELDS = {'buyer_ceiling', 'seller_floor', 'price_basis', 'currency'}


def price_impact(old, new):
    prior, current = old['pricing']['gap'], new['pricing']['gap']
    before, after = old['inputs'], new['inputs']
    if current is None:
        return ('上一版的价差不再适用。' if prior is not None else '') + new['pricing']['advice']
    if prior is None:
        return '本版可以比较双方报价。' + new['pricing']['advice']
    if any(before[k] != after[k] for k in ('currency', 'price_basis')):
        return '币种或交付口径已变，不跨版本比较金额。' + new['pricing']['advice']
    if prior < 0 <= current:
        impact = '买方上限已达到我方底价，可转入交付条件谈判。'
    elif prior >= 0 > current:
        impact = '双方报价已无重叠，先暂停按原条件试单。'
    elif current == prior:
        impact = '双方价差未变。'
    else:
        impact = '议价条件改善。' if current > prior else '议价条件收紧。'
    return f"买方上限减我方底价由 {prior:+,} 变为 {current:+,} {after['currency']}。{impact}"


def explain(old, new):
    changes = set(new['changes'])
    before, after = old['inputs'], new['inputs']
    items = []

    def add(title, detail):
        items.append(dict(title=title, detail=detail))

    if 'import_month' in changes:
        add('进口时间', f"从 {before['import_month'] or '未定'} 调整为 {after['import_month'] or '未定'}，已重新核对政策时间窗口。")
    previous, current = [{i['source_id']: i for i in r['screening']['matched']} for r in (old,new)]
    excluded = {i['source_id']: i['reason'] for i in new['screening']['excluded']}
    for sid, item in previous.items():
        if sid not in current:
            add('不再匹配 · '+item['topic'], excluded.get(sid,'本版资料范围内未匹配，不能沿用原判断。'))
    for sid, item in current.items():
        if sid not in previous:
            add('新增线索 · '+item['topic'], item['reason'])
        elif item['version'] != previous[sid]['version']:
            add('资料更新 · '+item['topic'], '来源版本已变化，请按本版条目重新核对适用条件。')
    if 'origin_document' in changes:
        step = next((x['action'] for x in new['screening']['checklist'] if x['title']=='原产证明'), None)
        if step:
            add('原产证明', step)
    if changes & PRICE_FIELDS:
        add('报价判断', price_impact(old, new))
    if 'business_note' in changes:
        if after['business_note']:
            add('企业说明', '本版已更新业务条件。生成 AI 解读时可选择发送本版说明，重新评估渠道与履约安排。')
        else:
            add('企业说明', '已移除。新解读不会沿用上一版的企业说明。')
    if set(new['updated_sections']) & {'metrics','previous_sales','sources'}:
        add('市场依据', '指标或引用资料有更新，请以本版统计表和来源为准。')
    return items
