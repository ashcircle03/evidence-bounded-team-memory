"""Blind semantic packets for v2 (sentence-level exact span authorization) and history."""
import collections
import gzip
import hashlib
import json
import sys
from pathlib import Path


def read(p):
    return [json.loads(s) for s in Path(p).read_text().splitlines() if s.strip()]


def write(p, rows):
    with open(p, 'x') as f:
        for x in rows:
            print(json.dumps(x, ensure_ascii=False), file=f)


def data(split):
    names = {
        'dev': ['dev_v2.jsonl'],
        'test': ['test_v2.jsonl'],
        'history': ['../final_mcp/history.jsonl'],
    }[split]
    return {x['id']: x for name in names for x in read(name)}


def _auth_spans(x, docs, secondary=False):
    if 'authorized_current' in x:
        items = x['authorized_secondary'] if secondary else x['authorized_current']
        spans = []
        texts = []
        for it in items:
            sid = it['source_id']
            txt = it['text']
            idx = docs[sid].find(txt)
            assert idx >= 0, (x['id'], sid, txt)
            spans.append((sid, idx, idx + len(txt)))
            texts.append(txt)
        return spans, texts
    # Legacy history.jsonl fallback
    sid = x['expected_doc']
    return [(sid, 0, len(docs[sid]))], [docs[sid]]


def _expected_targets(x):
    if 'updates' in x:
        return [[u['target_sid'], 'correction'] for u in x['updates'] if u['decision'] != 'none']
    return [] if x['decision'] == 'none' else [[f"doc{x['target']+1}", 'correction']]


def packet(x, slot, secondary):
    if 'updates' in x:
        doc_texts = x['priors'] + [u['text'] for u in x['updates']]
    else:
        doc_texts = x['priors'] + [x['new']] + ([x['next_report']] if x.get('next_report') else [])
    docs = {f'doc{i}': t for i, t in enumerate(doc_texts, 1)}
    auth_spans, auth_texts = _auth_spans(x, docs, secondary)
    q = x['current_secondary' if secondary else 'current']
    item = dict(question=q, authorized=auth_texts, claims=[])
    for c in slot.get('claims', []):
        refs = []
        for r in c['refs']:
            sid, l, h = r['source_id'], r['start'], r['end']
            if sid not in docs or not 0 <= l < h <= len(docs[sid]) or docs[sid][l:h] != r['quote']:
                return None, 'invalid_span'
            ok = any(asid == sid and al <= l and h <= ah for asid, al, ah in auth_spans)
            refs.append([ok, r['quote']])
        if not refs or not c['text'].strip():
            return None, 'missing_ref'
        item['claims'].append([c['text'], refs])
    if not item['claims']:
        return None, 'empty'
    return item, 'ok'


def prepare(split, name, dirs):
    rows = data(split)
    out = Path(name)
    out.mkdir()
    tasks = {}
    index = []
    arms = set()
    pairs = set()
    for d in dirs:
        for p in sorted(Path(d, 'output').glob('*.json.gz')):
            x = rows[p.name.split('.')[0]]
            for a, r in json.load(gzip.open(p)).items():
                if 'fatal' in r:
                    print('fatal', x['id'], a, r['fatal'][-130:])
                slots = ['current'] + (['secondary'] if x.get('current_secondary') else [])
                has_review = (
                    any(u['decision'] != 'none' for u in x['updates'])
                    if 'updates' in x
                    else x['decision'] != 'none'
                )
                if split == 'history':
                    variants = [(k, [k]) for k in ['natural_on', 'natural_off', 'controlled_on', 'controlled_off']]
                else:
                    variants = [(a, slots + (['aux_current'] if has_review else []))]
                for arm, selection in variants:
                    arms.add(arm)
                    key = (x['id'], arm)
                    assert key not in pairs
                    pairs.add(key)
                    ids = {}
                    errors = {}
                    for s in selection:
                        item, status = packet(x, r.get(s, {}), s == 'secondary')
                        if item:
                            q = hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()[:20]
                            tasks[q] = dict(id=q, **item)
                            ids[s] = q
                        else:
                            errors[s] = status
                    target = _expected_targets(x)
                    actual = [list(t) for t in r.get('targets', [])]
                    calls = [c for c in r['calls'] if not c['event'].startswith('aux_')]
                    n_docs = len(x['priors']) + (len(x['updates']) if 'updates' in x else 1)
                    index.append(dict(
                        case=x['id'],
                        arm=arm,
                        regime=x.get('regime', 'history'),
                        kind=x['category'],
                        size=n_docs,
                        ids=ids,
                        errors=errors,
                        required=[s for s in selection if not s.startswith('aux')],
                        review=has_review,
                        target=actual == target,
                        extra=len(actual) - sum(t in actual for t in target),
                        miss=any(t not in actual for t in target),
                        calls=len(calls),
                        tokens=sum((c['prompt_tokens'] or 0) + (c['completion_tokens'] or 0) for c in calls),
                        seconds=r.get('primary_seconds', r['seconds']),
                    ))
    assert len(index) == len(rows) * len(arms) and len(index)
    write(out / 'index.jsonl', index)
    write(out / 'blind.jsonl', [tasks[k] for k in sorted(tasks)])
    print(len(index), len(tasks), collections.Counter((v['arm'], k) for v in index for k in v['errors']))


def decide(d):
    d = Path(d)
    items = read(d / 'blind.jsonl')

    def ballots(n, src):
        votes = read(d / (n + '.jsonl'))
        assert len(votes) == len(src) and {x['id'] for x in votes} == {x['id'] for x in src}
        assert all(x[k] in [0, 1] for x in votes for k in ['content', 'citation'])
        return {x['id']: x for x in votes}

    a, b = [ballots(n, items) for n in 'ab']
    axes = ['content', 'citation']
    agreement = {k: sum(a[i][k] == b[i][k] for i in a) / len(a) for k in axes}
    diff = [x for x in items if any(a[x['id']][k] != b[x['id']][k] for k in axes)]
    print(agreement, len(diff))
    if diff and not (d / 'c.jsonl').exists():
        write(d / 'third.jsonl', diff)
        return
    c = ballots('c', diff) if diff else {}
    verdict = {i: {k: a[i][k] if a[i][k] == b[i][k] else c[i][k] for k in axes} for i in a}
    rows = read(d / 'index.jsonl')
    for x in rows:
        x['axes'] = {s: verdict[i] for s, i in x['ids'].items()}
        x['ok'] = all(all(x['axes'].get(s, {'missing': 0}).values()) for s in x['required'])
        x['aux'] = all(x['axes'].get('aux_current', {'missing': 0}).values()) if x['review'] else None
    write(d / 'outcomes.jsonl', rows)
    write(d / 'agreement.jsonl', [dict(agreement=agreement, third=len(diff))])
    print(collections.Counter(r['arm'] for r in rows if r['ok']))


if __name__ == '__main__':
    if sys.argv[1] == 'prepare':
        prepare(sys.argv[2], sys.argv[3], sys.argv[4:])
    else:
        decide(sys.argv[2])
