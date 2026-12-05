"""Resolve official comparisons and their original records without model-generated IDs."""
from contextlib import contextmanager
from contextvars import ContextVar
import math
import re
import unicodedata

from team_memory.contracts.official_history import render_history

_semantic = ContextVar('semantic_retrieval', default=False)


@contextmanager
def semantic_retrieval():
    """Enable semantic expansion for requests in the current context only."""
    token = _semantic.set(True)
    try:
        yield
    finally:
        _semantic.reset(token)


_REVIEW = re.compile(r'\b(?:review\w*|approv\w*|reject\w*|vot\w*|ruling|disposition|sign[- ]off|signed off|'
                     r'panel|committee|adjudicat\w*|appeal\w*)\b|검토|심사|심의|승인|반려|기각|처분|표결|재심', re.I)
_USE = re.compile(r'\b(?:operational|production|implementation|implemented|in use|actual use|'
                        r'in practice|adopt\w*|rollout|rolled out)\b|실제 적용|실제 운영|운영에|시행|채택|도입', re.I)
_DECISION = re.compile(r'\b(?:adopt\w*|defer\w*|postpon\w*|implement\w*|operati\w*|'
                       r'production|rollout|ratif\w*|decid\w*|decision|put into use)\b|'
                       r'채택|유보|보류|연기|운영|시행|적용|도입|결정|확정', re.I)


def normalized(text):
    return ' '.join(re.findall(r'\w+', unicodedata.normalize('NFKC', text).casefold()))


def named_subject(question, subject):
    label = normalized(subject or '')
    return bool(label and re.search(r'(?<![a-z0-9])' + re.escape(label) + r'(?![a-z0-9])', question))


def cosine(left, right):
    norm = math.sqrt(sum(x*x for x in left) * sum(y*y for y in right))
    return sum(x*y for x, y in zip(left, right)) / norm if norm else 0.


def best_span(text, question, subject=None):
    """Use overlapping paragraphs of consecutive lines/sentences for long originals."""
    if len(text) <= 1400:
        return (0, len(text))
    terms = set(normalized(question + ' ' + (subject or '')).split())
    offsets = [m.end() for m in re.finditer(r'[.!?。！？]\s+|\n+', text)]
    starts = sorted(set([0] + offsets + list(range(0, len(text), 1000))))
    def relevance(start):
        chunk = normalized(text[start:start+1400])
        return (int(named_subject(chunk, subject)), len(terms.intersection(chunk.split())), -start)
    start = max(starts, key=relevance)
    return start, min(len(text), start+1400)


def _terms(text):
    """Character pairs retain Korean place and topic names across particle changes."""
    words = normalized(text).split()
    terms = {word for word in words if len(word) > 2}
    for word in words:
        for token in re.findall('[가-힣]+', word):
            terms.update(token[i:i+2] for i in range(len(token)-1))
    return terms


def _resolve_pin(question, docs, ranked):
    """Intersect topic and original-record evidence, independently of retrieval rank."""
    if not ranked:
        return None

    pairs = {row[2] for row in ranked}
    subjects = {row[3] for row in ranked if row[4]}
    if not subjects:
        # Same semantic confidence and separation as the upstream topic resolver.
        similarities = {row[3]: row[5] for row in ranked if row[3]}
        if similarities:
            best = max(similarities.values())
            if best >= .45:
                subjects = {s for s, score in similarities.items() if best - score < .08}
    if len(subjects) != 1:
        return None
    subject = next(iter(subjects))
    candidates = {row[2] for row in ranked if row[3] == subject}
    # A named site or source ID must agree with the topic, including when a
    # different site's event is the only one for this topic.
    for field in ('id', 'location'):
        named = {sid for sid, doc in docs.items() if named_subject(question, doc.get(field))}
        if named:
            if field == 'id':
                candidates &= {pair for pair in pairs if named.issubset(pair)}
            else:
                sites = {docs[sid]['location'] for sid in named}
                candidates &= {pair for pair in pairs
                               if sites <= {docs[sid].get('location') for sid in pair}}
    if not candidates:
        return None
    # Require support from both originals. Do not resolve repeated subjects
    # by action, event count, recency or an upstream top-k tie-break.
    terms = _terms(question) - _terms(subject)
    anchors = {sid: terms & _terms(docs[sid]['text']) for pair in pairs for sid in pair}
    support = {pair: set.intersection(*(anchors[sid] for sid in pair)) for pair in pairs}
    shared = set.intersection(*support.values())
    for term in set.union(*support.values()) - shared:
        candidates &= {pair for pair in pairs if term in support[pair]}
    return (next(iter(candidates)), subject) if len(candidates) == 1 else None


