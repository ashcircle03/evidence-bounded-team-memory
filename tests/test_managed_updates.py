"""Exercise real Gateway, Records, retrieval, pair validation and reviewer authorization."""
import json

import pytest

from team_memory.adapters.base import request
from team_memory.contracts.ports import CallContext
from team_memory.mcp_gateway.config import Gateway, Settings
from team_memory.review.managed import _claim_spans


def service(tmp_path, kind='conflict'):
    settings = Settings(tmp_path/'records', workspace='test', allow_write=True, allow_review=True)
    gw = Gateway(settings).get()
    gw.managed_updates = True
    gw.update_manager = 'lead'

    def generate(prompt, content):
        if not prompt.startswith('Classify'):
            return '{}'
        return json.dumps(dict(relations=[
            dict(pair_id=p['pair_id'], kind=kind, reason='Measured under a recorded setting.')
            for p in json.loads(content)['pairs']]))

    gw.relations.generate = generate
    def call(op, data, principal='lead'):
        return gw.handle(request('gateway.' + op, data, workspace_id='test', request_id='req'),
                         context=CallContext('test', principal, settings.capabilities))
    return gw, call


def ingest(name, text, revision, owner='lead'):
    return dict(idempotency_key=name, expected_revision=revision,
                source=dict(id=name, owner=owner, speaker=owner, location=name,
                            observed_at='2026-03-01T12:00:00Z', text=text))


@pytest.mark.parametrize('choice,status,effect', [
    ('approve', 'approved', 'replace_assertion'), ('reject', 'rejected', 'none')])
def test_managed_vote_and_retries(tmp_path, choice, status, effect):
    gw, call = service(tmp_path)
    old = ingest('p', 'The invoice states a fee of five credits.', 0)
    assert call('ingest', old)['status'] == 'ok'
    original = gw.records.snapshot()
    new = ingest('n', 'The invoice states a fee of eight credits.', 1, 'worker')
    result = call('ingest', new, 'worker')
    assert result['status'] == 'ok', result
    pid, = result['data']['proposal_ids']
    before = gw.records.snapshot()
    p, = before['proposals']
    assert (p['reviewer'], p['status'], p['effect']) == ('lead', 'pending', 'none')
    c = p['candidate']
    assert c['kind'] == 'correction'
    assert c['previous_assertion']['quote'] == old['source']['text']
    assert c['incoming_assertion']['quote'] == new['source']['text']
    assert c['comparison_snapshot_id'] == result['data']['receipt']['snapshot']['id']
    assert call('ingest', new, 'worker')['data']['proposal_ids'] == [pid]
    assert gw.records.snapshot() == before
    vote = dict(idempotency_key='v', proposal_id=pid, choice=choice, expected_revision=before['revision'])
    assert call('review', vote, 'worker')['errors'][0]['code'] == 'FORBIDDEN'
    assert call('review', dict(vote, expected_revision=0))['errors'][0]['code'] == 'STALE_SNAPSHOT'
    assert gw.records.snapshot() == before
    assert call('review', vote)['status'] == 'ok'
    after = gw.records.snapshot()
    row, = after['proposals']
    assert (row['status'], row['effect']) == (status, effect)
    assert call('review', vote)['data']['replayed']
    assert call('ingest', new, 'worker')['data']['proposal_ids'] == [pid]
    assert gw.records.snapshot() == after
    assert gw.records.snapshot(original['id']) == original
    assert gw.records.snapshot(before['id']) == before
    gw.managed_updates = False
    assert call('ingest', new, 'worker')['errors'][0]['code'] == 'IDEMPOTENCY_CONFLICT'


@pytest.mark.parametrize('kind,expected', [('unrelated', []), ('coexist', ['informational'])])
def test_no_request_for_compatible_or_unrelated(tmp_path, kind, expected):
    gw, call = service(tmp_path, kind)
    assert call('ingest', ingest('p', 'The invoice lists five units.', 0))['status'] == 'ok'
    assert call('ingest', ingest('n', 'The order lists eight units.', 1))['status'] == 'ok'
    assert [p['status'] for p in gw.records.snapshot()['proposals']] == expected


