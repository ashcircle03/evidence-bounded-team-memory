"""Opt-in evidence policies, evaluated separately on the same retrieved packet."""
from collections import Counter

from team_memory.contracts.official_history import render_history
from team_memory.retrieval.official_history import _DECISION, _REVIEW, _USE, _terms, named_subject, normalized


def _history(item, snapshot, **changes):
    scope = dict(item['history_scope'], **changes)
    text = render_history(snapshot, scope)
    return dict(item, history_scope=scope, quote=text, start=0, end=len(text))


def _authority(snapshot, question, found):
    if any(item['kind'] == 'official_history' for item in found):
        return [_history(item, snapshot, authority=True) if item['kind'] == 'official_history'
                else item for item in found]
    if _USE.search(question) or (_DECISION.search(question) and not _REVIEW.search(question)):
        # An operational decision needs an original. Keep opposing sources and internal
        # state evidence in the packet, even when a signed decision is retrieved.
        return sorted(found, key=lambda item: not (
            item['kind'] == 'source' and _DECISION.search(item['quote'])))
    return found


def _focus(snapshot, question, scores):
    # Require both originals to match the question. A subject shared by many sites
    # cannot decide between pairs. A tied score leaves the complete history intact.
    pairs = {tuple(e['source_ids']) for e in snapshot.get('review_events', [])}
    ranked = sorted(((min(scores.get(s, 0) for s in pair), pair) for pair in pairs), reverse=True)
    if len(ranked) < 2 or not ranked[0][0]:
        return None
    if ranked[0][0] <= 1.25 * ranked[1][0]:
        return None
    pair = list(ranked[0][1])
    subjects = {e['subject'] for e in snapshot['review_events']
                if e['source_ids'] == pair and named_subject(question, e['subject'])}
    return dict(source_ids=pair, subject=next(iter(subjects)) if len(subjects) == 1 else None)


def _rerank(snapshot, question, found, *, narrow=True, preserve=()):
    documents = {}
    for item in found:
        if item['kind'] == 'source':
            words = _terms(' '.join([item['quote'], item.get('speaker') or '', item.get('location') or '']))
            documents.setdefault(item['source_id'], set()).update(words)
    if not documents:
        return found
    frequency = Counter(word for terms in documents.values() for word in terms)
    query_terms = {word for word in _terms(question) if frequency[word] < len(documents)}
    scores = {sid: sum(1 / frequency[word] for word in sorted(query_terms & terms))
              for sid, terms in documents.items()}
    if not any(scores.values()):
        return found
    # Ties retain the upstream dense/sparse order. Cut only the unrelated tail,
    # protecting both endpoints of every included proposal and scoped comparison.
    ordered = sorted(documents, key=scores.get, reverse=True)
    keep = set(ordered[:4]).union(preserve)
    keep.update(sid for sid in ordered if scores[sid] > 0)
    proposal_ids = {e['state_record']['proposal_id'] for e in found if e['kind'] == 'review_state'}
    for proposal in snapshot['proposals']:
        if proposal['id'] in proposal_ids:
            keep.update(proposal['candidate'][side]['source_id'] for side in ('previous', 'incoming'))
    histories = []
    for item in found:
        if item['kind'] != 'official_history':
            continue
        if narrow and not item['history_scope']['source_ids']:
            focus = _focus(snapshot, normalized(question), scores)
            if focus:
                item = _history(item, snapshot, **focus)
        histories.append(item)
        if item['history_scope']['source_ids']:
            keep.update(item['history_scope']['source_ids'])
        else:
            # Retain original IDs to resolve ambiguous registry references.
            for event in snapshot.get('review_events', []):
                keep.update(event['source_ids'])
    sources = [e for e in found if e['kind'] == 'source' and e['source_id'] in keep]
    states = [e for e in found if e['kind'] == 'review_state']
    return histories + sorted(sources, key=lambda e: scores[e['source_id']], reverse=True) + states


def apply_policy(profile, snapshot, query, found, reader, trace, *, preserve=()):
    if profile == 'authority':
        result = _authority(snapshot, query['text'], found)
    elif profile == 'rerank':
        result = _rerank(snapshot, query['text'], found, preserve=preserve)
    elif profile in ('combined', 'refocus'):
        # Refocus already resolved the full pin before linking originals. A
        # second pass on just the returned excerpts could undo an ambiguous lookup.
        ranked = _rerank(snapshot, query['text'], found, narrow=profile == 'combined', preserve=preserve)
        result = _authority(snapshot, query['text'], ranked)
    else:
        raise ValueError(f'Unknown evidence policy: {profile}')
    trace.record('evidence_policy', dict(profile=profile, before=[e['id'] for e in found],
                                        after=[e['id'] for e in result],
                                        scopes=[e['history_scope'] for e in result if e['kind']=='official_history']))
    return result
