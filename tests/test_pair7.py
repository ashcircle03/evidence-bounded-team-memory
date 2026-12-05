import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from team_memory.answering.pair7 import decide, source_packet


def fixture():
    records, evidence, premises = [], [], []
    for i, (name, value) in enumerate([('Oak', '3 m'), ('Elm', '5 m')], 1):
        text = f'{name} is {value} tall.'
        records.append(dict(id=name, text=text))
        evidence.append(dict(id=f'e{i}', source_id=name, kind='source', start=0,
                             end=len(text), quote=text, conditions=['winter']))
        premises.append(dict(source=str(i), subject=name, value=value, quote=text))
    bundle = dict(snapshot=dict(id='p', sources=records, proposals=[]), evidence=evidence,
                  query=dict(text='Which tree is taller in winter?', conditions=['winter']))
    row = dict(status='comparison', premises=premises, answer='Elm (5 m) is taller than Oak (3 m).')
    check = dict(comparison_requested=True, complete_and_supported=True, compatible_conditions=True)
    return bundle, row, check


def run(bundle, row, check):
    reader = SimpleNamespace(llm=Mock())
    reader.llm.chat.side_effect = [SimpleNamespace(message=SimpleNamespace(content=json.dumps(x)))
                                   for x in (row, check)]
    return decide(reader, bundle, {})


def test_citations():
    bundle, row, check = fixture()
    bundle['evidence'].insert(1, dict(kind='official_history', id='h'))
    row['premises'][1]['source'] = '3'
    assert list(source_packet(bundle)[1]['records']) == ['1', '3']
    answer, errors = run(bundle, row, check)
    assert not errors and answer['original_text'] == row['answer'] + ' [1][3]'
    assert answer['claims'][0]['conditions'] == ['winter']
    assert answer['claims'][0]['evidence_ids'] == ['e1', 'e2']


@pytest.mark.parametrize('case', ['ordinary', 'uncertain', 'source', 'quote', 'value', 'subject',
                                  'conditions', 'snapshot', 'duplicate', 'conflict', 'invalid',
                                  'comparison_requested', 'complete_and_supported', 'compatible_conditions'])
def test_fallback(case):
    bundle, row, check = fixture()
    if case in check:
        check[case] = False
    elif case in ('ordinary', 'uncertain'):
        row['status'] = case
    elif case in row['premises'][0]:
        row['premises'][0][case] = 'unknown'
    elif case == 'conditions':
        bundle['evidence'][0]['conditions'] = []
    elif case == 'snapshot':
        bundle['snapshot']['sources'][0]['text'] = 'changed'
    elif case == 'duplicate':
        row['premises'][1] = row['premises'][0]
    elif case == 'conflict':
        bundle['unresolved_proposal_ids'] = ['pending']
    else:
        row = {}
    assert run(bundle, row, check) is None
