from types import SimpleNamespace
import pytest
from team_memory.answering import scope8, intent10

@pytest.mark.parametrize('profile', ['M1','M2','M3','M4','M5'])
def test_trial(profile, monkeypatch):
    calls=[]
    def classify(reader,query):
        calls.append(query)
        return {'intent':'official'}
    monkeypatch.setattr(intent10,'classify',classify)
    audit={}
    with scope8.trial(profile,audit):
        assert scope8.bound_sources()
        assert scope8.enabled(2)==(profile in ('M2','M4','M5'))
        if scope8.enabled(1):
            assert scope8.ensure_request(None,{'text':'x'})=='official'
        scope8.prepare(None,{'query':{'text':'x'},'unresolved_proposal_ids':[]})
        assert len(calls)==int(profile in ('M1','M4','M5'))
        if calls:
            assert scope8.special(None, {}) is None and audit['pair_skipped']
    assert not scope8.bound_sources() and scope8.request_kind() is None

def test_request_memo():
    calls=[]
    def chat(*a,**kw):
        calls.append(1)
        return SimpleNamespace(message=SimpleNamespace(content='{"intent":"ordinary","target":"","attribute":"","location":"","time":""}'))
    reader=SimpleNamespace(llm=SimpleNamespace(chat=chat))
    for profile,n in [('M4',3),('M5',2),('M5',2)]:
        calls.clear()
        with scope8.trial(profile,{}):
            for q in ('a','a','b'):
                intent10.classify(reader,{'text':q})
        assert len(calls)==n
