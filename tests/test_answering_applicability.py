"""Regression cases for optional evidence applicability and guarded review."""
import json
from types import SimpleNamespace

from team_memory.answering.applicability import review_applicability
from team_memory.answering.grounding import repair_grounding


def reader(decision):
    def chat(messages, **kwargs):
        assert len(messages) == 2
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(decision)))
    return SimpleNamespace(llm=SimpleNamespace(chat=chat))


def example():
    docs = ['North Flight 4 uses a jet.', 'West Flight 4 uses a propeller.']
    evidence = [dict(id=f'e{n}', kind='source', source_id=f's{n}', quote=text, conditions=[],
                     speaker='recorder', observed_at='2026-01-01') for n,text in enumerate(docs,1)]
    bundle = dict(query=dict(text='Which aircraft operated Flight 4?',conditions=[]), evidence=evidence,
                  unresolved_proposal_ids=[], snapshot=dict(proposals=[]))
    answer = dict(snapshot_id='snapshot',outcome='answered',claims=[dict(text='A jet',evidence_ids=['e1'])],
                  original_text='A jet [1].',unattributed=[],reason=None)
    return bundle,answer


def test_distinct_entities_in_text_support_conditional_answer():
    bundle,answer = example()
    claims = [dict(answer=e['quote'],quote=e['quote'],entity=e['quote'].split()[0],evidence_id=e['id'])
              for e in bundle['evidence']]
    model = reader(dict(outcome='conditional',reason='Two carriers',missing_requirement='',claims=claims))
    result,errors = repair_grounding(model,bundle,dict(revised=True),answer,[],check_scope=True,guarded=True)
    assert not errors
    assert result['outcome'] == 'conditional'
    assert [c['evidence_ids'] for c in result['claims']] == [['e1'],['e2']]


def test_added_requirement_cannot_retract_answer():
    bundle,answer = example()
    model = reader(dict(outcome='abstained',reason='No primary carrier',missing_requirement='primary',claims=[]))
    trace = dict(revised=True)
    result,_ = repair_grounding(model,bundle,trace,answer,[],check_scope=True,guarded=True)
    assert result == answer
    assert 'explicit requirement' in trace['grounding_rejection']


def test_applicability_can_retain_two_premises_and_reject_a_spurious_quote():
    bundle,answer = example()
    premises = [dict(evidence_id=e['id'],quote=e['quote']) for e in bundle['evidence']]
    decision = dict(verdict='replace',reason='Both records are needed',
                    claims=[dict(answer='Two carriers operated flights under this number.',premises=premises)])
    result,errors = review_applicability(reader(decision),bundle,answer,[],{})
    assert not errors and result['claims'][0]['evidence_ids'] == ['e1','e2']
    premises[0]['quote'] = 'a different source'
    trace = {}
    result,errors = review_applicability(reader(decision),bundle,answer,[],trace)
    assert result == answer and errors
    assert trace['applicability']['action'] == 'rejected'


def test_preflight_abstention_does_not_publish_unsupported_rationale():
    from team_memory.answering.evidence_first import assess
    bundle,_ = example()
    bundle['snapshot']['id'] = 'snapshot'
    decision = dict(requirements=['flight'],decision='insufficient',
                    explanation='A related record mentioned a different flight.',findings=[])
    trace = {}
    result = assess(reader(decision),bundle,trace)
    assert result['outcome']=='abstained' and not result['claims']
    assert 'different flight' in trace['response'] and 'different flight' not in result['reason']


def test_preflight_requires_independent_entities_for_conditional():
    from team_memory.answering.evidence_first import assess
    bundle,_ = example()
    bundle['snapshot']['id'] = 'snapshot'
    findings = [dict(source=e['id'],quote=e['quote'],referent=e['quote'].split()[0],answer=e['quote'])
                for e in bundle['evidence']]
    decision = dict(requirements=['aircraft'],decision='distinct_referents',explanation='Two carriers',findings=findings)
    assert assess(reader(decision),bundle,{})['outcome']=='conditional'
    findings[1]['source'] = 'c2'
    trace = {}
    assert assess(reader(decision),bundle,trace) is None
    assert 'fallback' in trace


def test_record_lookup_keeps_owner_metric_and_version_together():
    from team_memory.answering.evidence_first import missing_record_scope
    question = '가을 개발팀에서 v2의 검증 주기는 무엇인가요?'
    records = ['가을 개발팀 회의록\nv2.1 검증 주기는 3일이다.',
               '외부 개발팀 회의록\nv2 검증 주기는 4일이다.',
               '가을 개발팀 회의록\nv2 검증 대상은 전체다.']
    assert missing_record_scope(question,records)
    assert not missing_record_scope(question,records+['가을 개발팀 회의록\nv2 검증 주기는 5일이다.'])
    assert not missing_record_scope(question,records[:1])


def test_bound_conditional_uses_source_anchored_name_with_separate_value():
    from team_memory.answering.evidence_first import assess
    bundle,_ = example()
    bundle['snapshot']['id']='snapshot'
    findings = [dict(source=e['id'],quote=e['quote'],referent=e['quote'].split()[0],answer=e['quote'].split()[-1])
                for e in bundle['evidence']]
    decision=dict(requirements=['aircraft'],decision='distinct_referents',explanation='Two operators',findings=findings)
    assert assess(reader(decision),bundle,{}) is None
    result=assess(reader(decision),bundle,{},bind_scope=True)
    assert result['outcome']=='conditional' and 'North' in result['claims'][0]['text']
    findings[0]['referent']='Unknown airline'
    assert assess(reader(decision),bundle,{},bind_scope=True) is None


def test_conclusion_review_rejects_draft_citations_and_preserves_conflict_group():
    from team_memory.answering.answer_review import apply_review,AnswerReview
    import pytest
    bundle,answer=example()
    bundle['snapshot']['id']='snapshot'
    data=dict(rationale='Two operators',outcome='conditional',conclusions=[
        dict(text=e['quote'].split()[-1],scope=e['quote'].split()[0],support=[dict(id=e['id'],quote=e['quote'])])
        for e in bundle['evidence']])
    reviewed=apply_review(bundle,answer,AnswerReview(**data),rewrite=False)
    assert reviewed['outcome']=='conditional'
    assert [c['evidence_ids'] for c in reviewed['claims']]==[['e1'],['e2']]
    data['conclusions'][1]['support'][0]['id']='c2'
    with pytest.raises(KeyError):
        apply_review(bundle,answer,AnswerReview(**data),rewrite=True)
    data.update(outcome='conflict',conclusions=[])
    assert apply_review(bundle,answer,AnswerReview(**data),rewrite=True) is answer


def test_selective_review_keeps_direct_facts_and_challenges_contingent_advice():
    from team_memory.answering.premise_check import needs_premise_check
    _,answer=example()
    assert not needs_premise_check('Which aircraft was used?',answer,answer,{})
    conditional_advice=dict(answer,original_text='Eligibility depends on the policy.')
    assert needs_premise_check('Will I qualify?',answer,conditional_advice,{})
    assert needs_premise_check('When?',dict(answer,outcome='conflict'),dict(answer,outcome='conditional'),{})
