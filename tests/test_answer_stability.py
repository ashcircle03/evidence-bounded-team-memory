import json
from types import SimpleNamespace

import pytest

from team_memory.answering.stability import check_scope, protect, review_intent


class Reader:
    def __init__(self, *decisions):
        self.llm = self
        self.decisions = list(decisions)
        self.packets = []

    def chat(self, messages, **kwargs):
        self.packets.append(json.loads(messages[-1].content))
        return SimpleNamespace(message=SimpleNamespace(content=json.dumps(self.decisions.pop(0))))


@pytest.fixture
def example():
    records, candidate = [], {'kind':'conflict'}
    for i, (side, label, value) in enumerate([('previous','Log','amber'), ('incoming','Card','blue')], 1):
        text = f'{label} records {value} glass'
        records.append(dict(id=f'e{i}',kind='source',source_id=label,quote=text,start=0,end=len(text),conditions=[]))
        candidate[side] = dict(source_id=label, start=text.index(value), end=len(text))
    bundle = dict(snapshot={'id':'s','proposals':[dict(id='p',candidate=candidate)]},
                  query={'text':'What color did each record give?', 'conditions':[]},
                  unresolved_proposal_ids=['p'],evidence=records)
    answer = dict(snapshot_id='s',outcome='conflict',original_text='Log: amber. Card: blue.',
                  claims=[dict(text='Log: amber.', evidence_ids=['e1']),dict(text='Card: blue.', evidence_ids=['e2'])])
    return bundle, answer


def test_protect_lost_value_only_if_original_claim_and_source_agree(example):
    bundle, old = example
    new = {**old,'original_text':'Card: blue.', 'claims':old['claims'][1:]}
    def edit(source):
        return Reader(dict(old_answer_fully_supported=True,lost_requested_values=[dict(evidence_id=source,value='amber')]))
    assert protect(edit('e1'),bundle,old,new,{}) is old
    assert protect(edit('e2'),bundle,old,new,{}) is new


def test_reports_can_remain_incompatible_and_still_answer_question(example):
    bundle, old = example
    reader = Reader(dict(requested_fact='colors recorded', object='separate_source_reports'),
                    dict(relation='same_slot_exclusive',positions=[
                        dict(id='e1',value='amber',attribution='Log'), dict(id='e2',value='blue',attribution='Card')]))
    new = review_intent(reader,bundle,old,{})
    assert reader.packets[0] == {'question':bundle['query']['text']}
    assert new['outcome']=='answered'
    assert [c['evidence_ids'] for c in new['claims']]==[['e1'],['e2']]
    assert all(c['alternative_group'] is None for c in new['claims'])


@pytest.mark.parametrize('rescue,expected', [(True,'answered'), (False,'abstained')])
def test_scope_abstention_requires_second_read(example,rescue,expected):
    bundle, old=example
    bundle['unresolved_proposal_ids']=[]
    old['outcome']='answered'
    coverage=dict(subject='room',requested_property='glass color',requested_scope='after replacement',
                  missing_link='record does not specify time',supported=False)
    reader=Reader(coverage, {**coverage,'supported':rescue})
    assert check_scope(reader,bundle,old,{})['outcome']==expected
    assert 'answer' not in reader.packets[1]


def test_single_exact_schema_wrapper_preserves_validation():
    from pydantic import ValidationError
    from team_memory.answering.stability import ask, Intent
    payload = dict(requested_fact='ballots',object='one_real_world_value')
    parsed = ask(Reader({'Intent':payload}), 'read question', Intent, {}, {}, 'decision')
    assert parsed.model_dump()==payload
    with pytest.raises(ValidationError):
        ask(Reader({'Intent':{'requested_fact':'ballots'}}), 'read question', Intent, {}, {}, 'decision')
    with pytest.raises(ValidationError):
        ask(Reader({'Other':payload}), 'read question', Intent, {}, {}, 'decision')
