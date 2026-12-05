import json
from types import SimpleNamespace as NS

import pytest

from team_memory.answering.operation import decide


def run(status, sentence='', scope='North', source='2', record=None):
    def chat(messages, response_format):
        assert response_format['type'] == 'json_schema'
        assert 'comparison approved' not in messages[1].content
        return NS(message=NS(content=json.dumps(dict(
            status=status, statement=sentence, scope=scope, source=source))))
    bundle = dict(snapshot=dict(id='s', proposals=[]),
                  query=dict(text='What was adopted for North?', conditions=[]),
                  evidence=[dict(kind='official_history', id='h', quote='comparison approved'),
                            dict(kind='source', id='e', conditions=[],
                                 quote='North\n' + (record or sentence))])
    return decide(NS(llm=NS(chat=chat)), bundle, {})


@pytest.mark.parametrize('status,text', [
    ('adopted', 'We selected 24 hours for production.'),
    ('deferred', 'The committee postponed the decision.'),
    ('undecided', 'No operating value has been decided.')])
def test_original_decision(status, text):
    answer, errors = run(status, text)
    assert not errors and answer['original_text'] == f'North — {text} [2]'
    assert answer['claims'][0]['evidence_ids'] == ['e']


@pytest.mark.parametrize('kwargs', [dict(scope='South'), dict(source='1'),
                                    dict(record='Only a trial was approved.')])
def test_invalid_support(kwargs):
    answer, errors = run('adopted', 'We adopted 12.', **kwargs)
    assert errors and answer['outcome'] == 'abstained'


def test_missing_and_ordinary():
    assert run('ordinary') is None
    assert run('missing', record='Trial authorized.')[0]['outcome'] == 'abstained'


def test_unrelated_heading_in_same_source():
    answer, errors = run('adopted', 'We adopted 12.', record='Trial pending.\nSouth\nWe adopted 12.')
    assert errors and answer['outcome'] == 'abstained'


@pytest.mark.parametrize('status,verified,sentence,outcome', [
    ('adopted', 'missing', 'North approved a pilot.', 'abstained'),
    ('adopted', 'deferred', 'North postponed adoption.', 'abstained'),
    ('deferred', 'deferred', 'North postponed adoption.', 'answered'),
    ('adopted', 'adopted', 'North adopted 12 for production.', 'answered'),
    ('undecided', 'undecided', 'North made no selection.', 'answered'),
])
def test_independent_operation_check(monkeypatch, status, verified, sentence, outcome):
    from team_memory.answering import routing
    monkeypatch.setattr(routing, 'route', lambda: 'operation')

    def chat(messages, response_format):
        if response_format['json_schema']['name'] == 'operation':
            data = dict(status=status, source='1', scope='North', statement=sentence)
        else:
            assert 'status' not in json.loads(messages[1].content)
            data = dict(status=verified, complete_and_applicable=True)
        return NS(message=NS(content=json.dumps(data)))

    bundle = dict(snapshot=dict(id='s', proposals=[]),
                  query=dict(text='What was adopted for North?', conditions=[]),
                  evidence=[dict(kind='source', id='e', conditions=[], quote=sentence)])
    answer, errors = decide(NS(llm=NS(chat=chat)), bundle, {})
    assert not errors and answer['outcome'] == outcome
