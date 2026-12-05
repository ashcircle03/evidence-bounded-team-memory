"""Synthetic invariance checks for official comparison retrieval."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from team_memory.retrieval.official_history import relevant_records
from team_memory.retrieval.policy import apply_policy
from team_memory.retrieval.stages import Trace


def packet(left, right, topic, other, reverse=False):
    sources = [dict(id=sid, location=site, text=f'{site} {topic} {number}')
               for site, ids in [(left, ['r1','r2']), (right, ['r3','r4'])]
               for number, sid in enumerate(ids)]
    choices = ['approve', 'reject'] if reverse else ['reject', 'approve']
    rows = [(['r1','r2'], topic, choices[1]), (['r3','r4'], topic, choices[0]),
            (['r1','r2'], other, choices[0]), (['r3','r4'], topic, choices[1])]
    events = [dict(source_ids=pair, subject=sub, choice=action, actor='reader', revision=i, at='now')
              for i, (pair, sub, action) in enumerate(rows, 1)]
    return dict(id='pin', revision=4, sources=sources, proposals=[], review_events=events)


def resolve(pin, text, semantic=None):
    # The initial ranking favors the first pair even for a question about the second.
    reader = SimpleNamespace(embed_model=SimpleNamespace(
        get_query_embedding=lambda _: [1., 0.],
        get_text_embedding_batch=lambda texts: [[1., 0.] if t == semantic or t.startswith(
            pin['sources'][0]['location']) else [0., 1.] for t in texts]))
    query = dict(text=text)
    hits = [dict(id=s['id'], source_id=s['id'], kind='source', quote=s['text'])
            for s in pin['sources'][:2]]
    trace = Trace()
    history, linked = relevant_records(reader, pin, query, hits, 10, trace, refocus=True)
    if history is None:
        return None, linked
    result = apply_policy('refocus', pin, query, [history, *hits], reader, trace)
    return json.loads(result[0]['quote']), [s['source_id'] for s in linked]


@pytest.mark.parametrize('names', [('Cedar','Larch','texture','height'), ('Lima','Oslo','fare','route')])
@pytest.mark.parametrize('reverse', [False, True])
def test_topic_site_action_and_reversal(names, reverse):
    left, right, topic, other = names
    pin = packet(*names, reverse)
    before = deepcopy(pin)
    for question in [f'Latest review of {right} {topic}?', f'Did the panel sign off on {right} plans?']:
        record, linked = resolve(pin, question, topic)
        assert record['source_ids'] == linked == ['r3','r4']
        assert [e['revision'] for e in record['actions']] == [2,4]
        assert record['actions'][-1]['choice'] == ('reject' if reverse else 'approve')
    for question in [f'Review of {right} {other}?', f'Review of {topic}?', 'Review of radiation?']:
        record, _ = resolve(pin, question)
        assert len(record['actions']) == 4
        assert record['complete'] and 'authority' in record
    assert pin == before


def test_text_anchors_survive_generic_location_and_bounded_fallback():
    pin = packet('Myrtle','Tulip','scent','mass')
    for s in pin['sources']:
        s['location'] = 'archive'
    assert resolve(pin, 'Review Tulip scent?')[1] == ['r3','r4']
    pin['review_events'] *= 30
    assert resolve(pin, 'Review scent?')[0] is None


def test_combined_is_ordered_composition():
    pin = packet('Myrtle','Tulip','scent','mass')
    items = [dict(id=s['id'], source_id=s['id'], kind='source', quote=s['text']) for s in pin['sources']]
    items[0]['quote'] += ' Decision.'
    def run(profile, rows):
        return apply_policy(profile, pin, dict(text='Tulip decision?'), rows, None, Trace())
    assert run('combined', items) == run('authority', run('rerank', items))


def test_candidate_beyond_initial_window_and_proposal_closure():
    pin = packet('Atrium','Bay','lighting','access')
    for i in range(35):
        ids = [f'z{i}a', f'z{i}b']
        pin['sources'].extend(dict(id=sid, location=f'Gallery{i}', text='lighting') for sid in ids)
        pin['review_events'].append(dict(pin['review_events'][0], source_ids=ids, revision=5+i))
    pin['revision'] = 39
    pin['proposals'] = [dict(id='p', candidate=dict(kind='conflict', previous=dict(source_id='z34a'),
                                                     incoming=dict(source_id='r1')))]
    record, linked = resolve(pin, 'Review Gallery34 lighting?')
    assert record['source_ids'] == ['z34a','z34b']
    assert linked == ['z34b']
