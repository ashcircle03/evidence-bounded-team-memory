"""Exercise the gateway boundary against a real temporary record store and a fixed decoder."""
import json

from team_memory.adapters.base import request
from team_memory.contracts.ports import CallContext
from team_memory.mcp_gateway.config import Gateway, Settings, READ


def test_history_access_and_retries(tmp_path):
    settings = Settings(tmp_path/'records', workspace='east', allow_write=True, allow_review=True)
    service = Gateway(settings)
    gateway = service.get()
    owner = CallContext('east', 'team', settings.capabilities)
    gateway.relations.generate = lambda _, text: json.dumps(dict(relations=[
        dict(pair_id=p['pair_id'], kind='conflict', reason='Conflicting shipment count.')
        for p in json.loads(text)['pairs']]))

    def call(op, payload, ctx=owner):
        return gateway.handle(request('gateway.'+op, payload, workspace_id='east',
                                      request_id='contract'), context=ctx)

    def ingest(key, value, revision):
        return dict(idempotency_key=key, expected_revision=revision,
                    source=dict(id=key, owner='team', speaker='clerk', location=key,
                                observed_at='2026-03-01T12:00:00Z', text=value))

    first = ingest('packing', 'The Pine shipment contains four crates.', 0)
    assert call('ingest', first)['status'] == 'ok'
    original = gateway.records.snapshot()
    assert call('ingest', first)['status'] == 'ok'
    assert gateway.records.snapshot() == original
    second = ingest('ledger','The Pine shipment contains six crates.',original['revision'])
    receipt = call('ingest', second)
    assert receipt['status'] == 'ok', receipt
    pid, = receipt['data']['proposal_ids']
    before = gateway.records.snapshot()
    change = dict(proposal_id=pid, choice='approve', expected_revision=before['revision'],
                  idempotency_key='vote')
    denied = call('review',change,CallContext('east','reader',READ))
    assert denied['errors'][0]['code'] == 'FORBIDDEN' and denied['data'] is None
    assert gateway.records.snapshot()==before
    assert call('review',change)['status']=='ok'
    after = gateway.records.snapshot()
    assert after['proposals'][0]['status']=='approved'
    assert call('review',change)['status']=='ok'
    assert gateway.records.snapshot()==after
    pair = ['packing', 'ledger']
    assert call('review_events', dict(source_ids=pair, snapshot_id=after['id']))['data']['events'] == []
    observer = CallContext('east', 'observer', frozenset({'review:record_event'}))
    observation = call('record_review_event', dict(source_ids=pair, choice='reject', idempotency_key='vote',
                                                    expected_revision=after['revision']), observer)
    observed = observation['data']['snapshot']
    assert observed['proposals'] == after['proposals']
    events = call('review_events', dict(source_ids=pair, snapshot_id=observed['id']))['data']['events']
    assert [event['choice'] for event in events] == ['reject']
    query = dict(query=dict(text='What is the shipment count?',time_scope='current',as_of=None,conditions=[]),
                 snapshot_id=original['id'])
    denied = call('ask',query,CallContext('west','reader',READ))
    assert denied['errors'][0]['code']=='FORBIDDEN' and denied['data'] is None
    historical = call('ask',query)
    bundle = historical['data']['bundle']
    assert bundle['snapshot']==original
    assert {e['source_id'] for e in bundle['evidence']}=={'packing'}

    # Compare what is handed into the two answerers after the same approved review.
    query['snapshot_id'] = after['id']
    packets = []
    def capture(transport, mode):
        original_call = transport.call
        def record(port, op, payload, ctx):
            if op == 'answer.generate':
                packets.append(payload['bundle'])
            return original_call(port, op, payload, ctx)
        transport.call = record
        try:
            transport.handle(request('gateway.ask',dict(query,answer_model=mode),workspace_id='east',
                                     request_id='review-read'),context=owner)
        finally:
            transport.call = original_call
    capture(gateway,'qwen')
    with service.user_model(lambda _: '{"reason":"review","outcome":"abstained","claims":[]}') as host:
        capture(host,'user')
    assert len(packets)==2 and packets[0]==packets[1]
    assert any(e['kind']=='review_state' and 'approved' in e['quote'] for e in packets[0]['evidence'])


def test_history_pipeline_is_opt_in_and_request_scoped(tmp_path, monkeypatch):
    from team_memory.answering import scope8, official_review
    from team_memory.mcp_gateway.config import pipeline_features
    default = Gateway(Settings(tmp_path/'normal')).get()
    assert default.retrieval.retrieval_profile == 'baseline'
    assert not default.history_pipeline
    gw = Gateway(Settings(tmp_path/'history', answer_pipeline='history')).get()
    assert gw.retrieval.retrieval_profile == 'refocus'
    assert 'official_review' in pipeline_features('history')
    def probe(*args):
        return scope8.retry_enabled(), official_review._profile.get()
    monkeypatch.setattr(gw, '_execute', probe)
    assert gw.execute('gateway.ask', {}, None) == (True, 'G3')
    assert gw.execute('gateway.ingest', {}, None) == (False, None)
    assert probe() == (False, None)
