"""Authenticated pair observations through the public gateway and MCP tools."""
import asyncio
import json

import pytest

from team_memory.adapters.base import request
from team_memory.adapters.gateway import GatewayAdapter
from team_memory.adapters.records import RecordsAdapter
from team_memory.contracts.ports import CallContext
from team_memory.mcp_gateway import config


@pytest.fixture
def service(tmp_path):
    records = RecordsAdapter(tmp_path / 'records', 'east')
    gateway = GatewayAdapter('east', records, None, None, None, journal_root=tmp_path / 'journal')
    owner = CallContext('east', 'owner', frozenset({'records:write'}))
    for revision, name in enumerate(['alpha', 'beta']):
        source = dict(id=name, owner='owner', speaker='team', location=name, text=name,
                      observed_at='2026-01-01T00:00:00Z')
        req = request('record.append', dict(source=source, expected_revision=revision, idempotency_key=name),
                      workspace_id='east', request_id=name)
        assert records.handle(req, context=owner)['status'] == 'ok'
    return gateway


def test_gateway_review_observation(service):
    observer = CallContext('east', 'observer', config.READ | config.RECORD_REVIEW_EVENT)
    reader = CallContext('east', 'reader', config.READ)
    voter = CallContext('east', 'owner', config.READ | config.REVIEW)
    other = CallContext('west', 'observer', observer.capabilities)
    pair = ['beta', 'alpha']
    write = dict(source_ids=pair, choice='reject', subject='warehouse', expected_revision=2, idempotency_key='a')
    read = dict(source_ids=pair, snapshot_id=service.records.snapshot()['id'])

    def call(op, payload, ctx):
        return service.handle(request('gateway.' + op, payload, workspace_id='east', request_id=op), context=ctx)

    for ctx in (voter, reader, other):
        assert call('record_review_event', write, ctx)['errors'][0]['code'] == 'FORBIDDEN'
    assert call('review_events', read, other)['errors'][0]['code'] == 'FORBIDDEN'
    assert call('review_events', dict(read, source_ids=['alpha', 'missing']), reader)['errors'][0]['code'] == 'NOT_FOUND'
    before = call('review_events', read, reader)['data']
    assert before['events'] == []
    first = call('record_review_event', write, observer)['data']
    assert first['snapshot']['proposals'] == []
    assert call('record_review_event', write, observer)['data']['replayed'] is True
    assert call('record_review_event', dict(write, choice='approve'), observer)['errors'][0]['code'] == 'IDEMPOTENCY_CONFLICT'
    assert call('review_events', dict(read, snapshot_id=before['snapshot_id']), reader)['data'] == before
    history = call('review_events', dict(source_ids=list(reversed(pair)), snapshot_id=first['snapshot']['id']), reader)['data']
    event, = history['events']
    assert event['event_id'] == first['object_id']
    assert (event['actor'], event['choice'], event['subject']) == ('observer', 'reject', 'warehouse')


def test_mcp_review_tools(service, monkeypatch, tmp_path):
    pytest.importorskip('mcp.server.mcpserver')
    from mcp import Client
    from team_memory.mcp_gateway.server import build_server

    def unexpected_model_load(*args):
        pytest.fail('Official event tools attempted to initialize the model')

    monkeypatch.setattr(config, '_mock_components', unexpected_model_load)

    async def check():
        args = ['--root', str(tmp_path / 'records'), '--workspace', 'east', '--principal', 'observer']
        async with Client(build_server(config.parse(args + ['--allow-review']))) as client:
            tools = {t.name for t in (await client.list_tools()).tools}
            assert {'review_events', 'review'} <= tools
            assert 'record_review_event' not in tools
        async with Client(build_server(config.parse(args + ['--allow-record-review-event']))) as client:
            tools = {t.name for t in (await client.list_tools()).tools}
            assert {'review_events', 'record_review_event'} <= tools
            assert 'review' not in tools

            async def call(name, payload):
                result = await client.call_tool(name, payload)
                assert not result.is_error, result.content
                return json.loads(result.content[0].text)

            pair = dict(source_ids=['alpha', 'beta'])
            before = await call('review_events', pair)
            assert before['events'] == []
            write = dict(pair, choice='approve', expected_revision=before['revision'], idempotency_key='mcp-key',
                         observed_at='2026-01-07T09:00:00+09:00')
            receipt = await call('record_review_event', write)
            assert receipt['replayed'] is False
            assert (await call('record_review_event', write))['replayed'] is True
            assert await call('review_events', dict(pair, snapshot_id=before['snapshot_id'])) == before
            history = await call('review_events', pair)
            event, = history['events']
            assert event['actor'] == 'observer' and event['event_id'] == receipt['event_id']
            assert event['subject'] is None
            assert event['observed_at'] == write['observed_at']
            assert event['registered_at'] == event['at']

    asyncio.run(check())


def test_decision_time_and_late_registration(service):
    from team_memory.contracts.official_history import render_history

    observer = CallContext('east', 'observer', config.READ | config.RECORD_REVIEW_EVENT)
    scope = dict(source_ids=['alpha', 'beta'], subject=None)

    def write(key, revision, **fields):
        payload = dict(scope, choice='approve', idempotency_key=key, expected_revision=revision, **fields)
        req = request('gateway.record_review_event', payload, workspace_id='east', request_id=key)
        return service.handle(req, context=observer)

    legacy = write('a', 2)['data']['snapshot']
    assert write('a', 2, observed_at=None)['data']['replayed']
    assert 'at' in json.loads(render_history(legacy, scope))['actions'][0]
    unknown = json.loads(render_history(legacy, dict(scope, event_time=True)))['actions'][0]
    assert unknown['observed_at'] is None and unknown['registered_at'] == legacy['as_of']
    assert write('b', 3, observed_at='2026-01-05T12:00:00')['status'] == 'invalid'
    assert write('b', 3, observed_at='2026-01-05T12:00:00+00:90')['status'] == 'invalid'
    later = '2026-01-05T12:00:00+09:00'
    earlier = '2026-01-04T23:00:00Z'
    receipt = write('b', 3, observed_at=later)['data']
    head = write('c', 4, observed_at=earlier)['data']['snapshot']
    assert write('b', 3, observed_at=later)['data'] == dict(receipt, replayed=True)
    assert write('b', 3, observed_at=earlier)['errors'][0]['code'] == 'IDEMPOTENCY_CONFLICT'
    actions = json.loads(render_history(head, scope))['actions']
    assert [e['revision'] for e in actions] == [3, 4, 5]
    assert [e['observed_at'] for e in actions] == [None, later, earlier]
    assert actions[-1]['registered_at'] == head['as_of']
    assert service.records.snapshot() == head
