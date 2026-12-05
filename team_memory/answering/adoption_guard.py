"""Require a decision witness when a generated answer asserts a value was adopted."""
import re

from team_memory.answering.history import (
    _ADOPTION, _REVIEW_DETAIL, _adoption, _answer, _context, _same_scope,
    _source_witness, _terms,
)
from team_memory.contracts.validation import render_state


_NEGATIVE = re.compile(r'\b(?:undecided|no (?:formal |single )?(?:adopted value|decision)|'
                       r'do(?:es)? not (?:provide|indicate|formally adopt))\b|'
                       r'확정되지|채택되지|결정되지|결정이 없|미확정', re.I)
_POSITIVE = re.compile(r'\b(?:adopt\w*|ratif\w*|selected|settled on)\b|확정|채택', re.I)
_CITATION = re.compile(r'\[\d+\]')
# A decision document may omit the project name and specify an operational attribute.
# Bind it to that project's attributed records through the snapshot's actual links.
_KO_DECISION = re.compile(
    r'(?:위원회|이사회|팀)(?:는|가|은|이) (?:(?:원문|기록|문서)(?: 두 건)?(?:을|를) (?:보존하고|유지하고) )?'
    r'(?:업무에 적용할|운영에 사용할|운영에 적용할) (?P<attribute>[가-힣 ]+?)(?:을|를) '
    r'(?P<value>\d+(?:\.\d+)?(?:개|명|건|원|회)?)(?:로|으로) '
    r'(?:명시적으로 |공식적으로 )?(?:채택했다|채택하였다)[.!]?')
_RESERVATION = re.compile(r'조건|경우|잠정|취소|철회|번복|대신|예정|않|아니|무효|가정|\b(?:withdrawn|revoked|rescinded|superseded)\b', re.I)


def conflict_support(bundle, target):
    """Return the state's witnesses only for a unique conflict with two source spans."""
    snapshot = bundle['snapshot']
    documents = {s['id']: s for s in snapshot['sources']}
    matches = []
    for proposal in snapshot['proposals']:
        candidate = proposal['candidate']
        if candidate['kind'] != 'conflict' or proposal['effect'] != 'none':
            continue
        sides = [_context(candidate[k], documents[candidate[k]['source_id']]) for k in ('previous','incoming')]
        if all(target <= _terms(s['quote'], document=True) and _same_scope(s['quote'], target) for s in sides):
            matches.append((proposal, sides))
    if len(matches) != 1:
        return []
    proposal, sides = matches[0]
    evidence = bundle['evidence']
    sources = [_source_witness(s, evidence) for s in sides]
    state = next((e for e in evidence if e['kind']=='review_state' and
                  e['state_record']['proposal_id']==proposal['id'] and
                  e['quote']==render_state(proposal, snapshot['id'])), None)
    if not state or not all(sources):
        return []
    return list(dict.fromkeys([state['id'], *(s['id'] for s in sources)]))


def _linked_decision(bundle, target):
    snapshot = bundle['snapshot']
    documents = {s['id']: s for s in snapshot['sources']}
    decisions = []
    for doc in documents.values():
        text = doc['text'].strip()
        match = _KO_DECISION.fullmatch(text)
        if not match:
            continue
        attribute = match['attribute'].strip()
        # Any other scope mentioning this attribute makes an anonymous decision ambiguous.
        peers = set()
        for other in documents.values():
            if other['id'] == doc['id']:
                continue
            for sentence in re.split(r'[.!?\n]', other['text']):
                if attribute in sentence:
                    if not target <= _terms(sentence, document=True) or not _same_scope(sentence, target):
                        return None
                    peers.add(other['id'])
        linked = set()
        for p in snapshot['proposals']:
            c = p['candidate']
            for a,b in [('previous','incoming'),('incoming','previous')]:
                if (c[a]['source_id']==doc['id'] and attribute in c[a]['quote']
                        and c[b]['source_id'] in peers and attribute in c[b]['quote']):
                    linked.add(c[b]['source_id'])
        if len(linked) >= 2:
            decisions.append((doc, match['value']))
    if len(decisions) != 1 or any(_RESERVATION.search(s['text']) for s in documents.values()):
        return None
    doc,value = decisions[0]
    refs = {e['id'] for e in bundle['evidence'] if e['kind']=='source' and e['source_id']==doc['id']
            and e['quote'].strip()==doc['text'].strip()}
    return value, refs


def guard_adoption(bundle, answer):
    query = bundle['query']
    question = query['text']
    target = _terms(question)
    if (not answer or answer['outcome'] in ('abstained','needs_clarification') or
            not _ADOPTION.search(question) or not target or _REVIEW_DETAIL.search(question) or
            query.get('conditions') or query.get('time_scope','current') != 'current'):
        return answer
    claims = answer['claims']
    def clauses(text):
        return re.split(r'[!?;\n]|(?<!\d)\.|\.(?!\d)|\b(?:but|however|and the team)\b|하지만|그러나', _CITATION.sub('',text), flags=re.I)
    segments = [(s, c['evidence_ids']) for c in claims for s in clauses(c['text']) if s.strip()]
    segments.extend((s, []) for u in answer.get('unattributed',[]) for s in clauses(u['text']) if s.strip())
    has_negative = any(_NEGATIVE.search(s) for s,_ in segments)
    assertions = [(s, refs) for s, refs in segments if not _NEGATIVE.search(s)
                  and (_POSITIVE.search(s) or not has_negative)]
    if not assertions:
        return answer
    direct = _adoption(bundle, target)
    if direct:
        witness = direct['claims'][0]['evidence_ids'][0]
        quote = _CITATION.sub('',direct['claims'][0]['text']).strip()
        if all(witness in refs and s.strip().rstrip('.') == quote.rstrip('.') for s,refs in assertions):
            return answer
    linked = _linked_decision(bundle, target)
    if linked:
        value, witnesses = linked
        statement = re.compile(
            r'(?:(?P<entity>[가-힣\w -]+?)(?:에서|의) )?(?:업무에 적용하기로 확정한|공식적으로 채택한|채택한) '
            rf'값은 {re.escape(value)}(?:이다|입니다)')
        def supported(s, refs):
            match = statement.fullmatch(s.strip())
            return bool(match and witnesses.intersection(refs) and
                        (not match['entity'] or _terms(match['entity']) == target))
        if all(supported(s,refs) for s,refs in assertions):
            return answer
    ko = bool(re.search('[가-힣]', question))
    reason = ('인용된 근거에서 해당 값을 채택한 결정을 확인할 수 없습니다.' if ko else
              'I cannot verify the adoption of a value from the cited evidence.')
    refs = conflict_support(bundle, target)
    statements = []
    if refs:
        text = ('이 충돌에 대한 검토는 어느 쪽의 값도 채택하지 않습니다.' if ko else
                'The review of these two conflicting records does not select either reported value.')
        statements.append(('state', text, refs))
    result = _answer(bundle, statements)
    result.update(outcome='abstained', reason=reason)
    return result
