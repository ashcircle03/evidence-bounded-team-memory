"""An extractive exit for a single, completely visible factual assertion."""
import re


# These are conservative exit conditions. Inputs outside this narrow scope
# continue through the normal evidence/review pipeline.
_COMPLEX = re.compile(
    r"\b(?:if|unless|except|before|after|when|during|as of|until|since|formerly|"
    r"not|never|no|only|either|both|each|and|or|but|versus|compare|why|how|"
    r"approved?|rejected?|adopted?|alleged|according to|reported|claimed)\b|"
    r"경우|조건|제외|예외|이전|이후|당시|언제|경과|동안|아니|아닌|않|없|미정|각각|또는|혹은|다면|으면|라면|"
    r"그리고|비교|왜|승인|반려|채택|보고했|주장했|따르면|[;:\n]|\d",
    re.IGNORECASE,
)
_QUESTION = re.compile(r"^\s*(?:where|who|what|which)\b|어디|누구|무엇|무슨|어느", re.IGNORECASE)


def _ko_subject(text):
    return re.sub(r"(?:은|는)$", "", text.strip()).split()


def _answers_property(question, text, value):
    """Match a requested property to the literal value in its predicate."""
    q = question.casefold()
    sentence = text.casefold().strip().rstrip(".!?。")
    literal = re.escape(value.casefold())
    if re.match(r"^where\b", q):
        if not re.search(rf"\bis (?:located |stored |parked |kept )?(?:at|in|on) {literal}$", sentence):
            return False
        subject = re.fullmatch(r"where is (.+?)\??", q)
        if subject:
            return sentence.startswith(subject[1].strip() + " is ")
        stored = re.fullmatch(r"where (?:does|do) (.+?) (?:keep|store|park) (?:its|their) (.+?)\??", q)
        return bool(stored and sentence.startswith(f"the {stored[2]} for {stored[1]} is "))
    if "어디" in q:
        asked = re.fullmatch(r"(.+?) 어디에 보관(?:되나|되나요|되어 있나)\??", q)
        stated = re.fullmatch(rf"(.+?) 보관 장소[는은] {literal}(?:이다|다)", sentence)
        return bool(asked and stated and _ko_subject(asked[1]) == _ko_subject(stated[1]))
    who = re.fullmatch(r"who (\w+) (.+?)\??", q)
    if who:
        return sentence == f"{value.casefold()} {who[1]} {who[2]}"
    which = re.fullmatch(r"which (\w+) covers (.+?)\??", q)
    if which:
        return sentence == f"{which[2]} uses a {value.casefold()} {which[1]}"
    if "색상" in q:
        asked = re.fullmatch(r"(.+?) 색상[은는] 무엇인가\??", q)
        stated = re.fullmatch(rf"(.+?) 색상[은는] {literal}(?:이다|다)", sentence)
        return bool(asked and stated and _ko_subject(asked[1]) == _ko_subject(stated[1]))
    return False


def direct_from_assessment(bundle, assessment):
    """Use the existing supported verdict and copy a complete source proposition."""
    snapshot=bundle['snapshot']
    query=bundle['query']
    if (assessment.decision!='supported' or not assessment.findings
            or len(snapshot['sources'])!=1 or snapshot['proposals']
            or query['conditions'] or query.get('as_of') or query.get('time_scope')!='current'):
        return None
    question=query['text']
    doc=snapshot['sources'][0]
    text=doc['text']
    if (not _QUESTION.search(question) or question.count('?')>1 or not text.strip()
            or bool(re.search('[가-힣]',question)) != bool(re.search('[가-힣]',text))
            or len(text)>300 or _COMPLEX.search(question+' '+text)
            or re.search(r'[.!?。！？]\s*\S',text.strip())):
        return None
    evidence=bundle['evidence']
    if not evidence or any(
        e['kind']!='source' or e['source_id']!=doc['id'] or e['conditions']
        or e['start']!=0 or e['end']!=len(text) or e['quote']!=text for e in evidence
    ):
        return None
    numbers={e['id']:i for i,e in enumerate(evidence,1)}
    answers=set()
    for finding in assessment.findings:
        value=finding.answer.strip().strip('.!?。')
        if (finding.source not in numbers or finding.quote.strip()!=text.strip()
                or not value or not _answers_property(question, text, value) or value.casefold() not in text.casefold() or value.casefold() in question.casefold()
                or not any(len(w)>=2 and w.casefold() in text.casefold() and w.casefold() in question.casefold()
                           for w in re.findall(r'\w+', finding.referent))):
            return None
        answers.add(value.casefold())
    if len(answers)!=1:
        return None
    witness=assessment.findings[0].source
    written=f'{text.strip()} [{numbers[witness]}]'
    return dict(snapshot_id=snapshot['id'],outcome='answered',reason=None,original_text=written,
                unattributed=[],claims=[dict(id='c1',text=written,kind='reported_fact',
                    evidence_ids=[witness],conditions=[],alternative_group=None,
                    answer_span=dict(start=0,end=len(written)))])
