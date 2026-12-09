"""Managed whole-document registration, with only the generation boundary mocked."""
import json
import pytest

from team_memory.records.graph import construct
from team_memory.review import whole
from tests.test_managed_updates import ingest, service


def annotate(source):
    def generate(_, data):
        return json.dumps(dict(claims=[
            dict(claim=[r['id']], condition=[], time=[], subject=[], basis=[], stance='observation')
            for r in json.loads(data)['sentences']]))
    return construct(source, generate)


@pytest.mark.parametrize('choice,effect', [('approve', 'replace_assertion'), ('reject','none')])
@pytest.mark.parametrize('fallback', [True, False])
def test_real_registration_and_review(tmp_path, monkeypatch, choice, effect, fallback):
    monkeypatch.setenv('PLAN1_FLAGS','whole')
    gw,call = service(tmp_path)
    gw.record_builder = annotate
    old = 'During the holiday the south line had four trains.'
    other = 'During the holiday the north line had five trains.'
    new = 'During the holiday the south line had nine trains.'
    trace = []
    def generate(prompt, content, response_format):
        name=response_format['json_schema']['name']
        trace.append(name)
        body=json.loads(content)
        if name=='review_targets':
            return json.dumps(dict(reason='One report updates a schedule.', **{
                k: 'correction' if new in body['incoming'] and old in text else 'none'
                for k,text in body['approved'].items()}))
        if name=='review_anchors':
            assert [a['text'] for a in body['anchors']['incoming']] == [new, 'Counts were verified.']
            return json.dumps(dict(links=[] if fallback else [dict(previous=1, incoming=1)]))
        assert name=='review_quotes'
        return json.dumps(dict(links=[dict(previous=old,incoming=new)]))
    gw.relations.generate=generate
    for n,text in enumerate((old,other)):
        res=call('ingest',ingest('r'+str(n),text,n))
        assert res['status']=='ok',res
    trace.clear()
    cmd=ingest('member',new+' Counts were verified.',2,'worker')
    result=call('ingest',cmd,'worker')
    assert result['status']=='ok',result
    assert trace==['review_targets','review_anchors']+(['review_quotes'] if fallback else [])
    snap=gw.records.snapshot()
    p,=snap['proposals']
    assert p['status']=='pending' and p['reviewer']=='lead'
    candidate=p['candidate']
    assert candidate['previous_assertion']['quote']==old
    assert candidate['incoming_assertion']['quote']==new
    assert set(candidate['history_source_ids'])=={'r0','r1'}
    assert len(result['data']['proposal_ids'])==1
    vote=dict(idempotency_key='vote',expected_revision=snap['revision'],proposal_id=p['id'],choice=choice)
    assert call('review',vote,'worker')['errors'][0]['code']=='FORBIDDEN'
    assert call('review',vote)['status']=='ok'
    assert gw.records.snapshot()['proposals'][0]['effect']==effect
    assert gw.records.snapshot(snap['id'])==snap
    assert call('review',vote)['data']['replayed']
    trace.clear()
    assert call('ingest',cmd,'worker')['data']['proposal_ids']==[p['id']]
    assert not trace
    monkeypatch.setenv('PLAN1_FLAGS','')
    assert call('ingest',cmd,'worker')['errors'][0]['code']=='IDEMPOTENCY_CONFLICT'


@pytest.mark.parametrize('quote', ['Invented.', 'Rain.', '', 'Wind. Rain.'])
def test_bad_grounding_does_not_change_knowledge(tmp_path, monkeypatch, quote):
    monkeypatch.setenv('PLAN1_FLAGS','whole')
    gw,call=service(tmp_path)
    def generate(prompt, content, response_format):
        if prompt==whole.SCREEN:
            return json.dumps(dict(reason='Check reports.',doc1='correction'))
        return json.dumps(dict(links=[dict(previous='Sun.', incoming=quote)]))
    gw.relations.generate=generate
    assert call('ingest',ingest('p','Sun.',0))['status']=='ok'
    res=call('ingest',ingest('n','Wind. Rain. Rain.',1))
    assert res['status']=='partial',res
    assert res['errors'][0]['item_id']=='p'
    assert not gw.records.snapshot()['proposals']


