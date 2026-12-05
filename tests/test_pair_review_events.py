from concurrent.futures import ThreadPoolExecutor
import shutil

import pytest

from team_memory.adapters.base import Failure, request
from team_memory.adapters.records import RecordsAdapter
from team_memory.contracts.ports import CallContext
from team_memory.storage.objects import digest


AUTHOR = CallContext('east', 'author', frozenset({'records:write'}))
REVIEWER = CallContext('east', 'reviewer', frozenset({'review:record_event'}))
READER = CallContext('east', 'reader', frozenset({'records:read'}))


def call(store, operation, payload, context):
    req = request(operation, payload, workspace_id='east', request_id='event-test')
    return store.handle(req, context=context)


@pytest.fixture
def store(tmp_path):
    records = RecordsAdapter(tmp_path / 'store', 'east')
    for revision, sid in enumerate(['a', 'b', 'c']):
        source = dict(id=sid, owner='author', speaker='ann', location=sid, text='Source ' + sid,
                      observed_at='2026-04-01T00:00:00Z')
        response = call(records, 'record.append', dict(source=source, expected_revision=revision,
                                                       idempotency_key=sid), AUTHOR)
        assert response['status'] == 'ok', response
    return records


def record(records, **overrides):
    payload = dict(source_ids=['b', 'a'], choice='approve', expected_revision=3, idempotency_key='key')
    return call(records, 'review.record_event', dict(payload, **overrides), REVIEWER)


def events(records, snapshot, pair=('a', 'b')):
    response = call(records, 'review.events', dict(snapshot_id=snapshot['id'], source_ids=list(pair)), READER)
    assert response['status'] == 'ok', response
    return response['data']['events']


def test_pinned_event_history_and_restart(store):
    before = store.snapshot()
    first = record(store)['data']
    second = record(store, idempotency_key='other', choice='reject', subject='Budget', expected_revision=4)['data']
    head = second['snapshot']
    records = RecordsAdapter(store.store.root, 'east')
    assert records.snapshot(before['id']) == before
    assert before['proposals'] == head['proposals'] == []
    assert head['sources'] == before['sources']
    assert events(records, before) == []
    rows = events(records, head, ('b', 'a'))
    assert rows == [
        dict(event_id=receipt['object_id'], workspace_id='east', source_ids=['a', 'b'], actor='reviewer',
             at=receipt['snapshot']['as_of'], revision=rev, choice=choice, subject=subject)
        for receipt, rev, choice, subject in [(first, 4, 'approve', None), (second, 5, 'reject', 'Budget')]
    ]
    assert events(records, head, ('a', 'c')) == []
    assert events(records, first['snapshot']) == rows[:1]
    retry = record(records, subject=None, source_ids=['a', 'b'])
    assert retry['data'] == dict(first, replayed=True)
    assert records.snapshot() == head


def test_rejected_commands_leave_store_unchanged(store):
    initial = store.snapshot()
    for changes, error in [
        ({'actor': 'admin'}, 'INVALID_INPUT'),
        ({'at': '2026-04-01T00:00:00Z'}, 'INVALID_INPUT'),
        ({'choice': 'accept'}, 'INVALID_INPUT'),
        ({'subject': ''}, 'INVALID_INPUT'),
        ({'source_ids': ['a', 'a']}, 'INVALID_INPUT'),
        ({'source_ids': ['a', 'b', 'c']}, 'INVALID_INPUT'),
        ({'source_ids': ['a', 'missing']}, 'NOT_FOUND'),
        ({'expected_revision': 1}, 'STALE_SNAPSHOT'),
    ]:
        assert record(store, **changes)['errors'][0]['code'] == error
    payload = dict(source_ids=['a', 'b'], choice='reject', idempotency_key='key', expected_revision=3)
    for context in [AUTHOR, READER, CallContext('east', 'voter', frozenset({'review:vote'})),
                    CallContext('west', 'reviewer', REVIEWER.capabilities),
                    CallContext('east', '', REVIEWER.capabilities)]:
        assert call(store, 'review.record_event', payload, context)['errors'][0]['code'] == 'FORBIDDEN'
    assert store.snapshot() == initial
    first = record(store)
    assert first['status'] == 'ok'
    assert record(store, subject='other issue')['errors'][0]['code'] == 'IDEMPOTENCY_CONFLICT'
    assert record(store, choice='reject')['errors'][0]['code'] == 'IDEMPOTENCY_CONFLICT'
    assert store.snapshot() == first['data']['snapshot']


