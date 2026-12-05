"""Answering steps on a fixed evidence bundle. Moved verbatim from the port
(adapters/answering.py) so the port only routes, persists and reports.

  evidence_problem    the bundle must carry the paired source and review state
                      of every selected reviewed assertion (mechanical check)
  use_scoped          several condition scopes -> conditional structured answer
  run_strategies      generation, then the optional strategies the reader enables
                      (ConflictScore review, AQA repair, citation repair)
  claims_from_result  sentence-local citation ownership, uncited text kept apart,
                      conflict only when both sides are cited separately; an
                      answer stating one side of an unresolved conflict
                      (evidence inside its assertion span) is flagged
No step retrieves, approves or adds evidence.
"""
import re
from contextlib import contextmanager
from contextvars import ContextVar

from nltk.tokenize import PunktTokenizer

from team_memory.answering.fallback import preserve_answer
from team_memory.answering.generation import ReferenceQA, citation_numbers
from team_memory.answering.strategies.attribution import AttributedQA, CitedSourceQA, ConflictCheckedQA, repair_omitted_answer, attach_citations


def _issue(code, message, item_id=None):
    # Same shape as adapters.base.issue; answering does not import the adapters.
    return dict(code=code, message=message, retryable=False, item_id=item_id)


def evidence_problem(bundle):
    """(reason, error) when a selected reviewed assertion lacks its pair or state, else None.

    A caller can replace the retrieval port, but cannot silently omit the
    state or opposing record for a selected, reviewed assertion.
    """
    source_ids={e['source_id'] for e in bundle['evidence'] if e['kind']=='source'}
    state_ids={e['state_record']['proposal_id'] for e in bundle['evidence'] if e['kind']=='review_state'}
    texts={s['id']:s['text'] for s in bundle['snapshot']['sources']}
    def covered(span):
        cursor=span['start']
        for e in sorted((e for e in bundle['evidence'] if e['kind']=='source' and e['source_id']==span['source_id']),key=lambda e:e['start']):
            if e['end']<=cursor or e['start']>=span['end']:continue
            if e['start']>cursor and texts[span['source_id']][cursor:e['start']].strip():return False
            cursor=max(cursor,min(span['end'],e['end']))
        return not texts[span['source_id']][cursor:span['end']].strip()
    for proposal in bundle['snapshot']['proposals']:
        c=proposal['candidate']
        if c['kind']=='coexist':continue
        spans=[c.get(side+'_assertion') or c[side] for side in ('previous','incoming')]
        touched=any(e['kind']=='source' and e['source_id']==s['source_id'] and
                    max(e['start'],s['start'])<min(e['end'],s['end'])
                    for e in bundle['evidence'] for s in spans)
        if touched and (proposal['id'] not in state_ids or any(s['source_id'] not in source_ids for s in spans)):
            return ('A selected reviewed assertion is missing its paired source or review state.',
                    _issue('EVIDENCE_INVALID','Incomplete review evidence',proposal['id']))
        if proposal['id'] in state_ids and not all(covered(c[side]) for side in ('previous','incoming')):
            return ('Review context quotes extend outside the supplied evidence.',
                    _issue('EVIDENCE_INVALID','Review context cannot introduce hidden source text',proposal['id']))
    return None


def use_scoped(reader, bundle, views, review):
    """Corrections and unresolved relations retain the dedicated state path."""
    scopes = {frozenset(e['conditions']) for e in views if e['kind']=='source' and e['conditions']}
    review_only = all(r['kind']=='reconsider' for r in (review or {}).get('relations', []))
    return len(scopes)>1 and review_only and not bundle['unresolved_proposal_ids'] and hasattr(reader, 'generate_scoped')


def run_strategies(reader, question, witnesses, review):
    """Generation, then each strategy the reader class enables (unchanged order).

    A plain ReferenceQA enables none (S0 in the evaluation plan): its draft is
    returned without the citation repair. CitedSourceQA adds citation repair,
    AttributedQA adds review and AQA repair before it. Readers that are not
    ReferenceQA keep the previous behaviour (citation repair always applied).
    """
    result=reader.generate_evidence(question,witnesses,review)
    if isinstance(reader,ReferenceQA) and not isinstance(reader,(CitedSourceQA,ConflictCheckedQA)):
        return result
    if isinstance(reader,ConflictCheckedQA):
        result=preserve_answer(result,'document_review',lambda:reader._review(question,result))
    if isinstance(reader,AttributedQA):
        result=repair_omitted_answer(question,result,reader.llm,context=review)
    return attach_citations(reader,question,result)


