"""Exercise the real MCP SDK, authenticated adapter chain and persisted state."""
import asyncio
import json

import pytest

from team_memory.adapters.base import Failure
from team_memory.contracts.ports import CallContext
from team_memory.mcp_gateway import config
from team_memory.mcp_gateway.managed import managed_tools


def settings(root, who):
    return config.parse(['--root', str(root), '--workspace', 'workspace', '--principal', who,
                         '--manager', 'lead', '--allow-write', '--allow-review'])


def source(text, n):
    return dict(text=text, speaker='writer', location=f'archive {n}', observed_at=f'2025-02-0{n}T00:00:00Z')


def test_tool_permissions_and_stable_ids(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN1_FLAGS', 'whole')
    gw = config.Gateway(settings(tmp_path/'records', 'lead')).get()
    assert gw.managed_updates and gw.update_manager == 'lead'
    admin = CallContext('workspace','lead',config.READ|config.WRITE|config.REVIEW)
    args = source('One page was missing.', 1)
    op = managed_tools(gw, admin)
    record = op('add_record', source_id='doc1', **args)
    assert record['status']=='ok', record
    assert op('add_record', source_id='doc1', **args)['data']['receipt']['replayed']
    assert gw.records.snapshot()['revision']==1
    wrong = managed_tools(gw, CallContext('other','lead',admin.capabilities))
    with pytest.raises(Failure, match='denied'):
        wrong('get_evidence', question='Which page?')
    reader = managed_tools(gw, CallContext('workspace','reader',config.READ))
    with pytest.raises(Failure, match='denied'):
        reader('add_record', **args)
    guest = managed_tools(gw, CallContext('workspace','member', admin.capabilities))
    with pytest.raises(Failure, match='manager'):
        guest('review',proposal_id='unknown', choice='approve')
    assert gw.records.snapshot()['revision']==1


@pytest.mark.parametrize('choice', ['approve','reject'])
def test_mcp_add_review_reopen_and_select_past(tmp_path, monkeypatch, choice):
    pytest.importorskip('mcp.server.mcpserver')
    from mcp import Client
    from team_memory.mcp_gateway.server import build_server

    monkeypatch.setenv('PLAN1_FLAGS', 'whole')
    root = tmp_path/'records'
    old = 'The bakery opens at eight.'
    new = 'The bakery opens at six.'
    original = config._mock_components

    def generate(prompt, content, *, response_format):
        name = response_format['json_schema']['name']
        body = json.loads(content)
        if name=='review_targets':
            return json.dumps(dict(reason='Revised opening hour.', doc1='correction'))
        if name=='review_quotes':
            return json.dumps(dict(links=[dict(previous=old,incoming=new)]))
        assert name=='select_assertions'
        return json.dumps(dict(reason='ok', selected=[r['number'] for r in body['assertions'] if r['text']==old]))

    monkeypatch.setattr(config, '_mock_components', lambda:dict(original(),generate=generate))

    async def run():
        async def call(client, name, **kwargs):
            result = await client.call_tool(name, kwargs)
            assert not result.is_error, result.content
            return result.content[0].text

        async with Client(build_server(settings(root, 'lead'))) as admin:
            tools={t.name:t for t in (await admin.list_tools()).tools}
            assert {'get_evidence','ask','review'} <= tools.keys()
            assert set(tools['get_evidence'].input_schema['properties'])=={'question'}
            assert tools['get_evidence'].annotations.read_only_hint
            empty=json.loads(await call(admin,'get_evidence',question='When does it open?'))
            assert empty['claims']==[] and 'no_hits' in empty['diagnostics']['issues']
            await call(admin,'add_record',**source(old,1))

        async with Client(build_server(settings(root, 'member'))) as member:
            assert 'review' not in {t.name for t in (await member.list_tools()).tools}
            await call(member,'add_record',**source(new,2))
            await call(member,'add_record',**source(new,2))
            pending=json.loads(await call(member,'get_evidence',question='When does it open?'))
            event,=pending['state']
            assert event['status']=='pending'
            assert [c['text'] for c in pending['claims']]==[old]

        async with Client(build_server(settings(root, 'lead'))) as admin:
            params=dict(proposal_id=event['proposal_id'],choice=choice)
            await call(admin, 'review', **params)
            await call(admin, 'review', **params)

        read=config.Settings(root, workspace='workspace', principal='reader', manager='lead')
        async with Client(build_server(read)) as reader:
            names={t.name for t in (await reader.list_tools()).tools}
            assert not {'review','add_record'}.intersection(names)
            result=json.loads(await call(reader,'get_evidence',question='What happened to the eight o’clock opening?'))
            assert 'snapshot' not in result
            expected = new if choice=='approve' else old
            claim,=result['claims']
            assert claim['text']==claim['refs'][0]['quote']==expected
            assert result['state'][0]['status']==('approved' if choice=='approve' else 'rejected')
            assert result['snapshot_id']!=pending['snapshot_id']
        store=config.Gateway(read).get().records
        assert store.snapshot()['revision']==4
        assert store.snapshot(pending['snapshot_id'])['proposals'][0]['status']=='pending'
    asyncio.run(run())
