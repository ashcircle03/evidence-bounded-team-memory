"""Synthetic unit fixtures only. No evaluation incidents or model calls."""
from copy import deepcopy
from types import SimpleNamespace
from threading import RLock

import pytest

from team_memory.adapters import ablation
from team_memory.adapters.base import Failure
from team_memory.adapters.retrieval import RetrievalAdapter, Retriever
from team_memory.retrieval.stages import Trace


@pytest.mark.parametrize('mode,relations,history', [
    ('A2', False, False), ('A3', True, False), ('A4', False, True), (None, True, True)])
def test_private_channels_and_cache(tmp_path, monkeypatch, mode, relations, history):
    docs = [dict(id=s, owner='u', observed_at='2020-01-01T00:00:00Z', speaker='u',
                 location='desk', text='sample') for s in ('a', 'b')]
    def span(s):
        return dict(source_id=s, start=0, end=6, quote='sample')
    proposal = dict(id='p', reviewer='u', status='approved',
                    candidate=dict(kind='conflict', reason='test', previous=span('a'), incoming=span('b')))
    pin = dict(id='pin', sources=docs, proposals=[proposal], review_events=[{'event_id':'evt'}])
    saved = deepcopy(pin)
    def factory(store):
        return SimpleNamespace(lock=RLock(), top_k=1, profile='standard')
    adapter = RetrievalAdapter('w', factory, tmp_path, snapshot_loader=lambda _: saved)
    full = adapter.reader(pin)
    calls = []
    def registry(reader, snapshot, *args, **kwargs):
        calls.append(snapshot['review_events'])
        assert bool(snapshot['proposals']) == relations
        return None, []
    monkeypatch.setattr('team_memory.retrieval.official_history.relevant_records', registry)
    monkeypatch.setattr(Retriever, 'retrieve', lambda *a, **kw: {'witnesses':[]})
    with ablation.enabled(mode):
        reader = adapter.reader(pin)
        assert (reader is full) == (mode is None)
        assert bool(reader.review_relations) == relations
        assert bool(reader.store.load('timeline_votes')) == relations
        assert bool(reader.store.contract_snapshot.get('review_events')) == history
        result, errors = adapter.retrieve(pin, dict(text='Review?', conditions=[]), 5, Trace())
        assert not errors and result['snapshot'] == saved and not result['unresolved_proposal_ids']
        assert bool(calls) == history
        assert reader.index_dir == full.index_dir
        if mode:
            forged = dict(pin, review_events=[])
            with pytest.raises(Failure):
                adapter.verify_snapshot(forged)
    assert pin == saved and adapter.reader(pin) is full


def test_context_restoration_and_fail_closed():
    with ablation.enabled('A3'):
        with pytest.raises(Failure), ablation.enabled('A4'):
            ablation.check_evidence([dict(kind='review_state')], ablation.current_mode())
        assert ablation.current_mode() == 'A3'
        with pytest.raises(Failure):
            ablation.check_evidence([dict(kind='official_history')], 'A3')
        with pytest.raises(ValueError), ablation.enabled('unknown'):
            pytest.fail('unexpected fallthrough')
    assert ablation.current_mode() is None
