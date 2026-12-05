"""Answer narrow history lookups whose target and witnesses are present in the pinned bundle."""
import re
from team_memory.contracts.validation import render_state


# Intent terms carry no identity. Remaining query terms must all identify the target.
_STOP = set("""a an the of at for in on with by to from and or now has have had is are was
were been already what which how did does do any yet two both their its these those
each give gives show say says value values records record report reports reporting
proposal proposals dispute disputes discrepancy discrepancies conflict conflicts conflicting disagreement dispute
disagree differ difference differences regarding about between for motion resolution review reviewed status vote voted decision action taken accepted declined denied approved
rejected approve reject pending formally formal adopted adopt operational use
leave leaves it undecided if no selected which team's team
불일치 충돌 상충 제안 간 사이 심의 기각 보류 간의 이미 대기 결국 최종 두 양쪽 각 각각 어느 어떤 무엇 얼마 얼마인가 어떤가 현재 이미 아직 서로 그 이 대한 대해
차이 차이에 대해서 관해 여부 어긋나나 어긋나는지 검토 검토에서 검토를 검토의 검토상태 상태 상태인가 조치 조치가
내려졌나 내려졌는지 있었나 있었는지 승인 승인이나 승인됐나 승인되었나 반려 반려가
반려됐나 반려되었나 채택 채택한 확정한 결정 결정이 없으면 그렇게 밝혀줘 업무 업무에
적용하기로 얼마인가 값 값으로 값은 기록 기록이 기록의 기록에 기록에서""".split())
_PARTICLE = re.compile(r'(?:에서의|에서|으로|에게|에는|에도|의|은|는|이|가|을|를|에|와|과)$')
_APPROVAL = re.compile(r'\b(?:approv\w*|reject\w*|declined|denied|accepted|vote\w*|review(?:ed)?|status)\b|승인|반려|검토|표결|기각|심의',re.I)
_RECORD = re.compile(r'\b(?:records?|reports?|proposals?|disputes?|conflicts?|discrepanc\w*|disagreements?)\b|기록|보고|제안|충돌|불일치',re.I)
_DISAGREE = re.compile(r'\b(?:disagree\w*|differ\w*|conflict\w*|discrepanc\w*)\b|충돌|어긋|상충|불일치',re.I)
_PAIR = re.compile(r'\b(?:which (?:two )?(?:records|reports)|what (?:did|does) each|according to each)\b|어느 두 기록|각(?:각)? 기록|두 기록.{0,30}각각',re.I)
_ADOPTION = re.compile(r'\b(?:adopt(?:s|ed|ion)?|ratif(?:ied|ication))\b|채택|업무에 적용.{0,12}확정',re.I)
_REVIEW_DETAIL = re.compile(r'\b(?:who|when|why|how many|how long|before|yesterday|last week)\b|누가|언제|왜|몇 건|며칠|어제|지난',re.I)


def _terms(text, *, document=False):
    words=set()
    for word in re.findall(r"[\w]+",text.casefold()):
        if word in _STOP or re.fullmatch(r'(승인|반려|기각)(됐|되었|했)(나|는지|나요|습니까|어)',word):
            continue
        if re.fullmatch('[가-힣]+',word) and len(word)>2:
            if document:
                words.add(word)
            word=_PARTICLE.sub('',word)
        if word not in _STOP:
            words.add(word)
    return words


def _context(side,source):
    # Extractors may select the predicate/value and omit its subject. Use only
    # the enclosing sentence, so a name elsewhere in a document cannot bind it.
    text=source['text']
    for m in re.finditer(r'[^.!?\n]+[.!?]?',text):
        if m.start()<=side['start'] and m.end()>=side['end']:
            return dict(source_id=side['source_id'],start=m.start(),end=m.end(),quote=m.group())
    return side


def _same_scope(text,target):
    # Mentioning an organization in a subordinate unit's record does not bind
    # that record to an unqualified question about the organization itself.
    qualifiers=re.findall(r'\b(?:annex|subsidiary|branch|affiliate|subdivision)\b|별관|부속|분원|지사', text.casefold())
    return all(any(q in term for term in target) for q in qualifiers)


def _source_witness(side, evidence):
    return next((e for e in evidence if e['kind']=='source' and e['source_id']==side['source_id']
                 and e['start']<=side['start'] and e['end']>=side['end']),None)


def _answer(bundle, statements):
    numbers={e['id']:n for n,e in enumerate(bundle['evidence'],1)}
    claims=[]
    offset=0
    for kind,text,refs in statements:
        text=(' ' if claims else '')+text+' '+''.join(f'[{numbers[e]}]' for e in refs)
        claims.append(dict(id=f'c{len(claims)+1}',text=text,kind=kind,evidence_ids=refs,
                           conditions=[],alternative_group=None,answer_span=dict(start=offset,end=offset+len(text))))
        offset+=len(text)
    return dict(snapshot_id=bundle['snapshot']['id'],outcome='answered',claims=claims,reason=None,
                original_text=''.join(c['text'] for c in claims),unattributed=[])


