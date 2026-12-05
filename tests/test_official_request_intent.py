import json
from types import SimpleNamespace

from team_memory.answering.official_review import assess_official, capture
from team_memory.contracts.official_history import render_history


def run(intent='official', target='H1', absent=None, scope_subject=None, supported=True):
    event = dict(source_ids=['a', 'b'], subject='cost', revision=1, actor='A',
                 choice='approve', at='now')
    snapshot = dict(id='s', revision=1, proposals=[], review_events=[event])
    scope = dict(snapshot_id='s', source_ids=['a', 'b'], subject=scope_subject)
    ledger = dict(id='l', kind='official_history', history_scope=scope,
                  quote=render_history(snapshot, scope), conditions=[])
    bundle = dict(snapshot=snapshot, evidence=[ledger], unresolved_proposal_ids=[],
                  query=dict(text='What was reviewed?', conditions=[]))

    def chat(messages, response_format):
        spec = response_format['json_schema']
        packet = json.loads(messages[1].content)
        data = dict(rationale='checked')
        if spec['name'] == 'request_intent':
            assert list(packet) == ['query']
            data.update(intent=intent)
        elif spec['name'] == 'assessment':
            assert 'intent' not in spec['schema']['properties']
            data.update(findings=[] if not target else [dict(
                target=target, kind='absent' if absent else 'latest',
                absent_subject=absent, originals=[], text='No review.' if absent else 'Approved.')])
        else:
            data.update(supported=supported)
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))

    with capture('H1') as traces:
        result = assess_official(SimpleNamespace(llm=SimpleNamespace(chat=chat)), bundle, {})
    return result, traces[0]


def test_intent_independent_of_registry():
    result, trace = run('ordinary')
    assert result is None and len(trace['stages']) == 1
    assert run()[0]['outcome'] == 'answered'
    assert run(target=None)[1]['intent'] == 'insufficient'
    assert run('both')[1]['failure'] == 'Incomplete requested findings'
    assert run(supported=False)[1]['error_code'] == 'UNSUPPORTED_CLAIM'


def test_scope_and_absence():
    assert run(target='S2', absent='time')[0]['outcome'] == 'answered'
    assert run(target='S2', absent='cost')[1]['failure'] == 'Registry does not establish absence'
    assert run(target='S2', absent='time', scope_subject='cost')[1]['failure'] == 'Outside registry scope'


def test_routed_official_skips_reclassification(monkeypatch):
    from team_memory.answering import routing
    monkeypatch.setattr(routing, 'route', lambda: 'official')
    answer, trace = run(intent='ordinary')
    assert answer['outcome'] == 'answered'
    assert trace['stages'][0]['stage'] == 'assessment'
    assert run(target='S2', absent='time')[0]['outcome'] == 'answered'
    assert run(target='S2', absent='cost')[0]['outcome'] == 'abstained'
    assert run(target='S2', absent='time', scope_subject='cost')[0]['outcome'] == 'abstained'
