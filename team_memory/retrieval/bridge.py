"""One bounded lookup from an answered request's pinned source inventory."""
from collections import Counter
import json
import re


def _words(text):
    return {word.casefold() for word in re.findall(r'[^\W_]+', text) if len(word)>2}


def expand_abstention(bundle, limit, tokenizer, make_source):
    """Append missing passages, preserving every original evidence ID and span."""
    original=bundle['evidence']
    snapshot=bundle['snapshot']
    if bundle['coverage']!='hits' or bundle['query']['conditions'] or limit<=len(original):
        return None
    docs=snapshot['sources']
    seen={(e['source_id'],e['start'],e['end']) for e in original if e['kind']=='source'}
    if not seen:
        return None
    pending=[d for d in docs if d['text'].strip() and (d['id'],0,len(d['text'])) not in seen]
    if not pending:
        return None

    def fits(rows):
        if len(rows)>limit:
            return False
        keys=('id','quote','speaker','observed_at','location','conditions')
        context=[{k:e.get(k) for k in keys} for e in rows]
        return len(tokenizer.encode(json.dumps(context,ensure_ascii=False),add_special_tokens=False))<=8192

    extras=[]
    if len(docs)<=8 and len(original)+len(pending)<=limit:
        extras=[make_source(d,n) for n,d in enumerate(pending)]
        if not fits(original+extras):
            extras=[]
    if not extras:
        question=_words(bundle['query']['text'])
        bags={d['id']:_words(d['text']) for d in docs}
        freq=Counter(term for bag in bags.values() for term in bag)
        pivots=set().union(*(_words(e['quote']) for e in original if e['kind']=='source'))-question
        def score(doc):
            terms=bags[doc['id']]
            return (sum(1/freq[t] for t in sorted(terms&pivots)),sum(1/freq[t] for t in sorted(terms&question)))
        top=max(pending,key=score)
        if not score(top)[0]:
            return None
        extra=make_source(top,0)
        if not fits(original+[extra]):
            return None
        extras=[extra]
    if {e['id'] for e in original}.intersection(e['id'] for e in extras):
        return None
    return dict(bundle,evidence=original+extras)


# Function words cannot establish a join between two records.
_STOP_WORDS = set(
    "the and for with its this that those these was are has have had who "
    "where what when which does should would could according from into "
    "under their they them only than were will".split()
)
# Lexical overlap cannot establish the scope of negation. Leave these
# candidates to the original answer unless a semantic verifier is available.
_NEGATION = re.compile(r"\b(?:no|never|not|neither|without|cannot)\b|n['’]t\b|않|아니|없|못했", re.I)
_KOREAN_ENDINGS = re.compile(r'(에게서|으로부터|에게|에는|에서|으로|이다|은|는|이|가|을|를|에|다)$')


def _content_words(text):
    words = set()
    for token in re.findall(r'[^\W_]+', text.casefold()):
        if re.fullmatch(r'[가-힣]+', token):
            stem = _KOREAN_ENDINGS.sub('', token)
            if len(stem) >= 2:
                words.add(stem)
        elif (len(token) > 2 and token not in _STOP_WORDS) or token.isdecimal():
            words.add(token)
    return words


def uses_bridge(answer, before, after):
    """Require explicit textual support for each link before replacing an abstention.

    This conservative overlap check is additional to the answering port's own
    grounding checks. An implicit or paraphrased bridge may remain unanswered.
    """
    if answer['outcome'] != 'answered' or not answer['claims']:
        return False
    old = {e['id']:e for e in before['evidence'] if e['kind']=='source'}
    new = {e['id']:e for e in after['evidence'] if e['kind']=='source' and e['id'] not in old}
    question = _content_words(before['query']['text'])

    def connects(claim):
        cited = set(claim['evidence_ids'])
        words = _content_words(claim['text'])
        for left_id in old.keys() & cited:
            left = old[left_id]
            original = _content_words(left['quote'])
            for right_id in new.keys() & cited:
                right = new[right_id]
                if left['source_id'] == right['source_id']:
                    continue
                if any(_NEGATION.search(text) for text in (claim['text'], left['quote'], right['quote'])):
                    continue
                added = _content_words(right['quote'])
                # Separate witnesses for the requested subject, the intervening
                # entity, and the new answer detail. A shared question word
                # alone is insufficient to prove that the sources are linked.
                subject = words & question & (original - added)
                pivot = (words & original & added) - question
                detail = (words & added) - original - question
                if subject and pivot and detail:
                    return True
        return False

    return all(connects(claim) for claim in answer['claims'])