def _adoption(bundle, target):
    """Only an explicit, unqualified adoption in an original record can supply a value."""
    # Accept one direct decision statement. Negative, conditional, reported and prospective
    # decisions fall through to the normal reader. Never expand a review into an adoption.
    # Match the adopted object itself. Numeric values may stand alone. A named
    # value needs both a literal and an explicit value label to distinguish it
    # from a named proposal, procedure, or investigation.
    number = r'[+-]?\d+(?:,\d{3})*(?:\.\d+)?%?'
    named = r'(?:"[^"\n]+"|“[^”\n]+”)'
    en_value = rf'(?:{number}|(?:the )?value {named})'
    direct_en = re.compile(
        rf'(?:the )?(?:committee|board|council|team) (?:explicitly |formally )?'
        rf'(?:adopts|adopted|ratified) {en_value}'
        r'(?: as (?:the )?(?P<attribute>[\w -]+?))? for (?P<entity>[\w -]+)[.!]?', re.I)
    direct_ko = re.compile(
        rf'(?:위원회|이사회|팀)(?:는|가|은|이) (?P<entity>[\w -]+?)의 '
        rf'(?P<attribute>[\w -]*값)으로 (?:{number}|{named})(?:을|를) (?:채택했다|채택하였다)[.!]?')
    unsafe=re.compile(r'\b(?:if|unless|subject to|provisionally|temporarily|not|never|unknown|undecided|unresolved|pending|may|could|would|revoke\w*|revers\w*)\b|'
                      r'조건|가정|잠정|임시|않|미정|철회|취소|경우|때만',re.I)
    matches={}
    for source in bundle['snapshot']['sources']:
        if not target<=_terms(source['text'],document=True):
            continue
        if re.search(r'\b(?:supersed\w*|revok\w*|rescind\w*|withdr\w*|revers\w*)\b|철회|번복|취소',source['text'],re.I):
            return None
        for match in re.finditer(r'[^.!?\n]+[.!?]?',source['text']):
            sentence=match.group().strip()
            if not _ADOPTION.search(sentence) or not target<=_terms(sentence,document=True):
                continue
            if not _same_scope(sentence,target):
                continue
            decision = direct_en.fullmatch(sentence) or direct_ko.fullmatch(sentence)
            if not decision or unsafe.search(source['text']):
                return None
            scope = ' '.join((decision['entity'], decision['attribute'] or ''))
            if not _terms(decision['entity']) <= target or not target <= _terms(scope, document=True):
                return None
            matches[source['id'],sentence]=_source_witness(dict(source_id=source['id'],start=match.start(),end=match.end()),bundle['evidence'])
    if len(matches)==1:
        ((_,sentence),witness),=matches.items()
        if witness:
            return _answer(bundle,[('reported_fact',sentence,[witness['id']])])
    return None


def answer_from_history(bundle):
    """Return a citable answer or None to let the configured reader handle the question."""
    query=bundle['query']
    if query.get('time_scope','current')!='current' or query.get('conditions') or bundle.get('coverage')=='incomplete':
        return None
    question=query['text']
    target=_terms(question)
    if not target or _REVIEW_DETAIL.search(question):
        return None
    if _ADOPTION.search(question):
        return _adoption(bundle,target)
    status_query=bool(_APPROVAL.search(question) and _RECORD.search(question))
    pair_query=bool(_PAIR.search(question) and _DISAGREE.search(question))
    if status_query==pair_query:
        return None
    snapshot=bundle['snapshot']
    docs={s['id']:s for s in snapshot['sources']}
    matches=[]
    for p in snapshot['proposals']:
        candidate=p['candidate']
        if candidate['kind']=='coexist' or pair_query and candidate['kind']!='conflict':
            continue
        sides=[_context(candidate[k],docs[candidate[k]['source_id']]) for k in ('previous','incoming')]
        # Do not privilege a decided proposal over an equally relevant pending one.
        # Context from the linked spans identifies a project/subject in both records.
        def labels(side):
            s=docs[side['source_id']]
            return _terms(' '.join((side['quote'],s['id'],s.get('location') or '',s.get('speaker') or '')),document=True)
        common=labels(sides[0]) & labels(sides[1])
        if target<=common and all(_same_scope(side['quote'],target) for side in sides):
            matches.append((p,sides))
    if len(matches)!=1:
        return None
    p,sides=matches[0]
    original=[_source_witness(s,bundle['evidence']) for s in sides]
    if not all(original):
        return None
    if pair_query:
        return _answer(bundle,[('reported_fact',f"{s['source_id']} — {s['quote']}",[e['id']]) for s,e in zip(sides,original)])
    witness=next((e for e in bundle['evidence'] if e['kind']=='review_state'
                  and e['state_record']['proposal_id']==p['id'] and e['quote']==render_state(p,snapshot['id'])),None)
    if not witness:
        return None
    labels={'pending':('pending','검토 대기'), 'approved':('approved','승인'), 'rejected':('rejected','반려')}
    if p['status'] not in labels:
        return None
    ko=bool(re.search('[가-힣]',question))
    left,right=[s['source_id'] for s in sides]
    status=labels[p['status']][ko]
    text=f'{left} 및 {right} 기록 사이의 제안 상태는 {status}입니다.' if ko else f'The review of the proposal linking {left} and {right} is {status}.'
    if p['effect']=='none':
        text+=(' 이 검토 조치는 어느 사실값도 채택하지 않습니다.' if ko else ' This review action selects neither record’s factual value.')
    return _answer(bundle,[('state',text,[witness['id'],*[e['id'] for e in original]])])
