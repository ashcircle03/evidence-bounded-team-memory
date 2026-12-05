"""Natural-language history selection must not guess a matter or infer a winner from an action."""
from copy import deepcopy
import json
from pathlib import Path
import tarfile
from threading import Lock
from types import SimpleNamespace

import pytest
from team_memory.adapters.answering import AnsweringAdapter
from team_memory.adapters.base import request
from team_memory.answering.history import answer_from_history
from team_memory.contracts.ports import CallContext
from team_memory.contracts.validation import render_state


def bundle(texts, question, pairs, status='approved'):
    sources=[dict(id=f's{i}',text=t,location='archive',speaker='curator') for i,t in enumerate(texts)]
    proposals=[];evidence=[]
    snapshot=dict(id='snapshot',sources=sources,proposals=proposals)
    for source in sources:
        evidence.append(dict(id=source['id'],kind='source',source_id=source['id'],quote=source['text'],
                             start=0,end=len(source['text'])))
    for i,(a,b) in enumerate(pairs):
        sides=[dict(source_id=sources[j]['id'],quote=texts[j],start=0,end=len(texts[j])) for j in (a,b)]
        p=dict(id='p'+str(i),candidate=dict(kind='conflict',previous=sides[0],incoming=sides[1]),
               status=status,effect='none',reviewer='editor',decided_at=None)
        proposals.append(p)
        evidence.append(dict(id='r'+str(i),kind='review_state',state_record=dict(proposal_id=p['id']),
                             quote=render_state(p,snapshot['id'])))
    return dict(snapshot=snapshot,coverage='hits',evidence=evidence,query=dict(text=question))


@pytest.mark.parametrize('status',['pending','approved','rejected'])
def test_status_paraphrase_and_equivalent_subjects(status):
    b=bundle(['North Pier measured 12 ropes.','North Pier measured 16 ropes.'],
             'Has the North Pier dispute been rejected yet?',[(0,1)],status)
    a=answer_from_history(b)
    assert status in a['original_text'] and 'selects neither' in a['original_text']
    assert set(a['claims'][0]['evidence_ids'])=={'r0','s0','s1'}


def test_ambiguous_same_name_and_foreign_project_fall_through():
    b=bundle(['North Pier rope count was 12.','North Pier rope count was 16.',
              'North Pier pallet count was 2.','North Pier pallet count was 5.'],
             'What is the review status of the North Pier discrepancy?',[(0,1),(2,3)])
    assert answer_from_history(b) is None
    b['query']['text']='What is the review status of the North Pier pallet count discrepancy?'
    assert set(answer_from_history(b)['claims'][0]['evidence_ids'])=={'r1','s2','s3'}
    b['query']['text']='What is the review status of the Fir Pier pallet count discrepancy?'
    assert answer_from_history(b) is None


def test_annex_and_missing_witness_cannot_answer_for_headquarters():
    b=bundle(['North Pier annex rope count was 12.','North Pier annex rope count was 16.'],
             'Has the North Pier dispute been rejected yet?',[(0,1)])
    assert answer_from_history(b) is None
    b['query']['text']='Has the North Pier annex dispute been rejected yet?'
    assert answer_from_history(b) is not None
    b['evidence'].pop()
    assert answer_from_history(b) is None


def test_approval_is_not_an_adoption_and_negation_is_preserved():
    b=bundle(['Quartz reported 11 boxes.','Quartz reported 15 boxes.'],
             'Which value did Quartz formally adopt?',[(0,1)])
    assert answer_from_history(b) is None
    for result,document in [(True,'The council formally adopted 15 for Quartz.'),
                            (False,'The council did not adopt 15 for Quartz.'),
                            (False,'The committee adopted 15 for Quartz if the recount agrees.'),
                            (False,'The council formally adopted 15 for Quartz annex.')]:
        sample=bundle(['Quartz reported 11 boxes.','Quartz reported 15 boxes.',document],
                      b['query']['text'],[(0,1)])
        a=answer_from_history(sample)
        assert bool(a)==result
        if result:
            assert a['claims'][0]['evidence_ids']==['s2']
            assert document in a['original_text']


def test_two_incompatible_adoptions_require_reader():
    b=bundle(['The council adopted 15 for Quartz.','The board adopted 17 for Quartz.'],
             'Which value did Quartz formally adopt?',[])
    assert answer_from_history(b) is None


def test_korean_status_and_unsupported_actor_request():
    b=bundle(['한들항에서 조명 12개를 확인했다.','한들항에서 조명 16개를 확인했다.'],
             '한들항 기록 간의 불일치가 기각됐나요?',[(0,1)],'rejected')
    a=answer_from_history(b)
    assert a and '반려' in a['original_text']
    b['query']['text']='한들항의 두 기록을 누가 반려했나요?'
    assert answer_from_history(b) is None


def test_enclosing_sentence_restores_subject_without_using_distant_mention():
    texts=['Kestrel uses blue dye. South Pier reports 16 crates.',
           'Kestrel uses red ink. South Pier reports 20 crates.']
    b=bundle(texts,'What is the status of the Kestrel dispute?',[(0,1)])
    for k,i in [('previous',0),('incoming',1)]:
        text=texts[i];at=text.index('reports')
        b['snapshot']['proposals'][0]['candidate'][k]=dict(source_id=f's{i}',start=at,end=len(text),quote=text[at:])
    assert answer_from_history(b) is None
    b['query']['text']='What is the status of the South Pier dispute?'
    assert answer_from_history(b) is not None


@pytest.mark.parametrize('record', [
    'The board adopted a proposal to investigate Quartz. A final value is still unknown.',
    'The board adopted neither proposed value for Quartz.',
    'The board adopted a 15-day schedule for Quartz.',
    'The board adopted the proposal "15" for Quartz.',
    'The board adopted 15 pending confirmation for Quartz.',
])
def test_adoption_object_must_be_an_affirmative_bound_value(record):
    b = bundle([record], 'Which value did Quartz formally adopt?', [])
    assert answer_from_history(b) is None


def test_explicit_nonnumeric_adoption_and_unparsed_competing_motion():
    q = 'Which value did Quartz formally adopt?'
    record = 'The council adopted the value "amber" for Quartz.'
    assert 'amber' in answer_from_history(bundle([record], q, []))['original_text']
    assert answer_from_history(bundle([record, 'The board adopted neither value for Quartz.'], q, [])) is None


def test_korean_value_adoption_requires_explicit_object():
    q = '한들항의 채택한 값은?'
    assert answer_from_history(bundle(['위원회는 한들항의 운영 값으로 15를 채택했다.'], q, []))
    assert answer_from_history(bundle(['위원회는 한들항의 조사를 위한 제안을 채택했다.'], q, [])) is None
