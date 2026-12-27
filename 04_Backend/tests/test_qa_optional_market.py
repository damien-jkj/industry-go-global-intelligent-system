from test_auth_versions import session


def test_optional_market():
    c = session('enterprise')
    def ask(q,mode='standard'):
        return c.post('/api/qa',json=dict(strategy='lookup',industry='新能源汽车',review_mode=mode,question=q)).raise_for_status().json()
    r = ask('近两年电动乘用车销量趋势如何？')
    assert len(r['direct_answers']) >= 2 and r['evidence'] and not r['model_used']
    assert ask('泰国电动乘用车销量')['markets']==['泰国']
    assert not ask('需要哪些认证？')['markets']
    assert not ask('电动乘用车销量','strict')['unreviewed_source_ids']
    assert not ask('某未知品牌销量')['direct_answers']
