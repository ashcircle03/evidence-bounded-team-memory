"""Request-scoped development options. No implicit change to deployed readers."""
from contextlib import contextmanager, ExitStack
from contextvars import ContextVar

_enabled = ContextVar('answer_candidates', default=frozenset())


@contextmanager
def candidate(*features):
    flags = frozenset(features)
    if flags - {'intent', 'validation', 'operation', 'retrieval', 'simple'}:
        raise ValueError('Unknown candidate')
    with ExitStack() as stack:
        if 'intent' in flags:
            from .official_review import capture
            stack.enter_context(capture(profile='H1'))
        if 'validation' in flags:
            from .pipeline import final_validation
            stack.enter_context(final_validation())
        if 'retrieval' in flags:
            from team_memory.retrieval.official_history import semantic_retrieval
            stack.enter_context(semantic_retrieval())
        token = _enabled.set(flags)
        try:
            yield
        finally:
            _enabled.reset(token)


def specialized(reader, bundle, trace):
    flags = _enabled.get()
    from .routing import route
    if route() in (None, 'operation') and 'operation' in flags:
        from .operation import decide
        answer = decide(reader, bundle, trace)
        if answer is not None:
            return answer
    if 'simple' in flags:
        from .simple import direct
        return direct(reader, bundle, trace)
    return None


_trial = ContextVar('round_seven', default=None)


def active7(name):
    return _trial.get() in (name, 'J6')


@contextmanager
def trial7(profile):
    if profile not in ('G5','J1','J2','J3','J4','J5','J6'):
        raise ValueError(profile)
    token = _trial.set(profile)
    try:
        with ExitStack() as stack:
            if active7('J1'):
                from .pipeline import j7_validation
                stack.enter_context(j7_validation())
            yield
    finally:
        _trial.reset(token)


def try7(reader, bundle, trace):
    if active7('J5'):
        from . import history7
        value = history7.decide(reader, bundle, trace)
        if value is not None:
            return value
    if active7('J3'):
        from . import pair7
        value = pair7.decide(reader, bundle, trace)
        if value is not None:
            return value
    if active7('J4'):
        from . import decision7
        return decision7.decide(reader, bundle, trace)
