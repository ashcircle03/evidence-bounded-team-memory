from types import SimpleNamespace

import pytest

from team_memory.retrieval.official_history import relevant_records, semantic_retrieval
from team_memory.retrieval.stages import Trace


def lookup(text, *, events=True, room=4, gated=False, protected=False, **query):
    model = SimpleNamespace(get_query_embedding=lambda _: [1, 0],
                            get_text_embedding_batch=lambda texts: [
                                [0, 1] if t == 'tax' else [1, 0] for t in texts])
    event = dict(source_ids=['a', 'b'], subject='tax' if text == 'unrelated' else 'destination',
                 actor='staff', revision=1, choice='approve', at='now')
    proposal = dict(candidate=dict(kind='conflict', previous=dict(source_id='c'),
                                   incoming=dict(source_id='a')))
    pin = dict(id='pin', revision=1, proposals=[proposal] if protected else [],
               sources=[dict(id=k, text=v) for k, v in zip('abcd', ['east', 'west', 'via ferry', 'tax'])],
               review_events=[event] if events else [])
    return relevant_records(SimpleNamespace(embed_model=model), pin, dict(text=text, **query),
                            [dict(kind='source', source_id='a')], room, Trace(),
                            refocus=True, expand_originals=not gated)


def test_paraphrase_and_context_reset():
    with pytest.raises(RuntimeError):
        with semantic_retrieval():
            with semantic_retrieval():
                assert lookup('unrelated')[0] is None
            h, spans = lookup('How did the final stop fare?', room=2)
            assert h['history_scope']['subject'] == 'destination'
            assert [s['source_id'] for s in spans] == ['b']
            raise RuntimeError
    assert lookup('How did the final stop fare?')[0] is None


def test_originals_independent_of_action_vocabulary():
    with semantic_retrieval():
        for events, question in [(False, 'How do we travel?'), (True, 'What is in use?')]:
            h, spans = lookup(question, events=events)
            assert h is None
            assert {s['quote'] for s in spans} == {'west', 'via ferry'}
            assert 'c' not in {s['source_id'] for s in lookup(question, events=events, protected=True)[1]}


@pytest.mark.parametrize('flags', [dict(room=0), dict(gated=True), dict(conditions=['winter']),
                                   dict(as_of='then'), dict(time_scope='historical')])
def test_restricted_lookup(flags):
    with semantic_retrieval():
        assert lookup('How did it go?', **flags) == (None, [])