def test_concurrent_retry_commits_once(store):
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(record, (store, store)))
    receipts = [response['data'] for response in responses]
    assert sorted(r['replayed'] for r in receipts) == [False, True]
    assert receipts[0]['object_id'] == receipts[1]['object_id']
    assert len(events(store, store.snapshot())) == 1


def test_reads_require_workspace_read_access_and_known_pair(store):
    snapshot = store.snapshot()
    payload = dict(snapshot_id=snapshot['id'], source_ids=['a', 'b'])
    for context in [REVIEWER, CallContext('west', 'reader', READER.capabilities)]:
        assert call(store, 'review.events', payload, context)['errors'][0]['code'] == 'FORBIDDEN'
    for changes, code in [
        (dict(snapshot_id=None), 'INVALID_INPUT'),
        (dict(snapshot_id='unknown'), 'NOT_FOUND'),
        (dict(source_ids=['missing', 'a']), 'NOT_FOUND'),
    ]:
        assert call(store, 'review.events', dict(payload, **changes), READER)['errors'][0]['code'] == code


@pytest.fixture
def fork(store, tmp_path):
    path = tmp_path / 'fork'
    shutil.copytree(store.store.root, path)
    return RecordsAdapter(path, 'east')


def exchange_commits(source, target):
    for commit in (source.store.root / 'module_commits').iterdir():
        shutil.copy2(commit, target.store.root / 'module_commits' / commit.name)


def test_reconciled_event_keeps_id_actor_time_and_pinned_branch(store, fork):
    first = record(store)['data']
    original = record(fork, idempotency_key='other', choice='reject')['data']
    exchange_commits(fork, store)
    result = store.reconcile(first['snapshot']['id'])
    head = store.snapshot(result['head'])
    history = events(store, head)
    assert [row['event_id'] for row in history] == [first['object_id'], original['object_id']]
    prior, = events(store, original['snapshot'])
    assert history[-1] == dict(prior, revision=head['revision'])
    assert head['revision'] == 5


@pytest.mark.parametrize('subject_change', [False, True])
def test_reconcile_duplicate_key(store, fork, subject_change):
    first = record(store)['data']
    # Different recorded times keep even identical commands on different commits.
    fork.now = lambda: '2026-10-01T05:30:00+00:00'
    second = record(fork, source_ids=['a', 'b'], subject='new' if subject_change else None)['data']
    exchange_commits(fork, store)
    if subject_change:
        with pytest.raises(Failure) as exc:
            store.reconcile(first['snapshot']['id'])
        assert exc.value.issue['code'] == 'IDEMPOTENCY_CONFLICT'
        assert {h['snapshot_id'] for h in store.heads()} == {first['snapshot']['id'], second['snapshot']['id']}
    else:
        result = store.reconcile(first['snapshot']['id'])
        assert result == dict(head=first['snapshot']['id'], replayed=[], skipped=[second['snapshot']['id']])
        assert len(events(store, store.snapshot())) == 1


@pytest.mark.parametrize('changes', [
    dict(revision=10), dict(at='bad'), dict(at='2026-04-01T00:00:00'), dict(object_id='incorrect'),
])
def test_malformed_review_commit_fails_closed(store, changes):
    first = record(store)['data']
    _, commit = store.chain(first['snapshot']['id'])[-1]
    invalid = dict(commit, **changes)
    store.store.put('module_commits', invalid)
    response = call(store, 'review.events', dict(snapshot_id=digest(invalid), source_ids=['a', 'b']), READER)
    assert response['errors'][0]['code'] == 'IO_FAILURE'
    assert response['data'] is None
