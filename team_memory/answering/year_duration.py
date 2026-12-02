"""Compare a reported duration and its attached year range with a question's threshold."""
import operator
import re


_FLAGS = re.IGNORECASE | re.VERBOSE
_OPS = {"gt": operator.gt, "ge": operator.ge, "lt": operator.lt, "le": operator.le}
_COMPARATORS = {
    "ge": (r"at\s+least|no\s+(?:less|fewer)\s+than|greater\s+than\s+or\s+equal\s+to", r"이상"),
    "le": (r"at\s+most|no\s+more\s+than|up\s+to|less\s+than\s+or\s+equal\s+to", r"이하"),
    "gt": (r"more\s+than|greater\s+than|longer\s+than|over|exceed(?:s|ed)?", r"초과|보다\s*(?:더\s*)?(?:긴|길|오래)|(?:을|를)\s*(?:넘|초과)|넘(?:게|는|었)|넘어"),
    "lt": (r"less\s+than|fewer\s+than|shorter\s+than|under", r"미만|보다\s*(?:더\s*)?(?:짧|적)"),
}
# Match an entire threshold expression once, so "no more than" stays inclusive.
_EN_OP = "|".join(f"(?P<{op}>{patterns[0]})" for op, patterns in _COMPARATORS.items())
_KO_OP = "|".join(f"(?P<{op}>{patterns[1]})" for op, patterns in _COMPARATORS.items())
_AMOUNT = r"(?P<n>[0-9]{1,4})\s*(?:years?\b|년)"
_EN_THRESHOLD = re.compile(rf"\b(?:{_EN_OP})\s+{_AMOUNT}", _FLAGS)
_KO_THRESHOLD = re.compile(rf"(?<![\d.]){_AMOUNT}\s*(?:{_KO_OP})", _FLAGS)
_ERA = r"(?:B\.?C\.?(?:E\.?)?|A\.?D\.?|C\.?E\.?|기원전|기원후|서기)"


def _endpoint(label):
    return rf"(?P<{label}_prefix>{_ERA})?\s*(?P<{label}>[0-9]{{1,4}})\s*(?:년(?:도)?)?\s*(?P<{label}_suffix>{_ERA})?"


_RANGE = re.compile(
    rf"(?<![\w.])(?:from\s+|between\s+)?{_endpoint('start')}"
    rf"\s*(?:[–—~〜～-]|\bto\b|\bthrough\b|\band\b|부터|에서)\s*"
    rf"{_endpoint('end')}(?:\s*까지)?(?![0-9a-z])", _FLAGS)
_DURATION = re.compile(r"(?<![\w.])(?P<n>[0-9]{1,4})\s*(?:[-‐‑]\s*)?(?:years?\b|년(?:간|동안|에\s*걸쳐)?)", _FLAGS)
_BRIDGE = re.compile(
    r"(?:[\s,()\[\]:–—-]|\b(?:from|between|for|lasting|lasted|spanning|spanned|"
    r"covering|total(?:ling|ing)?|in|all|a|an|the|of|period|span|duration|reign|term|tenure|"
    r"years?|namely|specifically|that|is|which|was|ran|took)\b|"
    r"으로|로|총|모두|합계|기간은|기간인|동안|인|에\s*해당하는)*", _FLAGS)
_UNCERTAIN = re.compile(
    r"\b(?:about|approximately|around|roughly|circa|early|late|inclusive(?:ly)?|"
    r"estimated|perhaps|possibly|allegedly|disputed|incorrect(?:ly)?|erroneous(?:ly)?|"
    r"not|never|either|instead|respectively|excluding|excludingly|before|after)\b|"
    r"(?:\bca?\.|[~≈]\s*)(?=\s*\d)|기원[전후]\s*약|약\s*\d|무렵|경(?:부터|까지|에|\s|$)|"
    r"포함(?:해|하여|하[면는]|한)|대략|추정|논란|아니|않", _FLAGS)
_CLAUSE = re.compile(r"[^;!?。！？；\n]+")
_EN_STOP = set("""a an the which how is was were are did does do has have had he she it this that its his her
according to given based on evidence source passage report reported explicit stated date dates year years range
from between and for of in as at by with long longer less fewer more greater than over under short shorter
least most equal up no exceed exceeds exceeded last lasts lasted lasting span spans spanned duration
run ran running operate operated operating operation operations hold held serve served serving service office
rule ruled ruling reign reigned reigning tenure term period project exactly total or answer whether
take took cover covered cover the named record records says say text""".split())
_KO_STOP = {"기간", "연도", "기록", "자료", "본문", "근거", "재위", "임기", "운영", "사업", "프로젝트", "활동", "지속", "해당", "명시", "제시", "실제", "전체", "총", "동안"}