def test_non_manager_and_no_target(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN1_FLAGS','whole')
    gw,call=service(tmp_path)
    gw.relations.generate=lambda *args,**kwargs: pytest.fail('no approved records')
    assert call('ingest',ingest('e','Old.',0,'writer'),'writer')['status']=='ok'
    assert call('ingest',ingest('p','Prior.',1))['status']=='ok'
    gw.relations.generate=lambda *args,**kwargs: json.dumps(dict(reason='Different topic.',doc1='none'))
    assert call('ingest',ingest('n','New.',2))['status']=='ok'
    assert not gw.records.snapshot()['proposals']


def test_reconsider_preserves_previous(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN1_FLAGS','whole')
    gw,call=service(tmp_path)
    old,new='The cost is low.','The estimate was invalid.'
    def generate(prompt, content, response_format):
        if prompt==whole.SCREEN:
            return json.dumps(dict(reason='Cost challenged.',doc1='reconsider'))
        return json.dumps(dict(links=[dict(previous=old,incoming=new)]))
    gw.relations.generate=generate
    assert call('ingest',ingest('p',old,0))['status']=='ok'
    assert call('ingest',ingest('n',new,1))['status']=='ok'
    p,=gw.records.snapshot()['proposals']
    assert p['candidate']['kind']=='reconsider'
    assert p['candidate']['incoming_assertion'] is None
    res=call('review',dict(idempotency_key='vote',expected_revision=2+1,proposal_id=p['id'],choice='approve'))
    assert res['status']=='ok'
    assert gw.records.snapshot()['proposals'][0]['effect']=='authorize_reconsideration'


@pytest.mark.parametrize('owner', ['lead','worker'])
def test_chain_retires_only_approved_assertions(tmp_path, monkeypatch,owner):
    monkeypatch.setenv('PLAN1_FLAGS','whole')
    gw,call=service(tmp_path)
    seen=[]
    def generate(prompt, content, response_format):
        body=json.loads(content)
        if prompt==whole.SCREEN:
            seen.append(list(body['approved'].values()))
            return json.dumps(dict(reason='Changed fee.',**{key:'correction' for key in body['approved']}))
        return json.dumps(dict(links=[body['reports']]))
    gw.relations.generate=generate
    initial='Service costs three euros.'
    assert call('ingest',ingest('p',initial,0))['status']=='ok'
    current=initial
    for index, (text, choice) in enumerate([('Service costs five euros.', 'approve'),
                                             ('Service costs ten euros.', 'reject'),
                                             ('Service costs six euros.', 'approve')]):
        res=call('ingest',ingest('n'+str(index),text,gw.records.snapshot()['revision'],owner),owner)
        assert res['status']=='ok',res
        assert seen[-1]==[current]
        pid,=res['data']['proposal_ids']
        prop=next(p for p in gw.records.snapshot()['proposals'] if p['id']==pid)
        assert prop['candidate']['previous_assertion']['quote']==current
        vote=dict(proposal_id=pid,choice=choice,idempotency_key='v'+str(index),
                  expected_revision=gw.records.snapshot()['revision'])
        assert prop['reviewer']=='lead'
        if owner=='worker' and index:
            from team_memory.contracts.validation import check_snapshot, ContractError
            from team_memory.adapters.base import request
            from team_memory.contracts.ports import CallContext
            assert prop['candidate']['inherited_from']==first
            forged=gw.records.snapshot()
            target=next(p for p in forged['proposals'] if p['id']==pid)
            part=target['candidate']['previous_assertion']
            part['start'] += 1
            part['quote']=part['quote'][1:]
            with pytest.raises(ContractError,match='exact target'):
                check_snapshot(forged)
            cmd=dict(candidate=prop['candidate'],expected_revision=forged['revision'],idempotency_key='rogue')
            reply=gw.records.handle(request('proposal.submit',cmd,workspace_id='test',request_id='req'),
                                    context=CallContext('test','worker',frozenset({'records:write'})))
            assert reply['errors'][0]['code']=='FORBIDDEN',reply
            assert call('review',vote,'worker')['errors'][0]['code']=='FORBIDDEN'
        if not index:
            first=pid
        assert call('review',vote)['status']=='ok'
        if choice=='approve':
            current=text


def test_mixed_document_retains_other_assertions(tmp_path, monkeypatch):
    monkeypatch.setenv('PLAN1_FLAGS','whole')
    gw,call=service(tmp_path)
    gw.record_builder=annotate
    initial='Morning shift starts at six. Afternoon shift starts at two.'
    def generate(prompt, content, response_format):
        body=json.loads(content)
        if prompt==whole.SCREEN:
            return json.dumps(dict(reason='Revised schedule.', **{
                k:'correction' if text==initial else 'none' for k,text in body['approved'].items()}))
        return json.dumps(dict(links=[dict(previous=i, incoming=i) for i in
                                     range(1,len(body['anchors']['incoming'])+1)]))
    gw.relations.generate=generate
    assert call('ingest',ingest('p',initial,0))['status']=='ok'
    res=call('ingest',ingest('n','Morning shift starts at five.',1))
    pid,=res['data']['proposal_ids']
    assert call('review',dict(proposal_id=pid,choice='approve',idempotency_key='v',expected_revision=3))['status']=='ok'
    res=call('ingest',ingest('next','Morning shift starts at eight. Afternoon shift starts at three.',4))
    pid,=res['data']['proposal_ids']
    prop=next(p for p in gw.records.snapshot()['proposals'] if p['id']==pid)
    assert prop['candidate']['previous_assertion']['quote']=='Afternoon shift starts at two.'
