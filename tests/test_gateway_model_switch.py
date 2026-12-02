import asyncio
import json

import pytest

from team_memory.mcp_gateway.host import HostRuns


def test_independent_runs_and_turn_ownership():
    runs = HostRuns()

    def operation(complete):
        packet = dict(messages=[dict(role='user', content='question')], max_tokens=12)
        return [complete(packet), complete(packet)]

    one = runs.start(operation)
    two = runs.start(operation)
    assert one['run_id'] != two['run_id']
    with pytest.raises(ValueError):
        runs.resume(one['run_id'], 2, 'too early')
    runs.resume(two['run_id'], 1, 'second user')
    runs.resume(one['run_id'], 1, 'first user')
    with pytest.raises(ValueError):
        runs.resume(one['run_id'], 1, 'duplicate')
    assert runs.resume(one['run_id'], 2, 'end')['result'] == ['first user', 'end']
    assert runs.resume(two['run_id'], 2, 'end')['result'] == ['second user', 'end']


def test_stdio_switch_pins_bundle_and_finishes_host_review(tmp_path):
    pytest.importorskip('mcp.server.mcpserver')
    import os
    from pathlib import Path
    import sys

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def experiment():
        server = StdioServerParameters(command=sys.executable, args=[
            '-m', 'team_memory.mcp_gateway.server', '--root', str(tmp_path/'records'), '--allow-write'],
            cwd=str(Path(__file__).resolve().parents[1]), env=dict(os.environ))
        async with stdio_client(server) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            async def call(name, **payload):
                result = await session.call_tool(name, payload)
                assert not result.is_error, result.content
                return result.content[0].text

            await call('add_record', text='The evening guide returned a red coat.',
                       location='shop', speaker='staff', observed_at='2025-05-01T00:00:00Z')
            query = dict(question='What size coat does the evening guide need?', output='json')
            event = json.loads(await call('ask', **query, answer_model='user'))
            replies = [
                dict(requirements=['size'], decision='insufficient', explanation='Size is missing.', findings=[]),
                dict(rationale='No size is given.', outcome='abstained', conclusions=[]),
            ]
            for turn, reply in enumerate(replies, 1):
                assert event['kind']=='model_request' and event['turn']==turn
                assert event['messages'] and event['max_tokens'] > 0
                event = json.loads(await call('continue_answer', run_id=event['run_id'], turn=turn,
                                              completion=json.dumps(reply)))
            assert event['data']['answer']['outcome'] == 'abstained'
            snapshot = event['data']['answer']['snapshot_id']
            default = json.loads(await call('ask', **query, snapshot_id=snapshot))
            assert default['data']['bundle'] == event['data']['bundle']
            explicit = json.loads(await call('ask', **query, snapshot_id=snapshot, answer_model='qwen'))
            assert explicit == default

    asyncio.run(experiment())