def one_side_stated(proposal, evidence, claims):
    """True when a claim cites evidence lying inside one conflicting assertion.

    Only assertion-level proposals are checked: a passage that merely overlaps
    a side may be cited for an unrelated fact in the same passage.
    """
    candidate = proposal['candidate']
    spans = [candidate.get(side + '_assertion') for side in ('previous', 'incoming')]
    if not all(spans):
        return False
    inside = {e['id'] for e in evidence for s in spans if e['kind'] == 'source'
              and e['source_id'] == s['source_id'] and s['start'] <= e['start'] and e['end'] <= s['end']}
    return any(inside.intersection(c['evidence_ids']) for c in claims)


def attach_review_states(claims, bundle):
    """A claim citing a record under review also cites that review's state, when the packet has it.

    Models tend to cite the reviewed record and not the separate state source. The
    state witness is already in the received packet; nothing outside it is added.
    The claim kind stays as the model's own citations made it.
    """
    evidence=bundle['evidence']
    state_of={e['state_record']['proposal_id']:e['id'] for e in evidence if e['kind']=='review_state'}
    for proposal in bundle['snapshot']['proposals']:
        sid=state_of.get(proposal['id'])
        if sid is None or proposal['candidate']['kind']=='coexist':
            continue
        sides=[proposal['candidate'][side] for side in ('previous','incoming')]
        reviewed={e['id'] for e in evidence if e['kind']=='source' and any(
            e['source_id']==s['source_id'] and max(e['start'],s['start'])<min(e['end'],s['end']) for s in sides)}
        for c in claims:
            if sid not in c['evidence_ids'] and reviewed.intersection(c['evidence_ids']):
                c['evidence_ids']=c['evidence_ids']+[sid]


def claim_scopes(claims, views):
    """Distinct non-empty record conditions shared by each claim's cited sources."""
    conditions={}
    for v in views:
        if v['kind']=='source':
            conditions.setdefault(v.get('evidence_id', v['id']),set()).update(v['conditions'])
    scopes=set()
    for c in claims:
        cited=[conditions[eid] for eid in c['evidence_ids'] if eid in conditions]
        shared=frozenset(set.intersection(*cited)) if cited else frozenset()
        if shared:
            scopes.add(shared)
    return scopes


def reviewed_abstention(raw, result, spans):
    """Only promote a whole-answer refusal corroborated by the draft's own reviews."""
    judgments = result.get('document_judgments', [])
    if (len(spans) != 1 or not judgments or result.get('status') == 'partial'
            or result.get('aqa_candidate_accepted') or raw != result.get('draft_raw')
            or any(j['label'] != 'IRRELEVANT' for j in judgments)):
        return False
    text = re.sub(r'\[\d+\]', '', raw).strip().rstrip('.!?').strip()
    return bool(re.search(
        r'(?:명시되어 있지 않|명시되지 않|언급되지 않|확인할 수 없)습니다$'
        r'|^the (?:provided |available )?(?:sources|records|documents|evidence) '
        r'(?:do not|does not) (?:specify|state|answer|provide|indicate) [^;]+$',
        text, re.IGNORECASE))


def cited_clause_spans(raw, spans):
    """Split semicolon-separated alternatives only when each has its own citation."""
    for start, end in spans:
        cuts = [start + match.end() for match in re.finditer(r'(?<=\])[;；]\s*', raw[start:end])]
        boundaries = [start, *cuts, end]
        parts = list(zip(boundaries, boundaries[1:]))
        if cuts and all(citation_numbers(raw[a:b]) for a, b in parts):
            yield from parts
        else:
            yield start, end


def attribution_offsets(raw, operations):
    # Attribution inserts prefixes at offsets in the pre-attribution text.
    # Keep them as public citations, but do not treat them as a model's stance.
    inserted = {}
    shift = 0
    for op in sorted(operations, key=lambda op: op['start']):
        prefix = f"[{op['number']}] "
        offset = op['start'] + shift
        if raw.startswith(prefix, offset):
            inserted[offset] = len(prefix)
        shift += len(prefix)
    return inserted


