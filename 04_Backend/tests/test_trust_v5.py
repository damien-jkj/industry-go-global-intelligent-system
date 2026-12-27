import json
import pytest
import httpx
from app import academic_review as review
from app.trust_score import score,ahp,consistency
from test_academic_review import seed,payload


def test_rules():
    assert ahp([[1]*6 for _ in range(6)])['accepted']
    assert [consistency(x) for x in [None,2,5,10,20,21]]==[None,100,85,60,30,0]
    for value,grade in [(85,'A'),(70,'B'),(50,'C'),(49,'D')]:
        a=score('paper',value,[value,value],None,value,[value,value])
        assert a['grade']==grade and a['coverage']==85
    assert score('market',100,[100,80],2024,100,[100,100])['decision']=='auto_publish'
    assert score('market',100,[100,79],2024,100,[100,100])['decision']=='manual_required'


@pytest.mark.parametrize('qscore',[95,65,54,101])
def test_dual_review(monkeypatch,qscore):
    c,item=seed(monkeypatch)
    monkeypatch.setenv('LLM_ENABLED','1')
    monkeypatch.setenv('DEEPSEEK_API_KEY','mock')
    monkeypatch.setenv('DASHSCOPE_API_KEY','mock')
    monkeypatch.setattr(review,'V5',True)
    monkeypatch.setattr(review,'VERSION','academic-admission-v5')
    monkeypatch.setattr(review,'THRESHOLD',70)
    def respond(url,**kw):
        value=payload()
        if 'enable_thinking' in kw['json']:
            value=dict(relevance=qscore,fidelity=95,quote='vehicle buyers in Thailand',risk=False,reason='reviewed')
        return httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),
                              json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(value)}}]})
    monkeypatch.setattr(httpx,'post',respond)
    assert c.post('/api/academic/review',json={'limit':1}).status_code==202
    pending=c.get('/api/academic/candidates').json()['items']
    if qscore==95:
        assert not pending
        a=c.get('/api/sources/DISC-'+item['url_key'][:32]).json()['aiReview']
        assert a['grade']=='A' and a['dataYear']==2024
    elif qscore==65:
        assert not pending
        assert c.get('/api/sources/DISC-'+item['url_key'][:32]).json()['aiReview']['grade']=='B'
    elif qscore==54:
        assert pending[0]['record']['aiReview']['blocks']
    else:
        assert pending[0]['record']['aiReview']['score'] is None



def test_paper_relaxed_gate():
    from app.trust_score import paper_route
    assert paper_route(65,[60,80],[80,80],[])==('B','auto_publish')
    assert paper_route(64.99,[60,80],[80,80],[])[1]=='manual_required'
    assert paper_route(90,[50,95],[80,90],[])==('B','auto_publish')
    assert paper_route(90,[50,96],[80,90],[])[1]=='manual_required'
    assert paper_route(90,[50,95],[79,90],[])[1]=='manual_required'
    assert paper_route(90,[90,95],[70,91],[])[1]=='manual_required'
    assert paper_route(90,[50,95],[80,90],['risk'])[1]=='manual_required'
