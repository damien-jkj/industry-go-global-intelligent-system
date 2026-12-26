from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from test_academic import client


def test_direction_filters():
    c=client('enterprise')
    for params in [dict(growing=True,falling=True),dict(declining=True,rising=True)]:
        filtered=c.post('/api/decision/trade/research',json=params).json()['cloud']
        assert filtered and all((r['growth']>0)==bool(params.get('growing')) and
                                (r['change']>0)==bool(params.get('rising')) for r in filtered)

def test_coverage_and_segments():
    c=client('enterprise')
    data=c.get('/api/decision/trade/overview').json()
    assert data['count']>5000 and data['issues']
    assert len(data['markets'])==156
    assert data['coverage']['GBR']['2025']['missing']==[]
    months=c.get('/api/decision/trade/FJI/2025').json()['months']
    assert data['coverage']['FJI']['2025']['missing']==[i+1 for i,n in enumerate(months) if n is None]
    report=c.post('/api/decision/trade/research',json={}).json()
    assert report['version']==data['version']
    assert len(report['cloud'])==report['eligible']
    assert len({r['group'] for r in report['cloud']})==4
    for r in report['items']:
        assert r['total']==data['markets'][r['code']][-1]['2025'][0]


def test_private_report():
    c=client('enterprise')
    url='/api/decision/notebooks'
    note={'title':'英国 <分析>','body':'A & B','bars':{'英国':100}}
    key=c.post(url,json=note).json()['id']
    assert c.get(url+'/'+key).json()==note
    assert c.post(url,json=note).json()['id']!=key
    assert len(c.get(url).json())==2
    other=client('admin')
    assert not other.get(url).json()
    assert other.get(url+'/'+key).status_code==404
    with ZipFile(BytesIO(c.post('/api/decision/export-word',json=note).content)) as doc:
        root=ET.fromstring(doc.read('word/document.xml'))
        assert 'A & B' in ''.join(root.itertext())
