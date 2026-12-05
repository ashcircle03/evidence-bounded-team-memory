import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from team_memory.contracts.validation import ContractError, check_bundle
from team_memory.mcp_gateway.config import Settings, Gateway
from team_memory.contracts.ports import CallContext
from team_memory.adapters.base import request
from team_memory.retrieval.stages import Trace
from team_memory.retrieval.official_history import relevant_records


class Embeddings:
    def get_query_embedding(self, _):
        return [1., 0.]

    def get_text_embedding_batch(self, texts):
        return [[1., 0.] if any(w in t for w in ('terminus', 'station', 'platform')) else [0., 1.] for t in texts]


def test_paraphrase_links_originals_and_avoids_other_subject():
    docs = [dict(id='a',text='North station at noon.'),dict(id='b',text='South platform at noon.')]
    base_event = dict(source_ids=['a','b'],actor='driver',revision=2,choice='reject',at='now')
    snapshot = dict(id='p',revision=3,sources=docs,proposals=[],
                    review_events=[dict(base_event,subject='terminus'),dict(base_event,subject='fare',revision=3)])
    reader = SimpleNamespace(embed_model=Embeddings())
    hits = [dict(kind='source',source_id='a')]
    h, spans = relevant_records(reader,snapshot,{'text':'What decision did the review panel make about the final stop?'},
                                hits,10,Trace())
    assert h['history_scope']['subject'] == 'terminus' and len(json.loads(h['quote'])['actions']) == 1
    assert [s['source_id'] for s in spans] == ['b']
    h, _ = relevant_records(reader,snapshot,{'text':'Did we actually adopt the new final stop for production?'},
                            hits,10,Trace())
    assert h is None


def test_pinned_gateway_asks_with_scoped_registry(tmp_path):
    settings = Settings(tmp_path/'records',workspace='w',allow_write=True,allow_record_review_event=True)
    gateway = Gateway(settings).get()
    context = CallContext('w', 'me', settings.capabilities)
    def call(op,payload):
        return gateway.handle(request('gateway.'+op,payload,workspace_id='w',request_id=op),context=context)
    for sid, text in [('a','Terminal in north wing.'),('b','Terminal in south wing.')]:
        call('ingest', dict(source=dict(id=sid,owner='me',speaker='clerk',text=text,location='route',
                                        observed_at='2020-02-03T01:02:00Z'),
                            expected_revision=gateway.records.snapshot()['revision'],idempotency_key=sid))
    before = gateway.records.snapshot()
    after = call('record_review_event',dict(source_ids=['a','b'],subject='terminal',choice='approve',
                                             expected_revision=before['revision'],idempotency_key='case'))['data']['snapshot']
    for pin, size in [(before,0),(after,1)]:
        query=dict(text='What decision did the review panel make about the terminal?',conditions=[],as_of=None,time_scope='current')
        result=call('ask',dict(snapshot_id=pin['id'],query=query))
        assert result['data'] is not None, result
        bundle=result['data']['bundle']
        check_bundle(bundle)
        history=next(e for e in bundle['evidence'] if e['kind']=='official_history')
        assert history['history_scope']['snapshot_id'] == pin['id']
        assert len(json.loads(history['quote'])['actions']) == size
        forged=deepcopy(bundle)
        entry=next(e for e in forged['evidence'] if e['kind']=='official_history')
        entry['quote']=entry['quote'].replace('true','false')
        with pytest.raises(ContractError):
            check_bundle(forged)
