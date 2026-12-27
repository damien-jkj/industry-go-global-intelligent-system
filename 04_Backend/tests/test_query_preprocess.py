import json
from types import SimpleNamespace
from app.qa_service import GROUPS,answer_question,retrieve
from app.query_preprocess import prepare_question

def record(id,title,summary):
    return {'id':id,'country':'泰国','industry':'新能源汽车','title':title,'summary':summary,'scope':'一般资料','reviewStatus':'待人工复核'}

def test_normalization_aliases_and_years_preserve_original_meaning():
    raw='  ２０２７年 ＶＡＴ\u200b 与 ＣＫＤ；税率 -2.5%？  '
    p=prepare_question(raw,GROUPS)
    assert p['normalized_question']=='2027年 VAT 与 CKD;税率 -2.5%?'
    assert p['years']==['2027']
    assert '关税税费' in p['topics'] and '本地制造' in p['topics']
    assert {'term':'VAT','search_term':'增值税'} in p['term_expansions']
    assert '-2.5%' in p['retrieval_query'] and '2027' in p['retrieval_query']
    assert len(p['clauses'])==2

def test_acronym_matching_has_boundaries_and_does_not_infer_year():
    p=prepare_question('private development taxation',GROUPS)
    assert p['term_expansions']==[] and p['years']==[]
    p=prepare_question('2027年比较 CBU、CKD 与 SKD；2027年 GMV 怎样？',GROUPS)
    assert p['years']==['2027']
    aliases={x['term']:x['search_term'] for x in p['term_expansions']}
    assert aliases['CKD']=='全散件组装' and aliases['SKD']=='半散件组装'
    assert '本地制造' in p['topics'] and '市场与需求' in p['topics']

def test_vat_acronym_retrieves_chinese_policy_without_accepting_research_as_law():
    policy=record('TAX','进口关税与税费','进口税需要结合归类核验')
    paper=dict(record('PAPER','税费研究','关税与购买行为调查'),research={'abstract':'研究'})
    direct,_=retrieve('ＶＡＴ 怎么核查？','泰国','新能源汽车',[policy,paper])
    assert [r['id'] for r in direct]==['TAX']
    wrong=dict(policy,id='OTHER',country='越南')
    direct,comparison=retrieve('VAT','泰国','新能源汽车',[wrong])
    assert not direct and [r['id'] for r in comparison]==['OTHER']

def test_explicit_acronym_topic_overrides_history_and_no_extra_model_calls(monkeypatch):
    monkeypatch.setenv('LLM_ENABLED','1');monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic-test-key')
    calls=[]
    def respond(messages):
        calls.append(messages)
        return {'direct_answers':[{'text':'组装条件待核验','source_ids':['ASSEMBLY']}],'analogies':[],'gaps':[]}
    monkeypatch.setattr('app.qa_service.model_json',respond)
    original='ＣＫＤ 呢？'
    body=SimpleNamespace(country='泰国',industry='新能源汽车',question=original,history=[{'role':'user','content':'泰国进口税费怎么查'},{'role':'assistant','content':'之前的回答'}])
    assembly=record('ASSEMBLY','本地组装制造','当地整车制造条件')
    result=answer_question(body,[assembly,record('TAX','关税税费','进口税说明')])
    assert len(calls)==1
    supplied=json.loads(calls[0][1]['content'])
    assert supplied['question']==original
    assert {r['id'] for r in supplied['target_evidence']}=={'ASSEMBLY'}
    assert result['query_preprocessing']['used_history'] is False
    assert result['query_preprocessing']['topics']==['本地制造']

def test_short_followup_still_uses_history_and_empty_question_has_no_invented_terms(monkeypatch):
    monkeypatch.setenv('LLM_ENABLED','1');monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic-test-key')
    monkeypatch.setattr('app.qa_service.model_json',lambda _: {'direct_answers':[{'text':'税费依据','source_ids':['TAX']}],'analogies':[],'gaps':[]})
    body=SimpleNamespace(country='泰国',industry='新能源汽车',question='具体呢？',history=[{'role':'user','content':'VAT怎么查'},{'role':'assistant','content':'上轮回答'}])
    result=answer_question(body,[record('TAX','关税税费','进口税需要核对')])
    assert result['query_preprocessing']['used_history'] is True
    assert prepare_question(' \u200b ',GROUPS)['retrieval_query']==''
