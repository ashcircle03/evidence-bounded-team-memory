"""Regression checks for independent authority and relevance profiles."""
from copy import deepcopy
import json

import pytest

from team_memory.contracts.official_history import render_history
from team_memory.contracts.validation import ContractError, check_bundle
from team_memory.mcp_gateway.config import Gateway, Settings
from team_memory.contracts.ports import CallContext
from team_memory.adapters.base import request
from team_memory.retrieval.policy import apply_policy
from team_memory.retrieval.stages import Trace


def _apply(profile, snapshot, text, hits):
    return apply_policy(profile, snapshot, {'text': text}, hits, None, Trace())


def test_event_authority_is_verified_against_the_actual_pin(tmp_path):
    settings = Settings(tmp_path/'records', workspace='w', allow_write=True, allow_record_review_event=True)
    gateway = Gateway(settings).get()
    context = CallContext('w', 'me', settings.capabilities)

    def call(op, **payload):
        response = gateway.handle(request('gateway.'+op, payload, workspace_id='w', request_id=op), context=context)
        return response['data']

    for sid, text in [('s1', 'Canal gate coating is clear.'), ('s2', 'Canal gate coating is green.')]:
        call('ingest', source=dict(id=sid, owner='me', speaker='worker', text=text, location='depot',
                                  observed_at='2020-02-03T01:02:00Z'),
             expected_revision=gateway.records.snapshot()['revision'], idempotency_key=sid)
    pin = call('record_review_event', source_ids=['s1','s2'], subject='coating', choice='approve',
               expected_revision=gateway.records.snapshot()['revision'], idempotency_key='coating')['snapshot']
    query = dict(text='Did we approve the coating comparison?', conditions=[], as_of=None, time_scope='current')
    bundle = call('ask', snapshot_id=pin['id'], query=query)['bundle']
    original = deepcopy(bundle)
    candidate = _apply('authority', pin, query['text'], bundle['evidence'])
    assert bundle == original
    check_bundle(dict(bundle, evidence=candidate))
    registry = json.loads(candidate[0]['quote'])
    assert 'authority' in registry and registry['actions'][0]['choice']=='approve'
    assert 'authority' not in original['evidence'][0]['history_scope']
    candidate[0]['quote'] = candidate[0]['quote'].replace('Internal', 'External')
    with pytest.raises(ContractError):
        check_bundle(dict(bundle, evidence=candidate))


def test_operation_priority_keeps_all_proposal_support():
    rows = [dict(id='a', kind='source', quote='Measured 42.'),
            dict(id='s', kind='review_state', quote='pending'),
            dict(id='b', kind='source', quote='Ratified for production.')]
    assert _apply('authority', {}, 'Which value did we adopt?', rows) == [rows[2], rows[0], rows[1]]
    assert _apply('authority', {}, 'What is the measurement?', rows) == rows


def test_rank_by_place_and_subject_preserves_reversals_and_linked_sources():
    events = [dict(source_ids=pair, subject=subject, choice=choice, actor='Lee', revision=i, at='now')
              for i, (pair, subject, choice) in enumerate([
                  (['a','b'], 'material', 'approve'), (['a','b'], 'material', 'reject'),
                  (['a','b'], 'staffing', 'approve'), (['c','d'], 'material', 'approve')], 1)]
    snapshot = dict(id='pin', revision=4, review_events=events,
                    proposals=[dict(id='p', candidate=dict(previous={'source_id':'x'},incoming={'source_id':'y'}))])
    scope = dict(snapshot_id='pin', source_ids=[], subject=None)
    history = dict(id='h', kind='official_history', history_scope=scope, quote=render_history(snapshot, scope))
    items = [dict(id=sid, kind='source', quote=text, source_id=sid) for sid, text in
             [('c','Upland material'), ('d','Upland material'), ('a','Coastal material'),
              ('b','Coastal material'), ('x','unrelated'), ('y','unrelated'), ('z','irrelevant')]]
    state = dict(id='s', kind='review_state', state_record={'proposal_id':'p'})
    hits = [history, *items, state]
    ranked = _apply('rerank', snapshot, 'Latest review of coastal material?', hits)
    assert [item['id'] for item in ranked] == ['h','a','b','c','d','x','y','s']
    assert [a['choice'] for a in json.loads(ranked[0]['quote'])['actions']] == ['approve','reject']
    assert ranked[0]['history_scope']['subject']=='material'
    assert 'authority' not in ranked[0]['history_scope']
    assert _apply('rerank', snapshot, 'Latest material review?', hits)[0] == history
