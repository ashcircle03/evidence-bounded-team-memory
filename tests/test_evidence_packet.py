"""Transport-independent checks for the evidence-only MCP reader."""
from copy import deepcopy
import json
from types import SimpleNamespace

import pytest

from team_memory.adapters.base import Failure
from team_memory.adapters.legacy import state_witness
from team_memory.adapters.reader_bridge import evidence_from
from team_memory.answering.evidence_packet import get_evidence
from team_memory.contracts.ports import CallContext


def packet(status):
    sources = [dict(id=sid, owner='lead', speaker='writer', location='log',
                    observed_at='2026-06-04T00:00:00Z', text=text)
               for sid, text in [('first', 'Workshop opens at noon.'),
                                 ('new', 'Workshop opens at dawn. A clock was reset.'),
                                 ('else', 'The café serves tea.')]]
    def span(s, assertion=False):
        text = s['text'].split('. ')[0] + '.' if assertion and '. ' in s['text'] else s['text']
        return dict(source_id=s['id'], start=0, end=len(text), quote=text)
    c = dict(kind='correction', previous=span(sources[0]), incoming=span(sources[1]),
             previous_assertion=span(sources[0], True), incoming_assertion=span(sources[1], True),
             reason='Two times', comparison_snapshot_id='before', history_source_ids=['first'])
    p = dict(id='decision', candidate=c, reviewer='lead', status=status,
             effect='replace_assertion' if status=='approved' else 'none', decided_at=None)
    snapshot = dict(id='snapshot', revision=3, as_of='2026-06-05T00:00:00Z', sources=sources,
                    proposals=[p])
    evidence = [evidence_from(span(s), snapshot, i) for i,s in enumerate(sources,1)]
    evidence.append(evidence_from(state_witness(snapshot,p),snapshot,4))
    return dict(snapshot=snapshot,evidence=evidence,coverage='hits',
                query=dict(text='What are the current opening hours?',time_scope='current',
                           conditions=[],as_of=None),
                unresolved_proposal_ids=['decision'] if status=='pending' else [])


CTX = CallContext('team', 'reader', frozenset({'records:read','evidence:read'}))


def reader(bundle, selection=(1,)):
    captured = []
    def call(port, op, payload, ctx):
        assert ctx == CTX
        if op == 'snapshot.get':
            assert payload == {'snapshot_id':None}
            return deepcopy(bundle['snapshot']), []
        assert op == 'evidence.retrieve'
        assert payload['snapshot'] == bundle['snapshot']
        return deepcopy(bundle), []
    def generate(prompt, body, *, response_format):
        captured.append(json.loads(body))
        assert response_format['type']=='json_schema'
        return json.dumps(dict(reason='ok', selected=selection))
    return SimpleNamespace(workspace_id='team', records=object(), retrieval=object(),
                           max_evidence=100, call=call, captured=captured,
                           relations=SimpleNamespace(generate=generate))


def read(b, selection=(1,), expand=True, pinned=None):
    return get_evidence(reader(b,selection), CTX, 'When is it open?', expand=expand, initial_source_ids=pinned)


@pytest.mark.parametrize('status,expected', [('approved','dawn'),('pending','noon'),
        ('rejected','noon'),('review_conflict','noon')])
def test_only_approved_replaces(status,expected):
    b = packet(status)
    result = read(b,[1,2])
    assert len(result['claims']) == 1
    claim = result['claims'][0]
    assert expected in claim['text']
    assert claim['text']==claim['refs'][0]['quote']
    assert len(result['context'])==1
    assert result['state'][0]['status']==status
    assert 'snapshot' not in result and 'café' not in str(result)


def test_controlled_old_only_does_not_expose_successor_to_selector():
    b = packet('approved')
    gw = reader(b)
    result = get_evidence(gw, CTX, 'Question', expand=True, initial_source_ids=['first'])
    assert len(gw.captured)==1 and 'dawn' not in str(gw.captured)
    assert 'dawn' in result['claims'][0]['text']
    plain = read(b, expand=False, pinned=['first'])
    assert not plain['claims'] and 'dawn' not in str(plain)
    assert 'successor_not_retrieved' in plain['diagnostics']['issues']


