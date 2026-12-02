"""An internally inconsistent duration can have two readings of one cited sentence."""
from team_memory.answering.year_duration import compare_years, render_year_claims


def year_answer(bundle):
    query = bundle['query']
    if bundle.get('coverage') != 'hits' or query.get('conditions') or query.get('time_scope') == 'historical':
        return None
    sources = [(n, e) for n, e in enumerate(bundle['evidence'], 1) if e['kind'] == 'source']
    if not sources or any(e.get('conditions') for _, e in sources):
        return None
    comparison = compare_years(query['text'], [e['quote'] for _, e in sources])
    if comparison is None or comparison['explicit_result'] == comparison['elapsed_result']:
        return None
    number, source = sources[comparison['source_index']]
    group = None
    state = None
    proposals = bundle['snapshot'].get('proposals', [])
    if proposals:
        # Only decorate an existing unresolved conflict when both scoped sides
        # contain the very assertion being checked. Other review states belong
        # to the ordinary approval-aware path.
        if len(proposals) != 1:
            return None
        proposal = proposals[0]
        candidate = proposal['candidate']
        if candidate['kind'] != 'conflict' or proposal['id'] not in bundle['unresolved_proposal_ids']:
            return None
        spans = [candidate.get(side + '_assertion') or candidate[side] for side in ('previous', 'incoming')]
        if not any(source['source_id'] == span['source_id'] and
                   span['start'] <= source['start'] + comparison['excerpt_start'] and
                   source['start'] + comparison['excerpt_end'] <= span['end'] for span in spans):
            return None
        for span in spans:
            match = compare_years(query['text'], [span['quote']])
            if not match or any(match[key] != comparison[key] for key in ('stated','start','end','era')):
                return None
        group = proposal['id']
        state = next(((n,e) for n,e in enumerate(bundle['evidence'],1)
                      if e['kind']=='review_state' and e['state_record']['proposal_id']==group),None)
        if not state:
            return None

    claims = []
    pieces = []
    def append(text, kind, eid, alternative_group):
        start = sum(map(len, pieces))
        piece = (' ' if pieces else '') + text
        pieces.append(piece)
        claims.append(dict(id=f'c{len(claims)+1}',text=piece,kind=kind,evidence_ids=[eid],conditions=[],
                           alternative_group=alternative_group,answer_span=dict(start=start,end=start+len(piece))))
    reported, derived = render_year_claims(query['text'],comparison)
    append(f'{reported} [{number}]','reported_fact',source['id'],group)
    append(f'{derived} [{number}]','inference',source['id'],group)
    if state:
        n,e=state
        status=proposal['status']
        korean=any('가'<=c<='힣' for c in query['text'])
        label=f'관련 검토 상태는 {status}입니다.' if korean else f'The related review is recorded as {status}.'
        append(f'{label} [{n}]','state',e['id'],None)
    return dict(snapshot_id=bundle['snapshot']['id'],outcome='conflict',claims=claims,
                original_text=''.join(pieces),unattributed=[],reason=None)