def _terms(text):
    terms = set(re.findall(r"[a-z]+", re.sub(r"[’']s\b", "", text.lower()))) - _EN_STOP
    for token in re.findall(r"[가-힣]+", text):
        stem = re.sub(r"(?:에서|에게|으로|부터|까지|보다|이란|라는|였던|했던|은|는|이|가|의|을|를|와|과|도)$", "", token)
        if stem and stem not in _KO_STOP and not re.search(r"인가|였나|했나|했는|인가요|했습니까|했나요|입니까|인지|았나|었나|나요|까요|하는|기간|했을", stem):
            terms.add(stem)
    return terms


def _threshold(question):
    hits = [match for pattern in (_EN_THRESHOLD, _KO_THRESHOLD) for match in pattern.finditer(question)]
    if len(hits) != 1:
        return None
    hit = hits[0]
    rest = question[:hit.start()] + " " + question[hit.end():]
    if re.search(r"\d|\b(?:not|never|inclusive|approximately|about)\b|않|아니|포함", rest, re.I):
        return None
    op = next(op for op in _OPS if hit.group(op))
    # A topical preamble can name a broader geography than the entity being measured.
    rest = re.sub(r"^\s*(?:in|according\s+to|given|based\s+on)\b.*?\b(?=(?:did|does|do|was|were|is|has|have)\b)", "", rest, flags=re.I)
    return op, int(hit["n"]), _terms(rest)


def _years(span):
    eras = set()
    for end in ("start", "end"):
        for side in ("prefix", "suffix"):
            label = span[f"{end}_{side}"]
            if label:
                eras.add("BC" if label.lower().startswith("b") or label == "기원전" else "AD")
    if len(eras) > 1:
        return None
    era = next(iter(eras), "AD")
    start, end = int(span["start"]), int(span["end"])
    elapsed = start - end if era == "BC" else end - start
    return (start, end, elapsed, era) if min(start, end) > 0 and elapsed >= 0 else None


def _sentences(text):
    # Keep era abbreviations intact and retain original offsets.
    protected = re.sub(r"(?<![a-z])" + _ERA, lambda m: m[0].replace(".", "·"), text, flags=re.I)
    for clause in _CLAUSE.finditer(protected):
        for chunk in re.finditer(r".+?(?:\.(?=\s|$)|$)", clause[0]):
            start, end = clause.start() + chunk.start(), clause.start() + chunk.end()
            while start < end and text[start].isspace():
                start += 1
            if start < end:
                boundaries = re.compile(r"\b(?:followed\s+by|succeeded\s+by|whereas|while|but)\s+|,\s*and\s+", re.I)
                left = start
                for marker in boundaries.finditer(text, start, end):
                    if left < marker.start():
                        right = left + len(text[left:marker.start()].rstrip())
                        yield left, right, text[left:right]
                    left = marker.end()
                if left < end:
                    yield left, end, text[left:end]


def _assertion(clause):
    ranges = list(_RANGE.finditer(clause))
    if len(ranges) != 1 or _UNCERTAIN.search(clause):
        return None
    span = ranges[0]
    if re.search(r"\band\b", span[0], re.I) and not span[0].lstrip().lower().startswith("between"):
        return None
    durations = [m for m in _DURATION.finditer(clause) if m.end() <= span.start() or m.start() >= span.end()]
    if len(durations) != 1:
        return None
    duration = durations[0]
    first, second = sorted((duration, span), key=lambda m: m.start())
    if not _BRIDGE.fullmatch(clause[first.end():second.start()]):
        return None
    # Extra figures can describe a second event or change the meaning of a year.
    if re.search(r"\d", clause[:first.start()] + clause[second.end():]):
        return None
    years = _years(span)
    if years is None:
        return None
    return int(duration["n"]), *years


_EVENTS = [
    r"\b(?:rule[ds]?|ruling|reigns?|reigned|reigning|monarch)\b|재위|통치",
    r"\b(?:operat(?:e[ds]?|ing|ions?)|active|ran|running)\b|운영|가동|운행",
    r"\b(?:serv(?:e[ds]?|ing|ice)|office|tenure)\b|재임|복무|근무",
    r"\b(?:build|built|construction|construct(?:ed|ion)?)\b|건설|공사",
]
_EVENT_PATTERNS = [re.compile(pattern, re.I) for pattern in _EVENTS]
_IDENTITY_WORDS = {"king", "queen", "dynasty", "project", "program", "bridge", "era", "empire",
                   "festival", "company", "organisation", "organization", "mission", "ruler"}