def explicit_alternatives(first, second):
    """Fast paths for distinct measurements or opposite explicit answer polarities.

    Ambiguous prose is handled by the bounded source-specific review. Different
    phrasing alone is never sufficient to certify two opposing answers.
    """
    def values(claim):
        text = re.sub(r'\[[\d,;\s]+\]|\bSource \d+\b', '', claim['text'], flags=re.I).lower()
        measures = set(re.findall(r'\b(\d+(?:\.\d+)?)\s*(days?|years?|ft|inches|in|km|ms|%)(?!\w)', text))
        positive = bool(re.search(r'\byes\b|\bmore than\b', text))
        negative = bool(re.search(r'\bno\b|\bfewer than\b|\bless than\b', text))
        # Match the same predicate with opposite polarity (e.g. "was enabled"
        # and "was not enabled"), rather than treating any negation as a side.
        verbs = re.findall(r'\b(?:am|is|are|was|were|has|have|had|can|could|did|does|do) (not )?(\w+)', text)
        return measures, positive, negative, {(bool(neg), verb) for neg, verb in verbs}
    left, yes_a, no_a, verbs_a = values(first)
    right, yes_b, no_b, verbs_b = values(second)
    if any((not neg, verb) in verbs_b for neg, verb in verbs_a):
        return True
    if yes_a or no_a or yes_b or no_b:
        return (yes_a and not no_a and no_b and not yes_b or
                no_a and not yes_a and yes_b and not no_b)
    return any(unit == other and n != m for n, unit in left - right for m, other in right - left)


def claims_from_result(answer, bundle, witnesses, views, result, errors, *, strict_conflicts=False):
    """Fill answer claims from the generated text; returns (answer, errors).

    Existing repairs may add a state witness. It must already be in the
    received packet; the answering port cannot add hidden evidence.
    """
    evidence=bundle['evidence'];claims=[];unattributed=[]
    by_id = {e['id']: e for e in evidence}
    raw=result['raw']
    spans=list(PunktTokenizer('english').span_tokenize(raw))
    if reviewed_abstention(raw, result, spans):
        answer.update(outcome='abstained', claims=[], reason=raw.strip(), original_text=raw,
                      unattributed=[dict(start=0, end=len(raw), text=raw)])
        return answer, errors
    if any(p['id'] in bundle['unresolved_proposal_ids'] and p['candidate']['kind'] == 'conflict'
           for p in bundle['snapshot']['proposals']):
        spans = list(cited_clause_spans(raw, spans))
    inserted = attribution_offsets(raw, result.get('posthoc_citations', [])) if strict_conflicts else {}
    direct_evidence = {}
    for index,(start,end) in enumerate(spans):
        # Preserve whitespace and original answer bytes across claim units.
        stop=spans[index+1][0] if index+1<len(spans) else len(raw)
        text=raw[0 if index==0 else start:stop]
        numbers=set(citation_numbers(text))
        direct_text = text
        origin = 0 if index == 0 else start
        for pos, length in reversed(inserted.items()):
            if origin <= pos < stop:
                relative = pos - origin
                direct_text = direct_text[:relative] + direct_text[relative + length:]
        direct_numbers = set(citation_numbers(direct_text))
        direct = set()
        owned=[]
        for number in sorted(numbers):
            if not 1<=number<=len(result['citation_sources']):continue
            w=result['citation_sources'][number-1]
            for ei,original in enumerate(witnesses):
                if all(w.get(k)==original.get(k) for k in ('source_id','start','end','quote')):
                    owned.append(evidence[ei]['id'])
                    if number in direct_numbers:
                        direct.add(evidence[ei]['id'])
                    break
        owned=list(dict.fromkeys(owned))
        cid=f'c{index+1}'
        direct_evidence[cid] = direct
        if not owned:
            unattributed.append(dict(start=0 if index==0 else start,end=stop,text=text))
            errors.append(_issue('UNSUPPORTED_CLAIM','Sentence has no citation in the supplied packet',cid));continue
        kind='state' if any(e['kind'] in ('review_state', 'official_history') and e['id'] in owned for e in evidence) else 'reported_fact'
        # Retain requested scope only when every cited source carries it.
        sources = [by_id[eid] for eid in owned if by_id[eid]['kind'] == 'source']
        conditions = [scope for scope in bundle['query']['conditions']
                      if sources and all(scope in v['conditions'] for src in sources for v in views
                                      if v.get('evidence_id', v['id']) == src['id'])]
        claims.append(dict(id=cid,text=text,kind=kind,evidence_ids=owned,conditions=conditions,alternative_group=None,
                           answer_span=dict(start=0 if index==0 else start,end=stop)))
    if claims:
        answer.update(claims=claims,outcome='answered',reason=None)
        # Only mark a conflict when two separately cited answer units exist.
        for proposal in bundle['snapshot']['proposals']:
            if proposal['id'] not in bundle['unresolved_proposal_ids'] or proposal['candidate']['kind']!='conflict':continue
            sides=[]
            for side in ('previous','incoming'):
                span = proposal['candidate'].get(side + '_assertion') or proposal['candidate'][side]
                eids = {e['id'] for e in evidence if e['kind'] == 'source'
                        and e['source_id'] == span['source_id']
                        and max(e['start'], span['start']) < min(e['end'], span['end'])}
                sides.append(eids)
            # A claim that cites both sides cannot independently represent either.
            if strict_conflicts:
                alternatives = [
                    [c for c in claims if direct_evidence[c['id']] & side
                     and not direct_evidence[c['id']] & other]
                    for side, other in (sides, sides[::-1])
                ]
            else:
                alternatives = [[c for c in claims if side.intersection(c['evidence_ids'])] for side in sides]
            pairs = [(a, b) for a in alternatives[0] for b in alternatives[1]
                     if a['id'] != b['id'] and a['evidence_ids'] != b['evidence_ids']
                     and (not strict_conflicts or explicit_alternatives(a, b))]
            if pairs:
                for left, right in pairs:
                    left['alternative_group'] = right['alternative_group'] = proposal['id']
                answer['outcome'] = 'conflict'
            elif (one_side_stated(proposal, evidence, claims) or
                  strict_conflicts and any(side.intersection(c['evidence_ids']) for side in sides for c in claims)):
                errors.append(_issue('UNSUPPORTED_CLAIM','Answer does not cite both sides of an unresolved conflict separately',proposal['id']))
        attach_review_states(claims, bundle)
        if answer['outcome']=='answered' and len(claim_scopes(claims, views))>=2:
            answer['outcome']='conditional'
    if result.get('status')=='partial' or result.get('aqa_candidate_accepted'):
        errors.append(_issue('UNSUPPORTED_CLAIM','Legacy reader reports incomplete or unverified attribution'))
    if not claims:answer['reason']='No answer sentence has valid citations in the supplied packet.'
    if raw and not spans:unattributed=[dict(start=0,end=len(raw),text=raw)]
    answer.update(original_text=raw,unattributed=unattributed)
    if result.get('aqa_candidate_accepted'):
        previous=[]
        for a in result.get('aqa_prior_answers',[]):
            for w in a['evidence']:
                previous.extend(evidence[i]['id'] for i,original in enumerate(witnesses)
                    if all(w.get(k)==original.get(k) for k in ('source_id','start','end','quote')))
        answer['unverified_revision']=dict(original_text=result['pre_aqa_raw'],candidate_text=raw,
            original_evidence_ids=list(dict.fromkeys(previous)),acceptance_basis='source_id_coverage_only')
    return answer,errors


