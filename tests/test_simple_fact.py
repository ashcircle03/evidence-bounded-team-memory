import json
from unittest.mock import Mock

import pytest

from team_memory.answering.simple import direct


@pytest.fixture
def case():
    text = 'Orchid 담당자는 민지입니다.'
    source = dict(id='s', text=text)
    bundle = dict(snapshot=dict(id='p', sources=[source], proposals=[]),
                  query=dict(text='Orchid 담당자는 누구인가요?', conditions=[], as_of=None,
                             time_scope='current'), coverage='hits', unresolved_proposal_ids=[],
                  evidence=[dict(kind='source', id='e', source_id='s', quote=text,
                                 conditions=[], start=0, end=len(text))])
    reader = Mock()
    reader.llm.chat.return_value.message.content = json.dumps(dict(
        decision='single_fact', source='1', subject='Orchid', property='담당자', value='민지'))
    return reader, bundle


def test_one_read(case):
    reader, bundle = case
    answer, errors = direct(reader, bundle, {})
    assert not errors and answer['original_text'] == bundle['evidence'][0]['quote'] + ' [1]'
    assert answer['claims'][0]['evidence_ids'] == ['e']
    reader.llm.chat.assert_called_once()
    assert reader.llm.chat.call_args.kwargs['response_format']['type'] == 'json_schema'


@pytest.mark.parametrize('change', [
    lambda b: b.update(coverage='incomplete'),
    lambda b: b['query'].update(conditions=['a']),
    lambda b: b['evidence'][0].update(start=1),
    lambda b: b['evidence'][0].update(conditions=['a']),
    lambda b: b['unresolved_proposal_ids'].append('p'),
    lambda b: b['snapshot']['proposals'].append({}),
])
def test_skip(case, change):
    reader, bundle = case
    change(bundle)
    assert direct(reader, bundle, {}) is None
    reader.llm.chat.assert_not_called()


@pytest.mark.parametrize('raw', ['invalid', None, json.dumps(dict(
    decision='single_fact', source='1', subject='Orchid', property='담당자', value='지수'))])
def test_invalid(case, raw):
    reader, bundle = case
    reader.llm.chat.return_value.message.content = raw
    assert direct(reader, bundle, {}) is None


@pytest.mark.parametrize('other,key,expected', [
    ('Lake 색상은 파랑입니다.', '2', True),
    ('Orchid 담당자는 수진입니다.', '2', False),
    ('Lake 색상은 파랑입니다.', '3', False),
    ('Lake 색상은 파랑입니다.', '1', False),
])
def test_multiple(case, other, key, expected):
    reader, bundle = case
    s = bundle['snapshot']
    s['sources'].append(dict(id='t', text=other))
    bundle['evidence'].insert(0, dict(kind='source', id='f', source_id='t', quote=other,
                                      conditions=[], start=0, end=len(other)))
    s['proposals'].append(dict(id='r', candidate=dict(previous=dict(source_id='t'),
                                                       incoming=dict(source_id='u'))))
    bundle['unresolved_proposal_ids'].append('r')
    reply = reader.llm.chat.return_value.message
    reply.content = json.dumps(dict(json.loads(reply.content), source=key))
    result = direct(reader, bundle, {})
    assert bool(result) == expected
    if expected:
        assert result[0]['original_text'].endswith(' [2]')
        assert result[0]['claims'][0]['evidence_ids'] == ['e']
    schema = reader.llm.chat.call_args.kwargs['response_format']['json_schema']['schema']
    assert schema['properties']['source']['enum'] == ['0', '2']
