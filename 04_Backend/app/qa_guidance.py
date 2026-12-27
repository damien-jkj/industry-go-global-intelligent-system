"""Lookup directions only. Never add these to evidence or model context."""
import re

from .qa_retrieval import MODELS, retail
from .market_measures import SALES, SHARE


def lookup_guide(q, markets, *, codes, missing_gap, breakdown, requested,
                 policy, answered, mode):
    if not markets:
        return None
    country = markets[0] if len(markets) == 1 else ''
    links, prompts = [], []
    if codes and not answered:
        text = '先从产品规格表确认用途、动力类型和整车或零件，再向目的国海关核对完整税号与申报日期。相似税号的税率不能直接套用。'
    elif missing_gap:
        text = '按同一地区、车型和交付月份，向渠道方索取去重后的有效订单量，向供应方索取同期可交付量。两项齐全后，在决策实验室的供需缺口页试算。预订量、销量或年产能单独都无法说明缺口。'
    elif (breakdown or not answered) and any(x in requested for x in (SALES, SHARE)):
        parts = []
        if '泰国' in markets:
            links.append(dict(label='泰国陆运厅 DLT · 首次登记统计',
                              url='https://gdcatalog.dlt.go.th/dataset/stat_1_1_01_first_regis_vehicles_car'))
            parts.append('泰国可查 DLT 按品牌和车型划分的月表（ยี่ห้อและรุ่น），按目标月份筛选同一车型。首次登记量可辅助判断上路规模，不能当作零售销量。')
        if '印度尼西亚' in markets:
            links.append(dict(label='印尼汽车工业协会 GAIKINDO · 行业统计',
                              url='https://www.gaikindo.or.id/en/indonesian-automobile-industry-data/'))
            parts.append('印尼可先查 GAIKINDO。关注消费者购车时找零售数据（Retail Sales），关注向经销商供货时看批发数据（Wholesales）。先确认是否细分到目标车型。')
        if not parts:
            parts.append('先查目标国汽车行业协会的月度零售统计。若只能查到车辆登记量，应将其作为上路规模的参考，不能直接当作销量。')
        if re.search(r'季度|[一二三四1234]季|q[1-4]', q, re.I):
            parts.append('汇总季度数据时只加总三个月的当月值，缺月不要按零计算，也不要累加年内累计值。')
        if SHARE in requested:
            parts.append('计算份额时，分子和分母必须使用相同市场、时期和统计口径。')
        text = ''.join(parts)
        if country and mode != 'strict':
            prompts.append(country + '全国电动乘用车年度销量')
            for name, pattern in MODELS.items():
                price_prompt = country + name + '公开售价是多少？'
                if re.search(pattern, q, re.I) and retail(price_prompt, country, mode)[0]:
                    prompts.append(price_prompt)
                    break
    elif not answered and policy:
        text = '先确定产品、贸易方式和预计进口月份，在商品壁垒筛查中核对适用范围、排除条件和原文日期。若缺少适用条款，请向当地海关或主管机构确认后再报价。'
    elif not answered and breakdown:
        text = '向数据发布机构核对统计地区、时间和单位，再比较相同口径的记录。全国年度均值无法推算具体地区或月份。'
    elif not answered:
        text = '把问题拆成目标市场、具体产品和想判断的事项。评估市场规模可先看销量与新车占比，评估准入可先核对产品类型和进口时间。'
        if country and mode != 'strict':
            prompts.append(country + '电动乘用车销量和新车占比')
    else:
        return None
    return dict(text=text,links=links,prompts=prompts)