def relevant_records(reader, snapshot, query, found, room, trace, *, refocus=False, event_time=False,
                     expand_originals=True):
    intent = None
    if _semantic.get():
        from team_memory.answering.routing import route
        intent = route()
    enabled = _semantic.get() and intent != 'mixed'
    if enabled and (not expand_originals or query.get('conditions') or query.get('as_of')
                    or query.get('time_scope', 'current') != 'current'):
        return None, []
    question = query['text']
    reviewing = bool(_REVIEW.search(question))
    operational = bool(_USE.search(question) or (not reviewing and _DECISION.search(question)))
    if intent is not None and enabled:
        reviewing = intent == 'official'
        operational = intent == 'operation'
    events = snapshot.get('review_events', [])
    if intent in ('fact', 'operation'):
        events = []
    # For a legacy proposal review the existing proposal state is authoritative.
    # The official registry speaks only for explicitly recorded external actions.
    if not room or (not events and not reviewing and not enabled):
        return None, []
    docs = {s['id']:s for s in snapshot['sources']}
    q = normalized(question)
    ranks = {}
    for item in found:
        if item['kind'] == 'source':
            ranks.setdefault(item['source_id'], len(ranks))
    topics = {(tuple(e['source_ids']), e['subject']) for e in events}
    def linkage(pair):
        return sum(1/(1+ranks[sid]) for sid in pair if sid in ranks) / 2
    def order(key):
        pair, subject = key
        return (-int(named_subject(q, subject)), -linkage(pair), pair, subject or '')
    resolve = refocus and (enabled or (reviewing and not operational))
    groups = sorted(topics, key=order)
    if not resolve:
        groups = groups[:32]
    trace_info = dict(candidates=len(groups), review=reviewing, operational=operational)
    vectors = {}
    if groups:
        passages = {sid:docs[sid]['text'][slice(*best_span(docs[sid]['text'],question))]
                    for pair, subject in groups for sid in pair}
        texts = list(dict.fromkeys([sub for pair, sub in groups if sub] + list(passages.values())))
        vector = reader.embed_model.get_query_embedding(question)
        vectors = dict(zip(texts, reader.embed_model.get_text_embedding_batch(texts)))
        ranked = []
        for pair, subject in groups:
            subject_score = cosine(vector, vectors[subject]) if subject else 0.
            source_score = sum(cosine(vector,vectors[passages[sid]]) for sid in pair) / 2
            exact = named_subject(q, subject)
            score = .55*subject_score + .35*source_score + .10*linkage(pair) + float(exact)
            ranked.append((score, order((pair,subject)), pair, subject, exact, subject_score))
        ranked.sort(key=lambda row:(-row[0],row[1]))
    else:
        ranked = []
    chosen = None
    if ranked:
        score, _, pair, subject, exact, semantic = ranked[0]
        margin = score - ranked[1][0] if len(ranked) > 1 else score
        # Similar wording on two topics must not turn uncertain retrieval into a negative claim.
        if subject and (exact or semantic >= .45) and margin >= .08:
            chosen = (pair, subject)
        trace_info.update(top=[dict(pair=r[2], subject=r[3], score=round(r[0],4)) for r in ranked[:3]],
                          margin=round(margin,4))
    if resolve:
        trace_info['initial_selection'] = chosen
        chosen = _resolve_pin(q, docs, ranked)
    scope = dict(snapshot_id=snapshot['id'], source_ids=[], subject=None)
    if event_time or any(event.get('observed_at') for event in events):
        scope['event_time'] = True
    if chosen:
        pair, subject = chosen
        scope.update(source_ids=list(pair),subject=subject)
    history = None
    if (reviewing and not operational) or (enabled and intent is None and chosen and not operational):
        quote = render_history(snapshot,scope)
        # A small complete ledger supports reasoning about paraphrases and about
        # as-yet unreviewed topics. Never present a truncated register as complete.
        bounded = render_history(snapshot, dict(scope, authority=True)) if resolve else quote
        if len(bounded) <= 6000:
            history = dict(id='official-history',kind='official_history',history_scope=scope,state_record=None,
                           source_id=None,start=0,end=len(quote),quote=quote,conditions=[],owner=None,
                           location=None,speaker=None,observed_at=None)
            room -= 1
    additions = []
    if room and chosen:
        pair, subject = chosen
        additions = [sid for sid in pair if sid not in ranks]
    if room and operational and events and not enabled:
        # A value adopted for use requires an original decision. Examine retrieved
        # candidates and, in a small workspace, decisions not returned by hybrid top-k.
        selected = list(docs) if len(docs) <= 64 else list(ranks)
        candidates = {}
        for sid in selected:
            text = docs[sid]['text']
            a,b = best_span(text,question,chosen[1] if chosen else None)
            if _DECISION.search(text[a:b]):
                candidates[sid] = text[a:b]
        if candidates:
            vector = reader.embed_model.get_query_embedding(question)
            embeddings = reader.embed_model.get_text_embedding_batch(list(candidates.values()))
            scores = sorted(((cosine(vector,v), sid) for sid,v in zip(candidates,embeddings)),reverse=True)
            if scores[0][0] >= .40:
                sid = scores[0][1]
                if sid not in ranks:
                    additions.insert(0, sid)
    # A newly linked endpoint with existing proposals requires their full support
    # packet. Only expand such endpoints via the normal proposal closure.
    protected = {p['candidate'][side]['source_id'] for p in snapshot['proposals']
                 if p['candidate']['kind'] != 'coexist' for side in ('previous','incoming')}
    if enabled and room and len(docs) <= 64 and intent != 'official':
        # Compare only pinned, unrepresented originals. Proposal endpoints must
        # enter via normal closure. Reuse passage vectors from topic resolution.
        missing = {}
        for sid in sorted(docs.keys() - ranks.keys() - protected - set(additions)):
            text = docs[sid]['text']
            a, b = best_span(text, question, chosen[1] if chosen else None)
            missing[sid] = text[a:b]
        if missing:
            if not groups:
                vector = reader.embed_model.get_query_embedding(question)
            unseen = list(dict.fromkeys(t for t in missing.values() if t not in vectors))
            if unseen:
                vectors.update(zip(unseen, reader.embed_model.get_text_embedding_batch(unseen)))
            scores = sorted(((-cosine(vector, vectors[t]), sid) for sid, t in missing.items()))
            if intent == 'operation':
                scores.sort(key=lambda item: not _DECISION.search(missing[item[1]]))
            extra = [sid for neg_score, sid in scores if -neg_score >= .40][:1 if intent == "fact" else 2]
            additions = additions + extra if history or intent == "pair" else extra + additions
    additions = [sid for sid in dict.fromkeys(additions) if sid not in protected][:room]
    spans = []
    for sid in additions:
        source = docs[sid]
        a,b = best_span(source['text'],question,chosen[1] if chosen else None)
        spans.append(dict(source_id=sid,start=a,end=b,quote=source['text'][a:b]))
    trace_info.update(scope=scope if history else None, linked_sources=additions)
    trace.record('official_history',trace_info)
    return history, spans


