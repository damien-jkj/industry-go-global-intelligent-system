"""Annual observations shared by chat and the market gap view."""
import re
from collections import defaultdict

SALES = '电动乘用车销量'
SHARE = '电动车占新车销量'
STOCK = '电动乘用车保有量'
POINTS = '公共充电接口数量'
IMPORTS = '纯电动乘用车进口额'
UNITS = {SALES:'辆', SHARE:'%', STOCK:'辆', POINTS:'个', IMPORTS:'美元'}
YEAR = r'(?<!\d)20\d\d(?!\d)'


def series(metrics,name):
    grouped=defaultdict(dict)
    for m in metrics:
        if (m['metric']==name and m['unit']==UNITS[name] and m['basis']=='统计值'
                and not m.get('qualifier') and re.fullmatch(YEAR,m['period'])):
            grouped[int(m['period'])][m['value']]=m['source_id']
    return grouped


def display(value,unit):
    if isinstance(value,float) and value.is_integer():value=int(value)
    if unit=='美元':return f'{value:,.2f} 美元'
    return f'{value:,}' + (' ' if unit!='%' else '') + unit


def market_context(metrics):
    """Comparable indicators provide context only, never substitute for a gap."""
    result=[]
    for name in (SALES,SHARE,IMPORTS,POINTS):
        data=series(metrics,name)
        if not data:continue
        year=max(data)
        if len(data[year])!=1:continue
        value,sid=next(iter(data[year].items()))
        result.append(dict(metric=name,period=str(year),unit=UNITS[name],value=value,source_id=sid))
    return result
