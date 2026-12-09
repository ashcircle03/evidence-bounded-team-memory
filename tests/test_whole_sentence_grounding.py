"""Zero-extraction sentence-span grounding checks for whole,sent mode."""
import json

from tests.test_managed_updates import ingest, service


def test_whole_sent_grounds_exact_sentences_without_builder(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN1_FLAGS', 'whole,sent')
    gw, call = service(tmp_path)
    gw.records.record_builder = None
    doc1 = 'At Northbay Depot, parcel pickup takes 12 minutes. At Northbay Depot, storage costs 4 dollars.'
    doc2 = 'At Northbay Depot, parcel pickup takes 18 minutes. At Northbay Depot, locker rental is 9 dollars.'
    trace = []

    def generate(prompt, content, *, response_format):
        name = response_format['json_schema']['name']
        trace.append(name)
        body = json.loads(content)
        if name == 'review_targets':
            return json.dumps(dict(reason='Parcel pickup time changed.', **{
                k: 'correction' if 'parcel pickup' in text else 'none'
                for k, text in body['approved'].items()
            }))
        assert name == 'review_anchors'
        assert len(body['anchors']['previous']) == 2
        assert len(body['anchors']['incoming']) == 2
        return json.dumps(dict(
            reason='Sentence 1 updates parcel pickup time for Northbay Depot.',
            links=[dict(previous=1, incoming=1)],
        ))

    gw.relations.generate = generate
    assert call('ingest', ingest('doc1', doc1, 0))['status'] == 'ok'
    trace.clear()
    res = call('ingest', ingest('doc2', doc2, 1, 'worker'), 'worker')
    assert res['status'] == 'ok', res
    assert trace == ['review_targets', 'review_anchors']
    snap = gw.records.snapshot()
    assert len(snap['proposals']) == 1
    cand = snap['proposals'][0]['candidate']
    assert cand['previous_assertion']['quote'] == 'At Northbay Depot, parcel pickup takes 12 minutes.'
    assert cand['incoming_assertion']['quote'] == 'At Northbay Depot, parcel pickup takes 18 minutes.'
    assert cand['previous'] == cand['previous_assertion']
    assert cand['incoming'] == cand['incoming_assertion']


def test_whole_sent_rejects_empty_links_without_false_proposal(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN1_FLAGS', 'whole,sent')
    gw, call = service(tmp_path)
    gw.records.record_builder = None
    doc1 = 'At Northbay Depot, parcel pickup for standard parcels takes 12 minutes. Locker rental is 9 dollars.'
    doc2 = 'At Northbay Depot, parcel pickup for express parcels takes 18 minutes. Facility hours stay unchanged.'

    def generate(prompt, content, *, response_format):
        name = response_format['json_schema']['name']
        body = json.loads(content)
        if name == 'review_targets':
            return json.dumps(dict(reason='Possible overlap.', **{k: 'correction' for k in body['approved']}))
        assert name == 'review_anchors'
        return json.dumps(dict(reason='Different scopes; compatible.', links=[]))

    gw.relations.generate = generate
    assert call('ingest', ingest('doc1', doc1, 0))['status'] == 'ok'
    res = call('ingest', ingest('doc2', doc2, 1, 'worker'), 'worker')
    assert res['status'] == 'partial', res
    snap = gw.records.snapshot()
    assert snap['proposals'] == []
    assert [s['id'] for s in snap['sources']] == ['doc1', 'doc2']