def retry_history(reader, snapshot, query, found, room, history, trace, *, event_time=False):
    """One complete, snapshot-local lookup when the initial search omitted history."""
    from team_memory.answering import scope8
    audit = scope8.audit10().setdefault('retrieval10', {})
    if (history is not None or room < 1 or not snapshot.get('review_events')
            or query.get('conditions') or query.get('as_of')
            or query.get('time_scope', 'current') != 'current' or audit.get('attempted')):
        return history
    audit['attempted'] = True
    try:
        with reader.lock:
            if scope8.enabled(1):
                requested = scope8.ensure_request(reader, query) in ('official', 'both')
            else:
                from team_memory.answering.history10 import needs_history
                requested = needs_history(reader, query)
    except Exception as exc:
        audit['classification_failure'] = type(exc).__name__
        return history
    audit['requested'] = requested
    if not requested:
        return history
    from team_memory.answering.history10 import resolve
    pair, subject = resolve(snapshot, query['text'])
    scope = dict(snapshot_id=snapshot['id'], source_ids=[], subject=None, authority=True)
    if event_time or any(e.get('observed_at') for e in snapshot['review_events']):
        scope['event_time'] = True
    if pair and subject:
        scope.update(source_ids=list(pair), subject=subject)
    quote = render_history(snapshot, scope)
    audit.update(lookup=scope, returned=len(quote)<=6000)
    trace.record('history_retry', dict(audit))
    if not audit['returned']:
        return history
    return dict(id='official-history', kind='official_history', history_scope=scope, state_record=None,
                source_id=None, start=0, end=len(quote), quote=quote, conditions=[], owner=None,
                location=None, speaker=None, observed_at=None)
