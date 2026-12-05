import json
from copy import deepcopy
from types import SimpleNamespace as NS
from unittest.mock import Mock

import pytest

from team_memory.answering.time10 import check


def fixture():
    texts = ['The venue decided to switch to pine next year.', 'An oak test ran yesterday.']
    sources = [dict(text=t, id=str(i)) for i,t in enumerate(texts,1)]
    evidence = [dict(kind='official_history', id='h', quote='The comparison was approved.')]
    evidence.extend(dict(kind='source', source_id=s['id'], id='s'+s['id'], quote=s['text'],
                         start=0,end=len(s['text']),conditions=['venue']) for s in sources)
    bundle = dict(query=dict(text='Was a switch decided?',conditions=['venue']),
                  snapshot=dict(id='a',sources=sources,proposals=[]),evidence=evidence)
    claims = [dict(text=texts[0]+' [2]',evidence_ids=['s1']),
              dict(text='Oak is in use. [3]',evidence_ids=['s2'])]
    answer = dict(snapshot_id='a', outcome='answered', claims=claims, unattributed=[],
                  original_text=' '.join(c['text'] for c in claims))
    findings = [dict(claim=i, role=role, requested='decision', source=i+1, quote=texts[i-1],
                     exact_scope=True, all_clauses_supported=True, effective_time_supported=True)
                for i,role in enumerate(['scheduled','observed'],1)]
    guard = dict(intent='operation',unambiguous=True,sufficient_after_filter=True,findings=findings)
    return bundle,answer,guard


def call(bundle, answer, guard, audit):
    llm=Mock()
    llm.chat.return_value = NS(message=NS(content=json.dumps(guard)))
    return check(NS(llm=llm), bundle, answer, audit)


def test_preserve_future_and_remove_unsupported_current():
    bundle,answer,guard = fixture()
    before = deepcopy((bundle,answer))
    audit={}
    result=call(bundle,answer,guard,audit)
    assert result['original_text']==answer['claims'][0]['text']
    assert result['claims'][0]['evidence_ids']==['s1']
    assert result['claims'][0]['answer_span']==dict(start=0,end=len(result['original_text']))
    assert (bundle,answer)==before
    assert audit['action']=='filtered'


@pytest.mark.parametrize('case',['reviewed','observed','implementation','scope','time','bad_quote',
    'bad_offset','bad_conditions','other_record','authority','core_missing','duplicate','missing',
    'invalid_output','extra_fact','uncited','role_conflict','no_original'])
def test_reject_unsupported(case):
    bundle,answer,guard=fixture()
    row=guard['findings'][0]
    if case in ('reviewed','observed'):row['role']=case
    if case=='implementation':row['requested']='implementation'
    if case=='scope':row['exact_scope']=False
    if case=='time':row['effective_time_supported']=False
    if case=='bad_quote':row['quote']='A different record'
    if case=='bad_offset':bundle['evidence'][1]['start']=1
    if case=='bad_conditions':bundle['evidence'][1]['conditions']=[]
    if case=='other_record':row['source']=3
    if case=='authority':guard['unambiguous']=False
    if case=='core_missing':guard['sufficient_after_filter']=False
    if case=='duplicate':guard['findings'].append(row)
    if case=='missing':guard['findings'].pop()
    if case=='invalid_output':guard={}
    if case=='extra_fact':row['all_clauses_supported']=False
    if case=='uncited':answer['claims'][0]['evidence_ids']=['h']
    if case=='role_conflict':guard['intent']='other'
    if case=='no_original':bundle['evidence']=bundle['evidence'][:1]
    result=call(bundle,answer,guard,{'request10':{'intent':'operation'}})
    assert result['outcome']=='abstained' and not result['claims']


@pytest.mark.parametrize('intent',['official','record_reports','ordinary','actual_value','both','uncertain'])
def test_unrelated_no_call(intent):
    bundle,answer,_=fixture()
    reader=Mock()
    assert check(reader,bundle,answer,{'request10':{'intent':intent}}) is answer
    reader.llm.chat.assert_not_called()


def test_standalone_other():
    bundle,answer,guard=fixture()
    guard.update(intent='other',findings=[])
    assert call(bundle,answer,guard,{}) is answer