_validation = ContextVar('answer_final_validation', default=False)


@contextmanager
def final_validation():
    token = _validation.set(True)
    try:
        yield
    finally:
        _validation.reset(token)


_strict = ContextVar('strict_answer_validation', default=False)


@contextmanager
def strict_validation():
    with final_validation():
        token = _strict.set(True)
        try:
            yield
        finally:
            _strict.reset(token)


_j7 = ContextVar('j7_validation', default=False)


@contextmanager
def j7_validation():
    with strict_validation():
        token = _j7.set(True)
        try:
            yield
        finally:
            _j7.reset(token)


def retry_incomplete(exc):
    if _j7.get():
        from pydantic import ValidationError
        return isinstance(exc, ValidationError) and all(
            error['type'] in ('missing', 'json_invalid') for error in exc.errors())
    return isinstance(exc, (ValueError, KeyError))


def validation_enabled():
    return _validation.get()


def validate_returned(reader, bundle, answer, errors, result):
    """Only reconsider attribution issues tied to a superseded or partial draft."""
    if not validation_enabled() or not errors or result.get('stage_failures') or answer.get('unverified_revision'):
        return errors
    if answer.get('outcome') not in ('answered', 'conditional') or answer.get('unattributed') or not answer.get('claims'):
        return errors
    legacy = _issue('UNSUPPORTED_CLAIM', 'Legacy reader reports incomplete or unverified attribution')
    uncited = [_issue('UNSUPPORTED_CLAIM', 'Sentence has no citation in the supplied packet', e.get('item_id'))
               for e in errors if e.get('item_id') and answer['original_text'] != result.get('raw')]
    if any(e != legacy and e not in uncited for e in errors):
        return errors
    from team_memory.answering.applicability import verify_final_claims
    if verify_final_claims(reader, bundle, answer, result, strict=_strict.get(), isolated=_j7.get()):
        result['resolved_attribution'] = errors
        return []
    return errors
