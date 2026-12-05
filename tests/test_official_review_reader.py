import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from team_memory.answering.official_review import activates, assess_official, capture
from team_memory.contracts.official_history import render_history


def example():
    pair = ['a', 'b']
    snapshot = dict(id='s', revision=3, proposals=[], review_events=[
        dict(source_ids=pair, subject=subject, revision=n, actor='chair', choice=choice, at='now')
        for n, (subject, choice) in enumerate([('speed','approve'), ('speed','reject'), ('size','approve')],1)])
    scope = dict(snapshot_id='s', subject=None, source_ids=pair)
    bundle = dict(snapshot=snapshot, query=dict(text='What is the disposition?', conditions=[]),
                  unresolved_proposal_ids=['pending'], evidence=[
                      dict(id='h', kind='official_history', history_scope=scope, conditions=[],
                           quote=render_history(snapshot, scope)),
                      dict(id='o', kind='source', source_id='a', quote='The board deferred deployment.', conditions=[])])
    row = dict(kind='latest', text='Rejected.', ledger='h', pair=pair, subject='speed', revisions=[2], originals=[])
    return bundle, row


def run(bundle, row, intent='official', supported=True):
    reader = Mock()
    reader.llm.chat.side_effect = [SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))
        for data in (dict(intent=intent, rationale='reason', findings=[row]),
                     dict(rationale='checked', supported=supported))]
    with capture() as events:
        answer = assess_official(reader, bundle, {})
    assert len(events) == 1
    return answer, events[0]


def test_current_per_subject_even_with_internal_pending():
    bundle, row = example()
    assert activates(bundle) and not activates(dict(evidence=bundle['evidence'][1:]))
    answer, trace = run(bundle, row)
    assert trace['before_final_review'] == answer
    assert answer['claims'][0]['evidence_ids'] == ['h']
    assert run(bundle, row, 'ordinary')[0] is None
    assert run(bundle, row, supported=False)[0]['outcome'] == 'abstained'


@pytest.mark.parametrize('change', [dict(revisions=[1]), dict(subject='size'),
    dict(kind='absent', revisions=[]), dict(kind='absent', revisions=[], pair=['c','d'])])
def test_reject_wrong_scope_or_revision(change):
    bundle, row = example()
    answer, trace = run(bundle, dict(row, **change))
    assert trace['failure'] and answer['outcome'] == 'abstained'


def test_absence_and_operations():
    bundle, row = example()
    absent = dict(row, kind='absent', revisions=[], subject='mass', text='No action recorded.')
    assert run(bundle, absent)[0]['outcome'] == 'answered'
    op = dict(row, kind='operation', ledger=None, revisions=[], text='Deployment was deferred.')
    assert run(bundle, op, 'operation')[0]['outcome'] == 'abstained'
    op['originals'] = [dict(id='o', quote='The board deferred deployment.')]
    assert run(bundle, op, 'operation')[0]['claims'][0]['evidence_ids'] == ['o']
    bundle['evidence'][0]['quote'] = '{}'
    assert run(bundle, absent)[0]['outcome'] == 'abstained'


def test_unlabelled_action_cannot_be_evaded_by_inventing_subject():
    bundle, row = example()
    bundle['snapshot']['review_events'][0]['subject'] = None
    evidence = bundle['evidence'][0]
    evidence['quote'] = render_history(bundle['snapshot'], evidence['history_scope'])
    _, trace = run(bundle, dict(row, kind='absent', subject='invented', revisions=[]))
    assert trace['error_code'] == 'MODEL_OUTPUT_INVALID'


def test_gateway_feature_and_errors(tmp_path, monkeypatch):
    from team_memory.adapters.base import request
    from team_memory.adapters.runtime import READBACK_FEATURES, connect, readers
    from team_memory.contracts.ports import CallContext
    from team_memory.mcp_gateway.config import _mock_components, READ

    parts = _mock_components()
    assert 'official_review' not in READBACK_FEATURES
    retrieval, answering = readers(llm=parts['llm'], embed_model=parts['embed'], tokenizer=parts['tokenizer'],
                                   quality_features=(*READBACK_FEATURES, 'official_review'))
    gw = connect(tmp_path/'records', workspace_id='w', retrieval_factory=retrieval,
                 answering_factory=answering, generate=parts['generate'])
    ctx = CallContext('w', 'user', READ | {'records:write', 'review:record_event'})

    def call(port, op, payload):
        return port.handle(request(op, payload, workspace_id='w', request_id=op), context=ctx)

    for n, key in enumerate(['a', 'b']):
        source = dict(id=key, owner='user', speaker='team', location=key, text=f'The speed is {n}.',
                      observed_at='2026-01-01T00:00:00Z')
        result = call(gw.records, 'record.append', dict(source=source, expected_revision=n, idempotency_key=key))
        assert result['status'] == 'ok', result
    result = call(gw, 'gateway.record_review_event', dict(source_ids=['a','b'], choice='reject', subject='speed',
                   expected_revision=2, idempotency_key='vote'))
    assert result['status'] == 'ok', result
    assert call(gw.retrieval, 'evidence.prepare', dict(snapshot=gw.records.snapshot()))['status'] == 'ok'
    query = dict(query=dict(text='What was the review decision for speed?', time_scope='current',
                            as_of=None, conditions=[]), snapshot_id=gw.records.snapshot()['id'])
    _, row = example()
    row.update(ledger='official-history', revisions=[3])
    plan = dict(intent='official', rationale='matched', findings=[row])
    responses = iter([plan, dict(supported=True, rationale='verified'), plan,
                      dict(supported=False, rationale='unsupported'), {}, TimeoutError(),
                      dict(intent='insufficient', rationale='unknown', findings=[])])

    def chat(*args, **kwargs):
        data = next(responses)
        if isinstance(data, Exception):
            raise data
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))

    monkeypatch.setattr(type(parts['llm']), 'chat', chat)
    with capture() as events:
        result = call(gw, 'gateway.ask', query)
        assert result['status'] == 'ok' and result['data']['answer']['outcome'] == 'answered', (result['errors'], events)
        for code in ('UNSUPPORTED_CLAIM', 'MODEL_OUTPUT_INVALID', 'MODEL_TIMEOUT'):
            result = call(gw, 'gateway.ask', query)
            assert result['status'] == 'partial' and result['errors'][0]['code'] == code, result
        result = call(gw, 'gateway.ask', query)
        assert result['status'] == 'ok' and result['data']['answer']['outcome'] == 'abstained'
        assert len(events) == 5
