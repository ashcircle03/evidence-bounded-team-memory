import json
from types import SimpleNamespace
from unittest.mock import Mock

from team_memory.retrieval.relevance8 import classify


def test_scope_batch():
    reader = Mock()
    bundle = dict(unresolved_proposal_ids=[])
    assert classify(reader, bundle) == []
    reader.llm.chat.assert_not_called()
    spans = [dict(source_id=s, start=3, end=4, quote=s) for s in 'ab']
    candidate = dict(previous=spans[0], incoming=spans[1], kind='conflict', reason='different')
    ids = ['p', 'q']
    bundle.update(query='cost?', unresolved_proposal_ids=ids,
                  snapshot=dict(sources=[dict(id=s, text='ID '+s) for s in 'ab'],
                                proposals=[dict(id=p, candidate=candidate) for p in ids]),
                  evidence=[dict(e, id=str(i), kind='source') for i, e in enumerate(spans)])
    def run(rows):
        reader.llm.chat.return_value = SimpleNamespace(message=SimpleNamespace(
            content=json.dumps(dict(rows=rows))))
        return classify(reader, bundle)
    a = dict(key='1', relevance='irrelevant', reason='cost vs weather')
    b = dict(key='2', relevance='uncertain', reason='ambiguous')
    result = run([b, a])
    reader.llm.chat.assert_called_once()
    packet = json.loads(reader.llm.chat.call_args.args[0][1].content)
    assert packet['documents']['1']['text'] == 'ID a'
    assert result[0]['supporting_evidence_ids'] == ['0', '1']
    assert [r['relevance'] for r in result] == ['irrelevant', 'uncertain']
    for bad in ([a], [a, a], [a, dict(b, key='3')], [a, dict(b, reason=' ')], [a, {}]):
        assert all(r['relevance'] == 'uncertain' for r in run(bad))