_IDENTITY_END = re.compile(r"\b(?:was|were|had|has|held|last(?:ed|s)?|span(?:ned|s)?|"
                           r"took|began|continued|endured|from|between|duration|period)\b|"
                           + "|".join(_EVENTS) + r"|[(,\d]", re.I)


def _subject_matches(question, terms, clause):
    if not terms.issubset(_terms(clause)):
        return False
    requested_events = {i for i, pattern in enumerate(_EVENT_PATTERNS) if pattern.search(question)}
    source_events = {i for i, pattern in enumerate(_EVENT_PATTERNS) if pattern.search(clause)}
    if requested_events and source_events != requested_events:
        return False
    if re.search(r"[가-힣]", question):
        subjects = re.findall(r"([가-힣]+)(?:은|는|가|이)(?=\s)", clause)
        return len(subjects) < 2
    # The grammatical subject must own the duration. Incidental mentions of
    # its name later in a sentence (or within another subject) are insufficient.
    prefix = _IDENTITY_END.split(clause, maxsplit=1)[0]
    first_number = re.search(r"\d", clause)
    if first_number:
        lead = clause[:first_number.start()]
        if re.search(r"\b(?:and|but|although|whilst|unlike|alongside)\b(?!\s*$)", lead, re.I):
            return False
        relative = re.search(r",\s*(?:who|which)\b", lead, re.I)
        if relative and _terms(lead[:relative.start()]) - terms - _IDENTITY_WORDS:
            return False
    prefix_terms = _terms(prefix)
    return terms.issubset(prefix_terms) and prefix_terms <= terms | _IDENTITY_WORDS


def compare_years(question: str, passages: list[str]) -> dict | None:
    """Return the sole grounded assertion applicable to a numeric year-threshold question."""
    threshold = _threshold(question)
    if threshold is None:
        return None
    op, value, terms = threshold
    if not terms:
        return None
    matches = {}
    for index, passage in enumerate(passages):
        for left, right, clause in _sentences(passage):
            if not terms.issubset(_terms(clause)):
                continue
            if not _subject_matches(question, terms, clause):
                if _DURATION.search(clause) or _RANGE.search(clause):
                    return None
                continue
            assertion = _assertion(clause)
            if assertion is None:
                if _DURATION.search(clause) or _RANGE.search(clause):
                    return None
                continue
            stated, start, end, elapsed, era = assertion
            matches.setdefault(clause, dict(
                source_index=index, excerpt=clause, excerpt_start=left, excerpt_end=right,
                stated=stated, start=start, end=end, era=era, elapsed=elapsed, threshold=value,
                comparator=op, explicit_result=_OPS[op](stated, value), elapsed_result=_OPS[op](elapsed, value),
            ))
    return next(iter(matches.values())) if len(matches) == 1 else None


def render_year_claims(question: str, comparison: dict) -> tuple[str, str]:
    """Render the two threshold judgments, each suitable for its own source citation."""
    c = comparison
    ko = bool(re.search(r"[가-힣]", question))
    labels = {"gt": ("more than", "초과"), "ge": ("at least", "이상"),
              "lt": ("less than", "미만"), "le": ("at most", "이하")}
    en, kr = labels[c["comparator"]]
    if ko:
        threshold = f"{c['threshold']}년 {kr}"
        era = "기원전" if c["era"] == "BC" else "서기"
        answer = lambda yes: "예" if yes else "아니요"
        return (f"{answer(c['explicit_result'])}. 명시된 기간은 {c['stated']}년입니다({threshold} 기준).",
                f"{answer(c['elapsed_result'])}. {era} {c['start']}년부터 {era} {c['end']}년까지의 연도 차이는 {c['elapsed']}년입니다({threshold} 기준).")
    threshold = f"{en} {c['threshold']} years"
    answer = lambda yes: "Yes" if yes else "No"
    return (f"{answer(c['explicit_result'])}. The reported duration is {c['stated']} years (threshold: {threshold}).",
            f"{answer(c['elapsed_result'])}. The elapsed time from {c['start']} {c['era']} to {c['end']} {c['era']} is {c['elapsed']} years (threshold: {threshold}).")
