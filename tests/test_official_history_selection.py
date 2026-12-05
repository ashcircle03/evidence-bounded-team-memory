"""G3 binding tests with scripted semantic selection, independent of model quality."""
import json
from types import SimpleNamespace

import pytest

from team_memory.answering.official_review import assess_official, capture
from team_memory.contracts.official_history import render_history


def run(*, pair=('a', 'b'), reverse=False, query='What happened to speed?',
        kind='latest', subject=None, source=True, scope_subject=None, supported=True):
    pair = list(pair)
    choices = ['approve', 'reject']
    if reverse:
        choices.reverse()
    events = [dict(source_ids=pair, subject=topic, revision=i, actor='lead', choice=choice, at='now')
              for i, (topic, choice) in enumerate([
                  ('speed', choices[0]), ('speed', choices[1]), ('size', 'approve')], 1)]
    snapshot = dict(id='snap', revision=3, proposals=[], review_events=events)
    scope = dict(snapshot_id='snap', source_ids=pair, subject=scope_subject)
    evidence = [dict(id='registry', kind='official_history', history_scope=scope,
                     quote=render_history(snapshot, scope), conditions=[])]
    quote = 'Deployment deferred.'
    if source:
        evidence.append(dict(id='original', source_id=pair[0], kind='source', quote=quote, conditions=[]))
    if reverse:
        evidence.reverse()
    bundle = dict(snapshot=snapshot, query=dict(text=query, conditions=[]),
                  evidence=evidence, unresolved_proposal_ids=[])
    bound = []

    def chat(messages, response_format):
        assert response_format['type'] == 'json_schema'
        spec = response_format['json_schema']
        packet = json.loads(messages[1].content)
        if spec['name'] == 'assessment':
            assert packet['query']['text'] == query
            target, text, refs = 'operation', quote, []
            if kind == 'operation':
                refs = [dict(id='E1', quote=quote)]
            elif kind == 'absent':
                target = next(k for k in packet['targets'] if k.startswith('S'))
                text = 'No action recorded.'
            else:
                target, history = next((k, v) for k, v in packet['targets'].items()
                                       if k.startswith('H') and v['subject'] == 'speed')
                text = history['actions'][-1]['choice']
            row = dict(kind=kind, text=text, originals=refs, target=target, absent_subject=subject)
            data = dict(intent='operation' if kind == 'operation' else 'official',
                        rationale='matched', findings=[row])
        else:
            bound.extend(packet['proposed'])
            data = dict(supported=supported, rationale='checked')
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))

    with capture(profile='G3') as traces:
        result = assess_official(SimpleNamespace(llm=SimpleNamespace(chat=chat)), bundle, {})
    return result, bound, traces[0]


@pytest.mark.parametrize('reverse', [True, False])
@pytest.mark.parametrize('kind', ['latest', 'history'])
def test_bound_history_ignores_later_unrelated_topic(reverse, kind):
    pair = ['new-1', 'new-2'] if reverse else ['a', 'b']
    query = 'How did the velocity review go?' if reverse else 'What happened to speed?'
    answer, rows, trace = run(pair=pair, reverse=reverse, query=query, kind=kind)
    assert answer['outcome'] == 'answered', trace
    assert rows[0]['pair'] == pair and rows[0]['subject'] == 'speed'
    assert rows[0]['revisions'] == ([2] if kind == 'latest' else [1, 2])
    assert rows[0]['text'] == ('approve' if reverse else 'reject')
    assert answer['claims'][0]['evidence_ids'] == ['registry']


def test_scoped_absence_and_final_semantic_check():
    assert run(kind='absent', subject='weight')[0]['outcome'] == 'answered'
    assert run(kind='absent', subject='speed')[0]['outcome'] == 'abstained'
    assert run(kind='absent', subject='weight', scope_subject='size')[0]['outcome'] == 'abstained'
    assert run(kind='absent', subject='velocity', supported=False)[2]['error_code'] == 'UNSUPPORTED_CLAIM'


def test_operation_requires_original_even_after_approval():
    assert run(kind='operation', reverse=True)[0]['claims'][0]['evidence_ids'] == ['original']
    assert run(kind='operation', reverse=True, source=False)[0]['outcome'] == 'abstained'
