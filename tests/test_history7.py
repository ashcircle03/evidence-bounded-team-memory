from team_memory.answering import history7 as h


def run(monkeypatch, kind='latest', target='H1', subject=None, stale=False, marker=False):
    events = [dict(source_ids=list(pair), subject=topic, revision=i, actor='lead',
                   choice=choice, at='now') for i, (pair, topic, choice) in enumerate([
                       ('ab', 'speed', 'approve'), ('ab', 'speed', 'reject'),
                       ('ab', 'size', 'approve'), ('ac', 'speed', 'approve')], 1)]
    snap = dict(id='s', revision=4, review_events=events, proposals=[])
    scope = dict(snapshot_id='s', source_ids=[], subject=None)
    ledger = dict(id='l', kind='official_history', conditions=[], history_scope=scope,
                  quote=h.render_history(snap, scope) + (' ' if stale else ''))
    bundle = dict(snapshot=snap, evidence=[ledger], query=dict(text='review', conditions=[]),
                  unresolved_proposal_ids=[])
    def ask(reader, packet, task, schema, name):
        if schema is h.Selection:
            assert all('actions' not in t for t in packet['targets'].values())
            return schema(kind=kind, target=target, absent_subject=subject)
        return schema(exact_scope_and_complete=True,
                      answer='bad [99]' if marker else 'revisions '+','.join(str(a['revision']) for a in packet['actions']))
    monkeypatch.setattr(h, '_ask', ask)
    return h.decide(None, bundle, {})


def test_scope(monkeypatch):
    assert run(monkeypatch)[0]['original_text'].startswith('revisions 2 ')
    assert run(monkeypatch, 'history')[0]['original_text'].startswith('revisions 1,2 ')
    assert run(monkeypatch, marker=True) is None
    assert run(monkeypatch, stale=True) is None
    assert run(monkeypatch, 'fallback') is None


def test_absence(monkeypatch):
    assert run(monkeypatch, 'absent', 'S4', 'speed') is None
    assert run(monkeypatch, 'absent', 'S4', 'length') is not None
    assert run(monkeypatch, 'absent', 'H1', 'length') is None
