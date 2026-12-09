"""Project validated claim-pair judgments into owner-reviewed replacement requests.

The original comparison stays in the ingest journal. This projection cannot vote.
Only the configured manager's original assertions may be replaced.
"""
from team_memory.contracts.relation_pairs import comparison_pairs


def _claim_spans(source):
    """Map Records assertion IDs to (assertion, context), without merging independent heads."""
    graph = source.get('record_graph', {})
    if graph.get('status') != 'annotated':
        return {}
    units = {u['id']: u for u in graph['units']}

    def span(ids):
        start = min(units[k]['start'] for k in ids)
        end = max(units[k]['end'] for k in ids)
        return dict(source_id=source['id'], start=start, end=end, quote=source['text'][start:end])

    # Records emits uncovered punctuation and joining words as units too.
    # Only an independently grounded field between the endpoints is a boundary.
    grounded = {uid for c in graph['claims'] for role in ('claim', 'subject', 'time', 'condition', 'basis')
                for uid in c[role]}
    result = {}
    for claim in graph['claims']:
        assertions = claim.get('assertions')
        anchors = assertions or [{'unit_ids': claim['claim'], 'kind': 'assertion'}]
        # A split measurement (subject followed by its value) is one approval.
        # Two independently asserted observations in one claim must stay separate.
        joint = (sum(a['kind'] == 'assertion' for a in anchors) == 1
                 and all(a['kind'] in ('assertion', 'continuation', 'qualification') for a in anchors))
        scope = set(claim['condition'] + claim['time'] + claim['subject'])
        context = span(set(claim['claim']) | scope | set(claim['basis']))
        for n, anchor in enumerate(anchors):
            key = claim['id'] if assertions is None else f"{claim['id']}/{n}"
            core = set(claim['claim'] if joint else anchor['unit_ids'])
            wanted = core | scope
            assertion = span(wanted)
            # A single interval must not silently adopt intervening assertions.
            if any(uid in grounded - wanted and u['start'] < assertion['end'] and u['end'] > assertion['start']
                   for uid, u in units.items()):
                assertion = span(core)
            if any(uid in grounded - (core | scope) and u['start'] < assertion['end'] and u['end'] > assertion['start']
                   for uid, u in units.items()):
                # Non-contiguous targets without an exact replacement boundary.
                result[key] = None
            else:
                result[key] = assertion, context
    return result


def review_candidates(plan, comparison, manager, *, flags=(), roles=None):
    """Keep informational pairs and publish at most one vote per exact replacement."""
    sources = {s['id']: s for s in comparison['snapshot']['sources']}
    pairs = {p['pair_id']: p for p, _ in comparison_pairs(comparison)}
    index = {}
    updates = {}
    notices = {}
    informational = {}
    active = [r for r in plan['judgments'] if r['kind'] != 'unrelated']
    for row, candidate in zip(active, plan['candidates'], strict=True):
        pair = pairs[row['pair_id']]
        if candidate['kind'] == 'coexist':
            informational[row['pair_id']] = candidate
            continue
        if sources[candidate['previous']['source_id']]['owner'] != manager:
            continue
        proposal = dict(candidate, kind='correction')
        for side in ('previous', 'incoming'):
            sid = candidate[side]['source_id']
            if sid not in index:
                index[sid] = _claim_spans(sources[sid])
            target = index[sid].get(pair[side + '_claim_id'], (candidate[side], candidate[side]))
            if target is None:
                # Preserve a conflict-only flag; it cannot authorize a replacement.
                proposal = candidate
                break
            proposal[side + '_assertion'], proposal[side] = target
        key = tuple((s['source_id'], s['start'], s['end'])
                    for s in (proposal['previous_assertion'] or proposal['previous'],
                              proposal['incoming_assertion'] or proposal['incoming']))
        if (roles or {}).get(row['pair_id']) == 'challenge':
            # A notice has no adoptable assertion. Bind it to its exact old
            # assertion, never to an arbitrary other change from the same report.
            notice = dict(candidate, kind='reconsider' if 'd5' in flags else 'conflict',
                          previous=proposal['previous_assertion'] or proposal['previous'],
                          incoming=proposal['incoming'])
            notices.setdefault(key[0], []).append(notice)
        else:
            updates.setdefault(key, proposal)
    for old_key, evidence in notices.items():
        replacements = [p for (old, _), p in updates.items()
                        if old == old_key and p['kind'] == 'correction']
        if replacements and ('d3' in flags or 'd5' in flags):
            for replacement in replacements:
                _extend_context(replacement, evidence, sources)
        else:
            notice = evidence[0]
            _extend_context(notice, evidence, sources)
            updates[(old_key, None)] = notice
    return [*updates.values(), *informational.values()]


def _extend_context(proposal, notices, sources):
    # Context is for inspection only. Never extend the authorized replacement.
    selected = proposal['incoming']
    sid = selected['source_id']
    spans = [selected] + [n['incoming'] for n in notices if n['incoming']['source_id'] == sid]
    start, end = min(s['start'] for s in spans), max(s['end'] for s in spans)
    proposal['incoming'] = dict(source_id=sid, start=start, end=end,
                                quote=sources[sid]['text'][start:end])
