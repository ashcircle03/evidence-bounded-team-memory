import json
from types import SimpleNamespace

from team_memory.answering.source_readback import review


class LocalReply:
    additional_kwargs = {}

    def __init__(self, fact):
        self.fact = fact

    def model_copy(self, *, update):
        assert update['additional_kwargs']['extra_body']['chat_template_kwargs']['enable_thinking']
        return self

    def chat(self, messages):
        packet = json.loads(messages[-1].content)
        assert set(packet['sources']) == {'e1'}
        body = json.dumps({'kind':'single', 'facts':[self.fact]})
        return SimpleNamespace(message=SimpleNamespace(content='<think>intermediate</think>'+body))


def evaluate(quote, rewrite=True):
    record = {'id':'e1','source_id':'s','start':0,'end':17,'kind':'source',
              'quote':'Starts at 8 p.m.','conditions':[]}
    bundle = {'query':{'text':'When does it start?', 'conditions':[]}, 'snapshot':{'id':'x','proposals':[]},
              'unresolved_proposal_ids':[], 'evidence':[record, {**record,'id':'e2'}]}
    original = {'snapshot_id':'x','outcome':'answered','original_text':'Old answer'}
    model = LocalReply({'scope':'', 'answer':'8 p.m.', 'quotes':[{'id':'e1','quote':quote}]})
    trace = {}
    return review(SimpleNamespace(llm=model), bundle, original, trace, rewrite=rewrite), original, trace


def test_final_answer_uses_verified_original_quote():
    result, _, _ = evaluate('Starts at 8 p.m.')
    assert result['original_text'] == '8 p.m. [1]'
    assert result['claims'][0]['evidence_ids'] == ['e1']


def test_unknown_quote_does_not_overwrite_existing_answer():
    result, original, trace = evaluate('Starts at 9 p.m.')
    assert result is original and 'fallback' in trace['source_readback']


def test_decision_arm_keeps_same_type_verbatim():
    result, original, _ = evaluate('Starts at 8 p.m.', rewrite=False)
    assert result is original


def test_early_abstention_needs_no_model():
    original = {'outcome':'abstained'}
    assert review(None, {}, original, {}, rewrite=True) is original
