import httpx
from test_academic import client
from app import trade_agents as service

url='/api/decision/agents/'


def sample(task,code,value):
    num=next(k for k,v in service.REPORTERS.items() if v==code)
    return dict(cmdCode='870380',flowCode='M',partner2Code=0,customsCode='C00',motCode=0,
                period=task['period'],partnerCode=task['partner'],freqCode='A',primaryValue=value,reporterCode=int(num))


def test_repair(monkeypatch):
    admin=client()
    user=client('enterprise')
    assert user.get(url+'history').status_code==403
    assert user.post(url+'run',json={'plan':{}}).status_code==403
    plan=admin.post(url+'plan',json={}).json()
    _,_,_,index=service.load()
    for task in plan['tasks']:
        if len(task['period'])!=4:continue
        for code in task['codes']:
            candidate=sample(task,code,1000000)
            if service.validate(task,[candidate],index)[0]:break
        else:continue
        break
    else:raise AssertionError('no candidate')
    assert service.validate(task,[candidate,candidate],index)[1][code]
    assert service.validate(task,[dict(candidate,cmdCode='other')],index)[1][code]
    def mock(endpoint,**kwargs):
        assert endpoint.startswith('https://comtradeapi.un.org/')
        return httpx.Response(200,request=httpx.Request('GET',endpoint),json={'data':[candidate]})
    monkeypatch.setattr(service.httpx,'get',mock)
    body=dict(plan={},batch=task['key'],version=plan['version'])
    result=admin.post(url+'run',json=body)
    assert result.status_code==200,result.text
    assert result.json()['added']==[code]
    assert admin.post(url+'run',json=body).status_code==409
    assert service.load()[3][code,task['period']][task['partner']][0]==1000000
    assert admin.get(url+'history').json()[0]['state']=='已补采'
    assert admin.post(url+'plan',json={}).json()['version']!=plan['version']


def test_external_failure(monkeypatch):
    c=client()
    plan=c.post(url+'plan',json={}).json()
    def fail(*a,**kw):raise httpx.ReadTimeout('timeout')
    monkeypatch.setattr(service.httpx,'get',fail)
    body=dict(plan={},batch=plan['tasks'][0]['key'],version=plan['version'])
    assert c.post(url+'run',json=body).status_code==502
    assert c.get(url+'history').json()[0]['state']=='中断'
    assert c.post(url+'run',json=body).status_code==429
    assert service.load()[0]==plan['version']


def test_rotate_empty_table(monkeypatch):
    c=client()
    plan=c.post(url+'plan',json={}).json()
    first=plan['tasks'][0]['key']
    monkeypatch.setattr(service.httpx,'get',lambda endpoint,**kwargs:
        httpx.Response(200,request=httpx.Request('GET',endpoint),json={'data':[]}))
    body=dict(plan={},batch=first,version=plan['version'])
    result=c.post(url+'run',json=body).json()
    assert result['before']==result['after']
    assert c.post(url+'plan',json={}).json()['tasks'][-1]['key']==first
