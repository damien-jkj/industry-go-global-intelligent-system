"""Active product scope. Historical records remain stored, without relabelling."""
from typing import Literal
from sqlalchemy import func,or_
Industry=Literal['新能源汽车']
INDUSTRY='新能源汽车'

def in_scope(record):
    if 'industry' in record:return record['industry']==INDUSTRY
    return INDUSTRY in record.get('industries',[])

def candidate_scope(column):
    # JSON array matching works on both MySQL and the isolated SQLite test DB.
    # Legacy arrays contain at most three supported industries. Extract scalars
    # so escaped Unicode and literal Unicode JSON behave identically.
    return or_(*(func.replace(func.json_extract(column,f'$.industries[{i}]'),'"','')==INDUSTRY for i in range(3)))

def candidate_record(record):
    return dict(record,industries=[INDUSTRY])

def academic_params(params):
    # Also normalize saved pre-scope schedules, never reuse old broad industries.
    return dict(params,industries=[INDUSTRY])
