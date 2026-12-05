from copy import deepcopy

from team_memory.answering.adoption_guard import guard_adoption
from team_memory.contracts.validation import check_answer
from team_memory.mcp_gateway.config import pipeline_features
from tests.test_history_answer import bundle


def response(b, text, refs):
    from team_memory.answering.history import _answer
    return _answer(b,[('reported_fact',text,refs)])


def test_supported_direct_and_unrelated_source_or_proposal_motion():
    query = 'Which value did Quartz formally adopt?'
    decision = 'The committee adopted 14 for Quartz.'
    b = bundle(['Quartz measured 14.',decision],query,[])
    good = response(b,decision,['s1'])
    assert guard_adoption(b,good)==good
    for a in [response(b,'14',['s0']), response(b,decision,['s0']), response(b,'The committee adopted 41 for Quartz.',['s1'])]:
        assert guard_adoption(b,a)['outcome']=='abstained'
    b = bundle(['The board adopted a proposal to investigate Quartz.'],query,[])
    assert guard_adoption(b,response(b,'14',['s0']))['outcome']=='abstained'


def test_review_conflict_with_measurements_supports_only_scoped_abstention():
    b = bundle(['Quartz measured 11.','Quartz measured 14.'],'Which value did Quartz formally adopt?',[(0,1)])
    a = guard_adoption(b,response(b,'Quartz adopted 14.',['s1','r0']))
    assert a['outcome']=='abstained'
    assert set(a['claims'][0]['evidence_ids'])=={'s0','s1','r0'}
    assert 'review' in a['original_text']
    assert 'cited evidence' in a['reason']
    b['evidence'].pop()
    a = guard_adoption(b,response(b,'14',['s0']))
    assert a['outcome']=='abstained' and not a['claims']


def test_unrecognized_question_and_existing_abstention_are_preserved():
    b = bundle(['Quartz measured 14.'],'What did Quartz measure?',[])
    a = response(b,'14',['s0'])
    assert guard_adoption(b,a) is a
    assert 'adoption_guard' not in pipeline_features('standard')
    assert 'adoption_guard' not in pipeline_features('adaptive')


def test_anonymous_decision_requires_attribute_scope_links_value_units_and_citation():
    b = bundle(['솔항 실측한 나사 수는 11개였다.','솔항 실측한 나사 수는 14개였다.',
                '위원회는 업무에 적용할 나사 수를 14개로 채택했다.'],
               '솔항의 채택한 값은?',[(0,1),(0,2),(1,2)])
    valid='솔항에서 채택한 값은 14개입니다.'
    good=response(b,valid,['s2'])
    assert guard_adoption(b,good)==good
    for text,ref in [(valid,'s0'),(valid.replace('14개','14명'),'s2'),(valid.replace('솔항','강항'),'s2')]:
        assert guard_adoption(b,response(b,text,[ref]))['outcome']=='abstained'
    for text in ['강항 실측한 나사 수는 14개였다.', '솔항 별관 실측한 나사 수는 14개였다.']:
        other=deepcopy(b)
        other['snapshot']['sources'].append(dict(id='other',text=text))
        assert guard_adoption(other,good)['outcome']=='abstained'
    b['snapshot']['proposals'].pop()
    assert guard_adoption(b,good)['outcome']=='abstained'
