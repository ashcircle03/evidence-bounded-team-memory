import json
from types import SimpleNamespace

import pytest

from team_memory.answering.conflict_review import review_conflict


@pytest.fixture
def inputs():
    evidence, claims, sides, witnesses = [], [], {}, []
    for i, (side, label, value) in enumerate([('previous', 'ledger', '20'), ('incoming', 'log', '21')], 1):
        eid, sid = f'e{i}', f'd{i}'
        text = f'{label} reports {value} lamps'
        evidence.append(dict(id=eid, kind='source', source_id=sid, start=0, end=len(text),
                             quote=text, conditions=[]))
        sides[side] = dict(source_id=sid, start=text.index(value), end=len(text))
        claims.append(dict(id=f'c{i}', text=f'{value} lamps [{i}]', evidence_ids=[eid],
                           alternative_group=None))
        witnesses.append(dict(id=eid, value=f'{value} lamps', attribution=label))
    proposal = dict(id='p', candidate=dict(kind='conflict', **sides))
    bundle = dict(evidence=evidence, query=dict(text='How many lamps?', conditions=[]),
                  snapshot=dict(proposals=[proposal]), unresolved_proposal_ids=['p'])
    answer = dict(snapshot_id='test', outcome='conditional', original_text='20 lamps [1] 21 lamps [2]',
                  claims=claims)
    decision = dict(kind='incompatible', reason='different counts in one inventory', sides=witnesses)
    return bundle, answer, decision


def evaluate(inputs, features):
    bundle, original, decision = inputs
    def chat(messages, response_format):
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(decision)))
    return review_conflict(SimpleNamespace(llm=SimpleNamespace(chat=chat)), bundle, original, {}, features)


def test_type_preserves_both_original_claims(inputs):
    original = inputs[1]
    changed = evaluate(inputs, ['conflict_type'])
    assert changed['original_text'] == original['original_text']
    assert changed['outcome'] == 'conflict'
    assert [c['alternative_group'] for c in changed['claims']] == ['p', 'p']
    assert all(c['alternative_group'] is None for c in original['claims'])
    assert evaluate(inputs, ['conflict_recover']) is original


def test_recovery_keeps_valid_side_and_attaches_state(inputs):
    bundle, original, _ = inputs
    bundle['evidence'].append(dict(id='s',kind='review_state',state_record=dict(proposal_id='p')))
    original['claims'].pop()
    assert evaluate(inputs, ['conflict_type']) is original
    result = evaluate(inputs, ['conflict_recover'])
    assert result['original_text'] == '20 lamps [1] log — 21 lamps [2]'
    for c, eid in zip(result['claims'], ('e1', 'e2')):
        assert c['evidence_ids'] == [eid, 's']
        span = c['answer_span']
        assert result['original_text'][span['start']:span['end']] == c['text']


@pytest.mark.parametrize('reason', ['distinct_scopes', 'reports_requested', 'other'])
def test_pending_comparison_does_not_imply_conflict(inputs, reason):
    inputs[2]['kind'] = reason
    assert evaluate(inputs, ['conflict_type', 'conflict_recover']) is inputs[1]


@pytest.mark.parametrize('field,bad', [('value', '1 lamps'), ('value', '20 lamps'), ('id', 'e1'),
                                       ('attribution', 'reporter not in log')])
def test_reject_mismatched_witness(inputs, field, bad):
    inputs[2]['sides'][1][field] = bad
    assert evaluate(inputs, ['conflict_type', 'conflict_recover']) is inputs[1]


def test_missing_side_does_not_call_reader(inputs):
    bundle, original, _ = inputs
    bundle['evidence'].pop()
    assert review_conflict(None, bundle, original, {}, ['conflict_recover']) is original


def test_s2_accepts_experiment_features(monkeypatch):
    from team_memory.answering.strategies.attribution import AttributedQA, ConflictCheckedQA
    monkeypatch.setattr(ConflictCheckedQA, '__init__', lambda self, store: None)
    flags = {'source_readback', 'readback_rewrite', 'conflict_type', 'conflict_recover'}
    assert AttributedQA(None, quality_features=flags).quality_features == flags
