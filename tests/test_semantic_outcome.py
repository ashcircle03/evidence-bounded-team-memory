import json
from types import SimpleNamespace

import pytest

from team_memory.answering.answer_review import review_answer


class Stub:
    def __init__(self, replies):
        self.replies = list(replies)
        self.packets = []

    def chat(self, messages, **kwargs):
        self.packets.append(json.loads(messages[-1].content))
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(self.replies.pop(0))))


def decision(outcome, items=(), missing=''):
    return dict(requested_relation='service window', fixed_conditions=[], missing_premise=missing,
                outcome=outcome, conclusions=list(items))


def row(scope, time):
    text = f'{scope} service begins at {time}.'
    return dict(text=text, scope=scope, support=[dict(id='s1', quote=text)])


@pytest.fixture
def bundle():
    return dict(query=dict(text='When does service start?', conditions=[]),
                snapshot=dict(id='x', proposals=[]), unresolved_proposal_ids=[],
                evidence=[dict(id='s1', kind='source', conditions=[],
                               quote='Indoor service begins at noon. Outdoor service begins at dusk.')])


def run(bundle, original, *replies):
    reader = SimpleNamespace(quality_features=('semantic_outcome',), llm=Stub(replies))
    audit = {}
    answer = review_answer(reader, bundle, original, audit)
    return answer, reader.llm, audit['semantic_outcome']


def test_changed_type_binds_conditions_and_uses_existing_renderer(bundle):
    original = {'outcome':'abstained','snapshot_id':'x'}
    first = decision('conditional', [row('Indoor','noon'), row('Outdoor','dusk')])
    response, calls, audit = run(bundle, original, first, {'justified':True, 'reason':'Different service schedules.'})
    assert 'proposed' not in calls.packets[0] and 'outcome' not in calls.packets[0]
    assert len(calls.packets)==2 and audit['action']=='changed'
    assert response['outcome']=='conditional'
    assert [c['evidence_ids'] for c in response['claims']]==[['s1'],['s1']]
    assert all(label in response['original_text'] for label in ['Indoor','Outdoor','noon','dusk'])


def test_unchanged_preserves_answer_object_and_never_rewrites(bundle):
    original = {'outcome':'conditional', 'opaque':'keep'}
    response, calls, audit = run(bundle, original, decision('conditional'))
    assert response is original and len(calls.packets)==1
    assert audit['action']=='unchanged'


def test_relation_unsupported_despite_literal_quote_preserves_abstention(bundle):
    bundle['query']['text'] = 'When are wages paid?'
    original = {'outcome':'abstained','snapshot_id':'x'}
    first = decision('answered', [row('Indoor','noon')])
    response, calls, audit = run(bundle, original, first, {'justified':False, 'reason':'Quote describes service hours.'})
    assert response is original and len(calls.packets)==2 and audit['action']=='insufficient_justification'


def test_fabricated_span_falls_back_before_verification(bundle):
    original = {'outcome':'abstained','snapshot_id':'x'}
    response, calls, audit = run(bundle, original, decision('answered', [row('Indoor','midnight')]))
    assert response is original and len(calls.packets)==1 and audit['action']=='fallback'


def test_protected_conflicts(bundle):
    original = {'outcome':'conflict'}
    assert run(bundle,original)[0] is original
    original = {'outcome':'abstained'}
    bundle['unresolved_proposal_ids']=['p']
    assert run(bundle,original)[0] is original


def test_legacy_early_abstention_is_reconsidered(bundle):
    llm = Stub([decision('abstained', missing='No evidence.')])
    reader = SimpleNamespace(llm=llm, quality_features=('answer_review','semantic_outcome'))
    original = {'outcome':'abstained'}
    audit={'assessment':{'decision':'early abstention'}}
    assert review_answer(reader,bundle,original,audit) is original
    assert len(llm.packets)==1 and audit['semantic_outcome']['action']=='unchanged'


def test_missing_premise_required_to_overturn_positive(bundle):
    original={'outcome':'answered','snapshot_id':'x'}
    response, calls, audit = run(bundle, original, decision('abstained'))
    assert response is original and len(calls.packets)==1 and audit['action']=='fallback'
