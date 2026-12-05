"""Profile contracts exercised with synthetic registries and a scripted reader."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from team_memory.answering.official_review import assess_official, capture
from team_memory.contracts.official_history import render_history


def registry(tag='north', reverse=False):
    pair = [f'{tag}-12', f'{tag}-86']
    events = [
        dict(source_ids=pair, subject=subject, revision=revision, actor=actor,
             choice=choice, at=f'2026-03-{revision:02d}T00:00:00Z')
        for revision, subject, actor, choice in [
            (4, 'width', 'Kim', 'approve'),
            (7, 'height', 'Lee', 'reject'),
            (11, 'width', 'Park', 'reject'),
            (16, 'height', 'Seo', 'approve'),
        ]
    ]
    snapshot = dict(id=f'snap-{tag}', revision=18, proposals=[], review_events=events)
    scope = dict(snapshot_id=snapshot['id'], subject=None, source_ids=pair)
    history = dict(kind='official_history', id=f'log-{tag}', history_scope=scope,
                   quote=render_history(snapshot, scope), conditions=[])
    source = dict(kind='source', id=f'note-{tag}', source_id=pair[0], conditions=[],
                  quote='The team postponed the installation.')
    bundle = dict(snapshot=snapshot, unresolved_proposal_ids=[],
                  evidence=[source, history] if reverse else [history, source],
                  query=dict(text='What is the latest official comparison for width?', conditions=[]))
    row = dict(kind='latest', ledger=history['id'], subject='width', pair=pair,
               text='Park rejected the width comparison.', revisions=[11], originals=[])
    return bundle, row


def run(profile, bundle, *responses):
    reader = Mock()
    reader.llm.chat.side_effect = [
        SimpleNamespace(message=SimpleNamespace(content=json.dumps(response)))
        for response in responses
    ]
    with capture(profile=profile) as events:
        answer = assess_official(reader, bundle, {})
    assert len(events) == 1
    return answer, events[0], reader.llm.chat.call_args_list


@pytest.mark.parametrize('profile', ['F1', 'F2', 'F3'])
def test_tampered_registry_fails_before_generation(profile):
    bundle, _ = registry()
    bundle['evidence'][0]['quote'] = '{}'
    answer, trace, calls = run(profile, bundle)
    assert answer['outcome'] == 'abstained' and not answer['claims']
    assert trace['failure'] and not calls


def plan(row, intent='official'):
    return dict(intent=intent, rationale='Matched the requested subject.', findings=[row])


ACCEPT = dict(supported=True, rationale='Checked against the registry.')


def test_f1_structured_outputs_keep_original_ids():
    bundle, row = registry()
    answer, _, calls = run('F1', bundle, plan(row), ACCEPT)
    assert answer['claims'][0]['evidence_ids'] == ['log-north']
    for call, stage in zip(calls, ['assessment', 'final_review'], strict=True):
        fmt = call.kwargs['response_format']
        assert fmt['type'] == 'json_schema'
        spec = fmt['json_schema']
        assert spec['name'] == stage
        schema = spec['schema']
        for obj in [schema, *schema.get('$defs', {}).values()]:
            assert obj['additionalProperties'] is False
            assert set(obj['required']) == set(obj['properties'])


@pytest.mark.parametrize('tag,reverse', [('north', False), ('x-41', True)])
@pytest.mark.parametrize('profile,kind,revisions', [
    ('F2', 'latest', [11]), ('F3', 'latest', [11]), ('F3', 'history', [4, 11]),
])
def test_binding_and_revision_scope(tag, reverse, profile, kind, revisions):
    bundle, row = registry(tag, reverse)
    if kind == 'history':
        bundle['query']['text'] = 'What is the official comparison history for width?'
        row.update(kind=kind, text='Kim approved width and Park later rejected it.', revisions=revisions)
    selection = dict(row, ledger='L1', pair='P1')
    if profile == 'F3':
        del selection['revisions']
    answer, trace, calls = run(profile, bundle, plan(selection), ACCEPT)
    assert answer['outcome'] == 'answered', trace
    assert answer['claims'][0]['evidence_ids'] == [row['ledger']]
    assert answer['original_text'].endswith('[2]' if reverse else '[1]')
    packet, review = [json.loads(call.args[0][-1].content) for call in calls]
    assert packet['pairs']['P1'] == row['pair']
    assert review['proposed'] == [row]
    schema = calls[0].kwargs['response_format']['json_schema']['schema']
    assert ('revisions' in schema['$defs']['Selection']['properties']) == (profile == 'F2')


@pytest.mark.parametrize('change', [
    dict(ledger='L2'), dict(pair='P2'), dict(subject='depth'), dict(revisions=[4]),
    dict(revisions=[16]), dict(kind='history', revisions=[11, 4]),
])
def test_invalid_selection_never_reaches_verdict(change):
    bundle, row = registry()
    row.update(ledger='L1', pair='P1')
    answer, trace, calls = run('F2', bundle, plan(dict(row, **change)), ACCEPT)
    assert len(calls) == 1 and trace['failure']
    assert answer['outcome'] == 'abstained' and not answer['claims']


@pytest.mark.parametrize('missing', [False, True])
def test_f3_operation_requires_existing_original(missing):
    bundle, _ = registry(reverse=True)
    source = bundle['evidence'][0]
    bundle['query']['text'] = 'Was the installation postponed?'
    if missing:
        bundle['evidence'].remove(source)
    row = dict(kind='operation', text=source['quote'], ledger=None, pair=None, subject=None,
               originals=[dict(id='E1', quote=source['quote'])])
    answer, trace, calls = run('F3', bundle, plan(row, 'operation'), ACCEPT)
    if missing:
        assert len(calls) == 1 and trace['failure'] and answer['outcome'] == 'abstained'
    else:
        assert answer['claims'][0]['evidence_ids'] == [source['id']]


def test_f3_rejected_verdict_discards_candidate():
    bundle, row = registry()
    row.update(ledger='L1', pair='P1', subject='height')
    del row['revisions']
    answer, trace, _ = run('F3', bundle, plan(row), dict(supported=False, rationale='Wrong subject.'))
    assert trace['error_code'] == 'UNSUPPORTED_CLAIM'
    assert answer['outcome'] == 'abstained' and not answer['claims']
