from team_memory.adapters.base import request
from team_memory.contracts.ports import CallContext
from team_memory.mcp_gateway.config import Gateway, Settings
from team_memory.retrieval.stages import Trace


def test_wide_channels_do_not_expand_fusion_or_mutate_cached_sparse_reader(tmp_path):
    settings = Settings(tmp_path / 'records', workspace='team', allow_write=True)
    gateway = Gateway(settings).get()
    context = CallContext('team', 'me', settings.capabilities)
    for i in range(10):
        sid = f'entry-{i}'
        source = dict(id=sid, owner='me', speaker='planner', location=sid,
                      text=f'Project venue and transport plan number {i}.',
                      observed_at='2025-01-02T00:00:00Z')
        payload = dict(source=source, expected_revision=gateway.records.snapshot()['revision'], idempotency_key=sid)
        result = gateway.records.handle(request('record.append', payload, workspace_id='team', request_id=sid),
                                context=context)
        assert result['status'] == 'ok', result['errors']
    snapshot = gateway.records.snapshot()
    gateway.call(gateway.retrieval, 'evidence.prepare', dict(snapshot=snapshot), context)
    query = dict(text='What is the project venue?', time_scope='current', as_of=None, conditions=[])
    for profile, depth in [('baseline', 4), ('wide', 8), ('baseline', 4)]:
        gateway.retrieval.retrieval_profile = profile
        trace = Trace()
        gateway.retrieval.retrieve(snapshot, query, 256, trace)
        assert {k: len(v) for k, v in trace.data['candidates'].items()} == {'dense': depth, 'sparse': depth}
        assert len(trace.data['fused']) <= 8
