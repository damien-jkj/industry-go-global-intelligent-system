"""Independent registration series. Never substitute it for sales."""
import json
import re
from pathlib import Path

from .qa_retrieval import MODELS

DATA = Path(__file__).resolve().parents[1] / 'data/th_registrations.json'
SOURCE = 'https://github.com/sunJirapath/thai-auto-data/blob/main/summaries/model_monthly.csv'


def lookup(q, years, markets, mode, industry):
    if markets != ['泰国'] or industry != '新能源汽车' or mode=='strict' or len(years)>1:
        return None
    if not re.search(r'销量|卖了|卖出|登记量|注册量|上牌量|登记数|注册数|上牌数|登记了|注册了|上牌了',q):
        return None
    if re.search(r'曼谷|清迈|省|城市|地区|县|府|二手|预测|周|日|昨天|今天|半年|累计|截至|同比|环比|至|到|上月|本月|去年|上季|本季|近\d|[一二三四五六七八九十]月|\d\s*[-~—/]\s*\d',q):
        return None
    models = [m for m,p in MODELS.items() if re.search(p,q,re.I)]
    if len(models)!=1:
        return None
    model = models[0]
    periods = re.findall(r'Q\s*(\d+)|第?([一二三四\d]+)季|([0-9]+)\s*月',q,re.I)
    if len(periods)>1 or (periods and not years):
        return None
    catalog = json.loads(DATA.read_text())
    values = catalog['months'][model]
    if not years:
        keys = [max(values)]
    else:
        months = range(1,13)
        if periods:
            english, chinese, month = periods[0]
            if month:
                if len(month)>2 or not 1<=int(month)<=12:
                    return None
                months = [int(month)]
            else:
                quarter = english or chinese
                if len(quarter)!=1 or quarter not in '1234一二三四':
                    return None
                end = ('1234一二三四'.index(quarter)%4+1)*3
                months = range(end-2,end+1)
        keys = [f'{years[0]}-{m:02}' for m in months]
    rows = [dict(period=k,units=values.get(k)) for k in keys]
    total = sum(values[k] for k in keys) if all(k in values for k in keys) else None
    return dict(model=model,rows=rows,total=total,latest=not years,source=SOURCE,
                license=catalog['license'],credit=catalog['credit'],sha256=catalog['sha256'])
