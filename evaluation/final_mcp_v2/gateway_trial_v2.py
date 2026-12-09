"""MCP v2 trial runner using real managed_tools, zero-extraction sentence grounding, and multi-step chains."""
import time
from team_memory.mcp_gateway.managed import managed_tools
from team_memory.answering.evidence_packet import get_evidence
from team_memory.review.managed_comparison import comparing


def _append(case, g, op, actor, **kwargs):
    receipt, errors = g.call(
        g.records,
        op,
        dict(**kwargs, idempotency_key=case + '-init-' + str(g.records.snapshot()['revision']),
             expected_revision=g.records.snapshot()['revision']),
        actor,
    )
    if errors:
        raise ValueError(errors)


def _sent_span(src, quote):
    if not quote:
        return dict(source_id=src['id'], start=0, end=len(src['text']), quote=src['text'])
    idx = src['text'].find(quote)
    if idx < 0:
        raise ValueError(f"Quote not found in {src['id']}: {quote}")
    return dict(source_id=src['id'], start=idx, end=idx + len(quote), quote=quote)


def _updates(row):
    if 'updates' in row:
        return row['updates']
    res = [dict(text=row['new'], target_sid=f"doc{row['target']+1}", decision=row['decision'])]
    if row.get('next_report'):
        res.append(dict(text=row['next_report'], target_sid=f"doc{len(row['priors'])+1}", decision=row['decision']))
    return res


def execute(row, root, parts, calls, result, arm):
    from run import CallContext, READ, WRITE, REVIEW
    from trial_v2 import source_v2, vote_step, queries
    from team_memory.adapters.runtime import connect_managed

    case = row['id']
    history = 'next_report' in row
    manager = CallContext(case, 'team', READ | WRITE | REVIEW)
    writer = CallContext(case, 'member', READ | WRITE)
    expand = arm in ('M2v2', 'M2')

    def setup(path):
        # Zero-extraction: pass record_builder=None when using whole,sent!
        return connect_managed(
            path / 'records',
            workspace_id=case,
            manager='team',
            llm=parts['llm'],
            embed_model=parts['embed'],
            tokenizer=parts['tokenizer'],
            generate=parts['generate'],
            record_builder=None,
            cache_root=path / 'cache',
        )

    def prepare(g):
        _, errors = g.call(g.retrieval, 'evidence.prepare', dict(snapshot=g.records.snapshot()), manager)
        if errors:
            raise ValueError(errors)

    g = setup(root)
    for i, t in enumerate(row['priors'], 1):
        _append(case, g, 'record.append', manager, source=source_v2(i, t))
    prepare(g)

    original = g.call

    def trace(port, op, payload, ctx):
        data, errors = original(port, op, payload, ctx)
        if op in ('history.search', 'relations.compare', 'proposal.submit', 'evidence.retrieve'):
            result.setdefault('ports', []).append(
                dict(op=op, stage=calls.label, errors=errors,
                     data=data if op != 'evidence.retrieve' else (data or {}).get('evidence'))
            )
        return data, errors

    g.call = trace
    tools = managed_tools(g, manager, expand=expand)
    send = managed_tools(g, writer, expand=expand)
    result['targets'] = []
    result['step_targets'] = []
    result['reviews'] = []
    updates = _updates(row)

    for step_idx, upd in enumerate(updates):
        n = len(row['priors']) + 1 + step_idx
        calls.label = 'register'
        s = source_v2(n, upd['text'], owner='member')
        r = send('add_record', source_id=s['id'], text=upd['text'], speaker='member',
                 location=s['location'], observed_at=s['observed_at'], output='json')
        result.setdefault('ingest', []).append(r)
        if r['status'] == 'error':
            raise RuntimeError(r.get('errors'))
        snap = g.records.snapshot()
        step_t = []
        for p in snap['proposals']:
            if p['status'] != 'pending':
                continue
            cand = p['candidate']
            sid, k = cand['previous']['source_id'], cand['kind']
            result['targets'].append([sid, k])
            step_t.append([sid, k])
            if history and row['decision'] == 'pending':
                continue
            choice = vote_step(upd, sid, k)
            calls.label = 'review'
            review = tools('review', proposal_id=p['id'], choice=choice, output='json')
            result['reviews'].append([p['id'], choice, review])
        result['step_targets'].append(step_t)

    result['snapshot'] = g.records.snapshot()
    if history:
        for condition in ['natural', 'controlled']:
            for flag in [False, True]:
                key = condition + ('_on' if flag else '_off')
                calls.label = key
                result[key] = (
                    managed_tools(g, manager, expand=flag)('get_evidence', question=row['current'])
                    if condition == 'natural'
                    else get_evidence(g, manager, row['current'], expand=flag, initial_source_ids=['doc1'])
                )
        return

    for stage, q in queries(row):
        calls.label = stage
        result[stage] = tools('get_evidence', question=q)

    if all(u['decision'] == 'none' for u in updates):
        return
    result['primary_seconds'] = time.monotonic() - result['start']
    restore_aux(case, manager, writer, root, result['snapshot'], row, updates, result, calls, arm, setup, prepare, vote_step, queries)


def restore_aux(case, manager, writer, root, snap, row, updates, result, calls, arm, setup, prepare, vote_step, queries):
    calls.label = 'aux_restore'
    other = setup(root / 'aux')
    byid = {s['id']: s for s in snap['sources']}
    for i in range(1, len(row['priors']) + 1):
        s = byid[f'doc{i}']
        _append(case, other, 'record.append', manager, source=s)
    prepare(other)
    external = managed_tools(other, manager, expand=arm in ('M2v2', 'M2'))
    approved_pids = {}
    result['aux_reviews'] = []
    for step_idx, upd in enumerate(updates):
        n = len(row['priors']) + 1 + step_idx
        s = byid[f'doc{n}']
        _append(case, other, 'record.append', writer, source=s)
        prepare(other)
        if upd['decision'] == 'none' or not upd.get('target_sid'):
            continue
        prev_src = byid[upd['target_sid']]
        old = _sent_span(prev_src, upd.get('target_quote'))
        new = _sent_span(s, upd.get('incoming_quote'))
        cur_snap = other.records.snapshot()
        cand = dict(
            kind='correction',
            previous=old,
            incoming=new,
            comparison_snapshot_id=cur_snap['id'],
            history_source_ids=[old['source_id']],
            previous_assertion=old,
            incoming_assertion=new,
            reason='External manager review',
        )
        if prev_src['owner'] != manager.principal_id:
            cand['inherited_from'] = approved_pids[prev_src['id']]
            with comparing(['whole', 'sent'], manager=manager.principal_id):
                _append(case, other, 'proposal.submit', manager, candidate=cand)
        else:
            _append(case, other, 'proposal.submit', manager, candidate=cand)
        pending_p = [p for p in other.records.snapshot()['proposals'] if p['status'] == 'pending'][0]
        choice = 'approve' if upd['decision'] == 'adopt' else 'reject'
        rev = external('review', proposal_id=pending_p['id'], choice=choice, output='json')
        result['aux_reviews'].append(rev)
        if rev['status'] != 'ok':
            raise RuntimeError('aux review failed')
        if choice == 'approve':
            approved_pids[s['id']] = pending_p['id']
    for stage, q in queries(row):
        calls.label = 'aux_' + stage
        result[calls.label] = external('get_evidence', question=q)
