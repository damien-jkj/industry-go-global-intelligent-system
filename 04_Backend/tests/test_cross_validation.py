import pytest
from app.market_agent import reconcile
from app.review_validation import metrics


def test_sources():
    def point(name,value,coverage='BEV'):
        return dict(origin=name,value=value,coverage=coverage,id=name,qualifier='')
    a=point('国际能源署 IEA',100)
    assert reconcile([a,point('Our World in Data',100)])['count']==1
    assert reconcile([a,point('B',95)])['verdict']=='多源一致'
    assert reconcile([a,point('B',94)])['value'] is None
    assert reconcile([a,point('B',100,'PHEV')])['conflict']


def test_labels():
    y=[dict(id=i,label=i%2) for i in range(4)]
    p=[dict(id=i,decision='auto_publish' if i<2 else 'manual_required') for i in range(4)]
    assert metrics(y,p)['F1']==0.5
    assert metrics(y,p)['errors']==[0,3]
    with pytest.raises(ValueError):
        metrics(y[:-1],p)