def test_managed_mode_never_delegates_authority_to_member(tmp_path):
    gw, call = service(tmp_path)
    gw.update_manager = None
    old = ingest('p', 'The invoice lists five units.', 0, 'worker')
    assert call('ingest', old, 'worker')['errors'][0]['code'] == 'FORBIDDEN'
    assert not gw.records.snapshot()['sources']
    gw.update_manager = 'lead'
    assert call('ingest', old, 'worker')['status'] == 'ok'
    assert call('ingest', ingest('n', 'The invoice lists eight units.', 1))['data']['proposal_ids'] == []
    assert not gw.records.snapshot()['proposals']


def test_one_approval_per_claim_not_per_fragment_or_document():
    units = [dict(id=str(i), start=i*2, end=i*2+1) for i in range(6)]
    def claim(name, units, kinds):
        return dict(id=name, claim=units, condition=[], time=[], subject=[], basis=[],
                    assertions=[dict(kind=k, unit_ids=[i]) for k, i in zip(kinds, units)])
    split = claim('split', ['0','1'], ['assertion', 'continuation'])
    independent = claim('two', ['2','3'], ['assertion', 'assertion'])
    other = claim('third', ['4'], ['assertion'])
    other['basis'] = ['5']
    graph = dict(status='annotated', units=units, claims=[split, independent, other])
    spans = _claim_spans(dict(id='d', text='a b c d e f', record_graph=graph))
    assert spans['split/0'] == spans['split/1']
    assert spans['split/0'][0]['quote'] == 'a b'
    assert spans['two/0'][0]['quote'] == 'c'
    assert spans['two/1'][0]['quote'] == 'd'
    assert [s['quote'] for s in spans['third/0']] == ['e', 'e f']


def test_grouping_retains_original_judgments_and_does_not_adopt_reason(tmp_path):
    from team_memory.contracts.relation_pairs import comparison_pairs, proposal_for
    from team_memory.contracts.validation import check_candidate
    from team_memory.review.managed import review_candidates

    def source(sid, amount):
        chunks = ['The fee is', ' ', amount, '.', ' Revised ledger entry', ' because tax changed.']
        units = []
        cursor = 0
        for i, text in enumerate(chunks):
            units.append(dict(id=str(i), start=cursor, end=cursor+len(text)))
            cursor += len(text)
        claim = dict(id='c', claim=['0','2','4'], condition=[], time=[], subject=[], basis=['5'],
                     assertions=[dict(kind='assertion' if i=='0' else 'continuation', unit_ids=[i])
                                 for i in ['0','2','4']])
        return dict(id=sid, owner='lead', text=''.join(chunks),
                    record_graph=dict(status='annotated', units=units, claims=[claim]))

    snap = dict(id='base', sources=[source('old', 'seven'), source('new', 'nine')])
    comparison = dict(snapshot=snap, history_source_ids=['old'], incoming_source_id='new')
    plan = dict(judgments=[], candidates=[])
    for pair, _ in comparison_pairs(comparison):
        row = dict(pair_id=pair['pair_id'], kind='conflict', reason='Two incompatible amounts.')
        plan['judgments'].append(row)
        plan['candidates'].append(proposal_for(row, pair, comparison))
    saved = json.dumps(plan)
    only, = review_candidates(plan, comparison, 'lead')
    assert len(plan['judgments']) == 9 and json.dumps(plan) == saved
    check_candidate(only, snap)
    assert only['kind'] == 'correction'
    assert only['previous_assertion']['quote'] == 'The fee is seven. Revised ledger entry'
    assert only['incoming_assertion']['quote'] == 'The fee is nine. Revised ledger entry'
    assert only['incoming']['quote'].endswith('because tax changed.')
