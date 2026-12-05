from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from team_memory.answering.evidence_first import assess
from team_memory.answering.direct import direct_from_assessment


def packet(question, text, referent, answer):
    witness=dict(id='e1',kind='source',source_id='s',conditions=[],
                 quote=text,start=0,end=len(text))
    bundle=dict(snapshot=dict(id='p',sources=[dict(id='s',text=text)],proposals=[]),
                query=dict(text=question,time_scope='current',as_of=None,conditions=[]),
                unresolved_proposal_ids=[], evidence=[witness])
    assessment=dict(requirements=['subject','property'],decision='supported',explanation='Direct statement',
                    findings=[dict(source='e1',quote=text,referent=referent,answer=answer)])
    return bundle,assessment


@pytest.mark.parametrize('args', [
    ('Which coating covers the Mica panel?', 'The Mica panel uses a copper coating.', 'Mica panel', 'copper'),
    ('Who maintains Elm pier?', 'Nadia maintains Elm pier.', 'Elm pier', 'Nadia'),
    ('해뜰 배지의 색상은 무엇인가?', '해뜰 배지의 색상은 연두색이다.', '해뜰 배지', '연두색'),
])
def test_direct_reuses_one_model_call_and_full_source(args):
    import json
    bundle,assessment=packet(*args)
    llm=Mock()
    llm.chat.return_value.message.content=json.dumps(assessment)
    trace={}
    result=assess(SimpleNamespace(llm=llm),bundle,trace,direct_answer=True)
    assert result['original_text']==bundle['evidence'][0]['quote']+' [1]'
    assert result['claims'][0]['evidence_ids']==['e1'] and trace['direct_source']=='e1'
    llm.chat.assert_called_once()


@pytest.mark.parametrize('case', ['conflict','conditional','denial','question-denial','second-source',
                                 'missing-source-tail','state','date','yes-no','nonliteral','cross-language'])
def test_risk_cases_fall_through(case):
    from team_memory.answering.evidence_first import EvidenceAssessment
    question='Where is the Pine vessel parked?'
    text='The Pine vessel is parked at Ember Pier.'
    if case=='conditional':text='The Pine vessel is parked at Ember Pier if the tide is low.'
    if case=='denial':text='The Pine vessel is not parked at Ember Pier.'
    if case=='date':text='The Pine vessel was parked at Ember Pier in 2025.'
    if case=='question-denial':question='Where is the Pine vessel not parked?'
    if case=='yes-no':question='Is the Pine vessel parked there?'
    if case=='cross-language':question='Pine 선박의 정박지는 어디인가?'
    bundle,a=packet(question,text,'Pine','Ember Pier')
    if case=='nonliteral':a['findings'][0]['answer']='Bay Pier'
    if case=='conflict':bundle['snapshot']['proposals']=[{'id':'one'}]
    if case=='second-source':bundle['snapshot']['sources'].append(dict(id='else',text='Other record'))
    if case=='missing-source-tail':bundle['snapshot']['sources'][0]['text']+=' Only in autumn.'
    if case=='state':bundle['evidence'].append(dict(kind='review_state'))
    assert direct_from_assessment(bundle,EvidenceAssessment.model_validate(a)) is None


@pytest.mark.parametrize('question,text,value', [
    ('Where is the suitcase?', 'The suitcase owner is Mara.', 'Mara'),
    ('Where is the suitcase?', 'The suitcase owner is at Ember Pier.', 'Ember Pier'),
    ('Who owns the suitcase?', 'Mara transports the suitcase.', 'Mara'),
    ('What is the capacity of the suitcase?', 'The suitcase owner is Mara.', 'Mara'),
    ('가방은 어디에 있나?', '가방의 소유자는 마라이다.', '마라'),
    ('가방 장식의 색상은 무엇인가?', '장식 가방의 색상은 청록색이다.', '청록색'),
    ('가방 겉감의 색상은 무엇인가?', '가방 안감의 색상은 청록색이다.', '청록색'),
    ('가방 열쇠는 어디에 보관되나?', '가방 손잡이 보관 장소는 솔방이다.', '솔방'),
])
def test_supported_verdict_cannot_substitute_another_property(question, text, value):
    from team_memory.answering.evidence_first import EvidenceAssessment
    referent = '가방' if '가방' in question else 'suitcase'
    bundle, raw = packet(question, text, referent, value)
    assert direct_from_assessment(bundle, EvidenceAssessment.model_validate(raw)) is None