def _link(b, sid, quote, previous):
    snap=b['snapshot']
    p=deepcopy(snap['proposals'][0])
    p['id']='review-'+sid
    c=p['candidate']
    c['previous_assertion']=c['previous']=previous
    snap['sources'].append(dict(snap['sources'][0],id=sid,text=quote))
    c['incoming_assertion']=c['incoming']=dict(source_id=sid,start=0,end=len(quote),quote=quote)
    snap['proposals'].append(p)


def test_chain():
    b=packet('approved')
    _link(b,'third','Workshop opens at sunset.',b['snapshot']['proposals'][0]['candidate']['incoming_assertion'])
    result=read(b,pinned=['first'])
    assert result['claims'][0]['text']=='Workshop opens at sunset.'
    assert len(result['state'])==2
    assert {r['source_id'] for r in result['context']}=={'first','new'}


def test_fork_abstains():
    b=packet('approved')
    _link(b,'third','Workshop opens at sunset.',b['snapshot']['proposals'][0]['candidate']['previous_assertion'])
    result=read(b,pinned=['first'])
    assert result['claims']==[]
    assert 'ambiguous_successor' in result['diagnostics']['issues']


def test_cycle_abstains():
    b=packet('approved')
    first=b['snapshot']['proposals'][0]
    other=deepcopy(first)
    other['id']='reverse'
    c=other['candidate']
    for suffix in ['','_assertion']:
        c['previous'+suffix],c['incoming'+suffix]=c['incoming'+suffix],c['previous'+suffix]
    b['snapshot']['proposals'].append(other)
    result=read(b,pinned=['first'])
    assert result['claims']==[]
    assert 'cycle' in result['diagnostics']['issues']


def test_other_topic_in_old_document_does_not_move():
    b=packet('approved')
    src=b['snapshot']['sources'][0]
    src['text']+=' The cafe opens at midnight.'
    result=read(b,[2],pinned=['first'])
    assert result['claims'][0]['text']=='The cafe opens at midnight.'
    assert not result['state']


@pytest.mark.parametrize('bad',[[0],[True],['1'],[999],None])
def test_reject_invented_ids(bad):
    with pytest.raises(Failure,match='Invalid evidence selection'):
        read(packet('approved'),bad)


@pytest.mark.parametrize('ctx',[CallContext('other','reader',CTX.capabilities),
    CallContext('team','reader',frozenset({'records:read'}))])
def test_pinned_cannot_bypass_permission(ctx):
    with pytest.raises(Failure,match='denied'):
        get_evidence(reader(packet('approved')),ctx,'Q',expand=True,initial_source_ids=['first'])


def test_no_hits_and_truncated_are_distinct():
    b=packet('approved')
    b.update(coverage='incomplete')
    res=read(b)
    assert not res['claims'] and 'incomplete' in res['diagnostics']['issues']
    b.update(coverage='no_hits',evidence=[])
    res=read(b)
    assert not res['claims'] and 'no_hits' in res['diagnostics']['issues']


def test_cannot_select_a_fork_branch_as_the_current_value():
    b=packet('approved')
    _link(b,'third','Workshop opens at sunset.',b['snapshot']['proposals'][0]['candidate']['previous_assertion'])
    result=read(b,pinned=['third'])
    assert not result['claims'] and 'ambiguous_successor' in result['diagnostics']['issues']


