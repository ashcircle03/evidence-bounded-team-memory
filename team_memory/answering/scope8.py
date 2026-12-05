"""Request-scoped experiments. Keep the original evidence contract intact."""
from contextlib import contextmanager
from contextvars import ContextVar

_state=ContextVar('relation_scope_trial',default=None)

_memo = ContextVar('trial10_identical_checks', default=None)

def memo():
    return _memo.get()

PROFILES10 = {f'M{i}' for i in range(1, 6)}

PROFILES11 = {'N1'}

def retry_enabled():
    return enabled(2) or bool(_state.get() and _state.get()[0] in PROFILES11)

def enabled(feature):
    return bool(_state.get() and _state.get()[0] in {f'M{feature}', 'M4', 'M5'})

def audit10():
    return _state.get()[1] if _state.get() else {}

def request_kind():
    return audit10().get('request10', {}).get('intent') if enabled(1) else None

def bound_sources():
    return bool(_state.get() and _state.get()[0] in PROFILES10 | PROFILES11 | {"L1"})

@contextmanager
def trial(profile, audit):
    if profile not in PROFILES10 | PROFILES11 and profile != "L1" and profile not in {f'K{i}' for i in range(1,8)}:
        raise ValueError(profile)
    cache = _memo.set({} if profile=='M5' else None)
    token=_state.set((profile,audit))
    try:
        yield
    finally:
        _state.reset(token)
        _memo.reset(cache)

def ensure_request(reader, query):
    from .intent10 import classify
    audit = audit10()
    if 'request10' not in audit and 'intent_error' not in audit:
        try:
            audit['request10'] = classify(reader, query)
        except Exception as exc:
            audit['intent_error'] = type(exc).__name__
    return request_kind()

def prepare(reader,bundle):
    if not _state.get():
        return
    profile,audit=_state.get()
    if enabled(1):
        ensure_request(reader, bundle['query'])
    audit.update(profile=profile, relations=[], gates={})
    if profile != 'M5':
        _relations(reader, bundle, profile, audit)

def _relations(reader, bundle, profile, audit):
    ids=bundle['unresolved_proposal_ids']
    if not ids or profile=='K6':
        return
    from team_memory.retrieval.relevance8 import classify
    try:
        rows=classify(reader,bundle)
        if len(rows)!=len(ids) or {r['proposal_id'] for r in rows}!=set(ids):
            raise ValueError('incomplete classification')
        audit['relations']=rows
    except Exception as e:
        audit['failure']=type(e).__name__

def blocking(bundle,gate):
    ids=bundle['unresolved_proposal_ids']
    if not _state.get():
        return ids
    profile,audit=_state.get()
    blocked=ids
    if profile=='K6' and gate in ('K2','K3'):
        blocked=[]
    elif profile in (gate,'K7'):
        clear={r['proposal_id'] for r in audit.get('relations',[]) if r['relevance']=='irrelevant'}
        blocked=[p for p in ids if p not in clear]
    audit.setdefault('gates',{})[gate]=list(blocked)
    return blocked

def special(reader,bundle):
    if not _state.get():return None
    profile,audit=_state.get()
    if request_kind() in ('official', 'ordinary', 'operation', 'actual_value'):
        audit['pair_skipped'] = True
        return None
    if profile == 'M5':
        _relations(reader, bundle, profile, audit)
    for gate,mod in [('K4','pair8'),('K5','decision8')]:
        if profile not in (gate,'K7') and not (bound_sources() and gate=='K4'):continue
        from importlib import import_module
        audit[gate]={}
        try:
            ans=import_module('.'+mod,__package__).decide(reader,bundle,audit[gate],audit['relations'])
        except Exception as e:
            audit[gate]['error']=type(e).__name__
            continue
        if ans is not None:
            audit['selected']=gate
            return ans
    return None
