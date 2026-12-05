"""Request-local query views. The authoritative snapshot is never rewritten."""
from contextlib import contextmanager
from contextvars import ContextVar

from .base import Failure

_mode = ContextVar('query_ablation', default=None)
# (proposal state, official comparison registry)
_CHANNELS = {None: (True, True), 'A2': (False, False), 'A3': (True, False), 'A4': (False, True)}


def current_mode():
    return _mode.get()


def _channels(mode):
    if mode not in _CHANNELS:
        raise ValueError('Unknown query ablation')
    return _CHANNELS[mode]


@contextmanager
def enabled(mode):
    _channels(mode)
    token = _mode.set(mode)
    try:
        yield
    finally:
        _mode.reset(token)


def history_enabled(mode):
    return _channels(mode)[1]


def query_view(snapshot, mode):
    relations, history = _channels(mode)
    if mode is None:
        return snapshot
    view = snapshot.copy()
    if not relations:
        view['proposals'] = []
    if not history:
        view.pop('review_events', None)
    return view


def check_evidence(evidence, mode):
    relations, history = _channels(mode)
    allowed = {'source'}
    if relations:
        allowed.add('review_state')
    if history:
        allowed.add('official_history')
    if any(item['kind'] not in allowed for item in evidence):
        raise Failure('EVIDENCE_INVALID', 'Disabled review channel in query evidence')