def test_linked_condition_attached_to_exact_narrow_assertion():
    b=packet('approved')
    s=b['snapshot']['sources'][1]
    s['text']='In winter. Workshop opens at dawn.'
    c=b['snapshot']['proposals'][0]['candidate']
    c['incoming']=c['incoming_assertion']=dict(source_id='new', start=11, end=len(s['text']),quote=s['text'][11:])
    s['record_graph']=dict(status='annotated', units=[dict(id='a',start=0,end=10),
        dict(id='b',start=11,end=len(s['text']))],claims=[dict(claim=['b'],condition=['a'],time=[],subject=[])])
    result=read(b,pinned=['first'])
    assert [r['quote'] for r in result['claims'][0]['refs']]==['Workshop opens at dawn.','In winter.']


@pytest.mark.parametrize('status', ['rejected', 'pending'])
def test_backward_fallback_on_rejected_and_pending(status):
    b = packet(status)
    # Selector picks ONLY [2] (the unadopted incoming correction); graph must recover [1] (noon).
    result = read(b, [2])
    assert len(result['claims']) == 1
    assert 'noon' in result['claims'][0]['text']
    assert len(result['context']) == 1 and 'dawn' in result['context'][0]['quote']
    assert result['state'][0]['status'] == status


def test_backward_then_forward_chain():
    b = packet('approved')
    snap = b['snapshot']
    p_rej = deepcopy(snap['proposals'][0])
    p_rej['id'] = 'review-rejected-third'
    p_rej['status'] = 'rejected'
    p_rej['effect'] = 'none'
    p_rej['decided_at'] = '2026-01-04T00:00:00Z'
    quote = 'Workshop opens at dusk.'
    snap['sources'].append(dict(snap['sources'][0], id='third', text=quote))
    p_rej['candidate']['incoming'] = p_rej['candidate']['incoming_assertion'] = dict(
        source_id='third', start=0, end=len(quote), quote=quote)
    snap['proposals'].append(p_rej)
    b['evidence'].append(dict(kind='source', source_id='third', start=0, end=len(quote), quote=quote))
    # Selector picks only [5] ('third', rejected); graph walks third -> first -> new ('dawn').
    result = read(b, [5], expand=True)
    assert [c['text'] for c in result['claims']] == ['Workshop opens at dawn.']
    assert {s['source_id'] for s in result['context']} == {'first', 'third'}


def test_multifact_doc_partial_replacement():
    b = packet('approved')
    s1 = b['snapshot']['sources'][0]
    fact_a = 'Workshop opens at noon.'
    fact_b = 'Parking costs 5 dollars.'
    s1['text'] = f'{fact_a} {fact_b}'
    b['evidence'][0] = dict(b['evidence'][0], end=len(s1['text']), quote=s1['text'])
    c = b['snapshot']['proposals'][0]['candidate']
    c['previous'] = c['previous_assertion'] = dict(source_id='first', start=0, end=len(fact_a), quote=fact_a)
    # Querying Fact B (index 2 in visible) returns Fact B untouched.
    res_b = read(b, [2], expand=True)
    assert [x['text'] for x in res_b['claims']] == [fact_b]
    assert not res_b['state']
    # Querying Fact A (index 1 in visible) walks forward to 'dawn'.
    res_a = read(b, [1], expand=True)
    assert [x['text'] for x in res_a['claims']] == ['Workshop opens at dawn.']


def test_get_evidence_disables_legacy_retrieval_expansion():
    from team_memory.adapters import ablation
    b = packet('approved')
    modes = []

    def call(port, op, payload, ctx):
        if op == 'snapshot.get':
            return deepcopy(b['snapshot']), []
        assert op == 'evidence.retrieve'
        modes.append(ablation.current_mode())
        return deepcopy(b), []

    gw = SimpleNamespace(
        workspace_id='team', records=object(), retrieval=object(), max_evidence=100,
        call=call, relations=SimpleNamespace(generate=lambda *a, **kw: json.dumps(dict(reason='ok', selected=[1]))),
    )
    assert ablation.current_mode() is None
    get_evidence(gw, CTX, 'When is it open?', expand=False)
    get_evidence(gw, CTX, 'When is it open?', expand=True)
    assert modes == ['A2', 'A2']
    assert ablation.current_mode() is None
