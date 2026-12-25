from unittest.mock import patch
from app.admission import admit
from test_auth_versions import session


def sample(**changes):
    obs = dict(metric='电动车占新车销量', period='2023', value=12, unit='%', basis='统计值')
    return dict(id='a', country='泰国', industry='新能源汽车', kind='市场数据',
                publisher='Our World in Data', originalPublisher='国际能源署 IEA',
                url='https://ourworldindata.org/grapher/electric-car-sales-share?tab=table&country=THA',
                summary='unsafe', observations=[{**obs, **changes}], reviewStatus='待人工复核')


def test_only_measured_values():
    row = sample()
    result, = admit([row], 'standard')
    assert result['admission']=='rule' and 'unsafe' not in str(result)
    assert result['reviewStatus']=='待人工复核' and row['summary']=='unsafe'
    for invalid in [sample(value=101),sample(value=True),sample(value=-1),sample(period='2999'),
                    sample(unit='辆'),sample(basis='预测'),dict(row,version=2),
                    dict(row,country='德国'),dict(row,kind='政策公告'),dict(row,url=row['url']+'x')]:
        assert not admit([invalid], 'standard')
    assert not admit([row, dict(sample(value=13),id='b')], 'standard')


def test_risk_modes():
    academic = dict(sample(),kind='学术研究与行业调查',reviewStatus='AI审核通过',aiReview={'score':88},aiReviewedAt='2026-01-01')
    assert admit([academic],'standard')[0]['admission']=='ai'
    assert not admit([dict(academic,kind='政策公告')],'standard')
    assert not admit([academic],'strict')
    assert admit([dict(academic,reviewStatus='已人工复核')],'strict')[0]['admission']=='human'


def test_standard_scan_qa():
    c = session('analyst')
    params = dict(industry='新能源汽车', review_mode='standard')
    scan = c.post('/api/decision/scan',json=dict(params,countries=['泰国'])).raise_for_status().json()
    assert scan['review_mode']=='standard' and scan['sources']
    assert all(r['admission']=='rule' for r in scan['sources'].values())
    with patch('app.qa_service.retrieve',return_value=([],[])) as search, patch('app.qa_service.general_analysis') as fallback:
        res=c.post('/api/qa',json=dict(params,country='泰国',question='电动车销量'))
        assert res.json()['detail']['code']=='NO_STANDARD_EVIDENCE'
        assert set(scan['sources'])=={r['id'] for r in search.call_args.args[-1] if r['country']=='泰国'}
        fallback.assert_not_called()
    strict=c.post('/api/decision/scan',json=dict(params,countries=['泰国'],include_pending=False)).json()
    assert strict['review_mode']=='strict' and not strict['sources']
