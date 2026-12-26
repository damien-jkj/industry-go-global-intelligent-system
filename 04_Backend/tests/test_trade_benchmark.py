from test_academic import client
from app.trade_benchmark import metrics
from app.trade_research import reliability, detail, evaluate, Plan


def test_history():
    c=client('enterprise')
    result=c.post('/api/decision/trade/benchmark',json={}).json()
    assert result['count']==5
    assert result['average']['当前偏好']==result['average']['熵权 TOPSIS']
    assert all(0<=m['hit']<=1 and 0<=m['ndcg']<=1 for m in result['average'].values())
    assert c.post('/api/decision/trade/benchmark',json={'year':2020}).json()['count']==0
    assert metrics(['B','A'],{'A':2,'B':1},1)['hit']==0


def test_missing_and_conflicts():
    idx={('GBR','2025'):{0:(120,10,'valid'),156:(50,None,'missing')}}
    for i in range(1,13):
        idx['GBR',f'2025{i:02}']={0:(10,None,'missing')}
    def quality():
        return reliability(detail('GBR',2025,{},idx))['score']
    assert quality()==85
    idx['GBR','202501'][0]=(100,None,'missing')
    assert quality()==70
    del idx['GBR','202501']
    assert quality()<70


def test_no_lookahead():
    idx={(c,str(y)):{0:((y-2019)*n*1e7,None,'missing'),156:(100,None,'missing')}
         for c,n in [('GBR',1),('MEX',2)] for y in range(2020,2024)}
    before=evaluate(Plan(year=2023),idx,{},compare=True)
    idx['GBR','2024']={0:(1e10,None,'missing')}
    assert before==evaluate(Plan(year=2023),idx,{},compare=True)
    assert before['规模']==['MEX','GBR']
