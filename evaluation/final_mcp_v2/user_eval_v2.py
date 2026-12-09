"""Offline 2-mode blind host-evaluation preparation, grading and scoring for v2."""
import argparse
import gzip
import json
import random
import re
from collections import defaultdict
from pathlib import Path

from evaluate_v2 import _auth_spans, read, write

ARMS = ('B0', 'B1', 'B2', 'M2v2')
CITES = re.compile(r'\[(\d+)\]')


def keyed(rows):
    result = {r['id']: r for r in rows}
    if not rows or len(result) != len(rows):
        raise ValueError('Empty input or duplicate IDs')
    return result


def create_or_check(path, rows):
    if path.exists():
        if read(path) != rows:
            raise ValueError(f'Existing output differs: {path}')
    else:
        write(path, rows)


def visible(packet, view='full_packet'):
    """Strict allowlist supporting `claims_only` and `full_packet` views."""
    sources = []
    positions = {}

    def number(ref):
        key = (ref['source_id'], ref['start'], ref['end'], ref['quote'])
        if key not in positions:
            positions[key] = len(sources) + 1
            sources.append(dict(n=positions[key], document=key[0], quote=key[3]))
        return positions[key]

    claims = [dict(text=c['text'], evidence=[number(s) for s in c['refs']])
              for c in packet.get('claims', [])]
    context = [number(s) for s in packet.get('context', [])] if view == 'full_packet' else []
    reviews = []
    for state in packet.get('state', []):
        event = dict(
            kind=state['kind'],
            status=state.get('status') or {'approve': 'approved', 'reject': 'rejected'}.get(state.get('choice'), 'unknown'),
        )
        for k in ['previous', 'incoming']:
            side = state[k]
            event[k] = side if isinstance(side, str) else side['source_id']
            if isinstance(side, dict):
                event[k + '_passage'] = number(side)
        reviews.append(event)
    for i, event in enumerate(reviews, 1):
        event['n'] = len(sources) + i
    return dict(claims=claims, context=context, sources=sources, reviews=reviews), positions


def prepare(data, raw, out, view='full_packet'):
    cases = keyed(read(data))
    paths = {p.name[:-8]: p for p in raw.glob('*.json.gz')}
    if paths.keys() != cases.keys():
        raise ValueError('Data and output cases do not match exactly')
    rng = random.Random(20261209 if view == 'claims_only' else 916042)
    shards = [[], [], [], []]
    mapping = []
    for case in sorted(cases):
        x = cases[case]
        docs = {f'doc{i}': s for i, s in enumerate(x['priors'] + [u['text'] for u in x['updates']], 1)}
        with gzip.open(paths[case]) as f:
            results = json.load(f)
        arms = list(ARMS)
        rng.shuffle(arms)
        for shard, arm in enumerate(arms):
            for stage, field in [('current', 'current'), ('secondary', 'current_secondary')]:
                if not x.get(field):
                    continue
                packet = results[arm].get(stage) or {}
                body, offsets = visible(packet, view=view)
                uid = f'{rng.getrandbits(96):024x}'
                item = dict(id=uid, question=x[field], **body)
                packet_chars = len(json.dumps(item, ensure_ascii=False))
                est_tokens = round(packet_chars / 4)
                shards[shard].append(item)
                auth_spans, auth_texts = _auth_spans(x, docs, stage == 'secondary')
                allowed = []
                for (sid, start, end, text), n in offsets.items():
                    if sid in docs and 0 <= start < end <= len(docs[sid]) and docs[sid][start:end] == text:
                        if any(asid == sid and al <= start and end <= ah for asid, al, ah in auth_spans):
                            allowed.append(n)
                mapping.append(dict(
                    id=uid,
                    arm=arm,
                    case=case,
                    regime=x['regime'],
                    kind=x['category'],
                    stage=stage,
                    shard=shard,
                    view=view,
                    authorized=auth_texts,
                    allowed=allowed,
                    packet_chars=packet_chars,
                    est_tokens=est_tokens,
                    unavailable=not bool(packet),
                ))
    keyed(mapping)
    out.mkdir(exist_ok=True)
    for i, rows in enumerate(shards):
        rng.shuffle(rows)
        create_or_check(out / f'input-{i}.jsonl', rows)
    create_or_check(out / 'private.jsonl', mapping)
    print(f'Prepared ({view}) questions per independent user agent:', [len(s) for s in shards])


def grade(out):
    private = keyed(read(out / 'private.jsonl'))
    rows = []
    for i in range(4):
        questions = keyed(read(out / f'input-{i}.jsonl'))
        answers = keyed(read(out / f'answers-{i}.jsonl'))
        if questions.keys() != answers.keys() or set(questions) != {k for k, v in private.items() if v['shard'] == i}:
            raise ValueError(f'Input/output IDs do not match for shard {i}')
        for uid, q in questions.items():
            a = answers[uid]
            if set(a) != {'id', 'answer'} or not isinstance(a['answer'], str):
                raise ValueError(f'Invalid response format: {uid}')
            refs = {int(n) for n in CITES.findall(a['answer'])}
            sources = [dict(s, allowed=s['n'] in private[uid]['allowed']) for s in q['sources'] if s['n'] in refs]
            rows.append(dict(
                id=uid,
                question=q['question'],
                answer=a['answer'],
                sources=sources,
                reviews=q['reviews'],
                authorized=private[uid]['authorized'],
            ))
    random.Random(45127).shuffle(rows)
    create_or_check(out / 'blind.jsonl', rows)
    print('Blind questions:', len(rows))


def score(out):
    items = keyed(read(out / 'blind.jsonl'))
    private = keyed(read(out / 'private.jsonl'))
    if private.keys() != items.keys():
        raise ValueError('Missing evaluation questions')
    axes = ['content', 'citation']

    def ballot(k, ids):
        votes = keyed(read(out / f'{k}.jsonl'))
        if set(ids) != votes.keys() or any(type(v[t]) is not int or v[t] not in (0, 1)
                                           for v in votes.values() for t in axes):
            raise ValueError(f'Invalid ballot {k}')
        return votes

    a, b = [ballot(n, items) for n in 'ab']
    diff = [k for k in items if any(a[k][t] != b[k][t] for t in axes)]
    agree = {t: sum(a[k][t] == b[k][t] for k in items) / len(items) for t in axes}
    print('Agreement:', agree, 'Recheck:', len(diff))
    if diff:
        create_or_check(out / 'third.jsonl', [items[k] for k in diff])
        if not (out / 'c.jsonl').exists():
            return
        c = ballot('c', diff)
    else:
        c = {}
    groups = defaultdict(dict)
    meta = {}
    for k, m in private.items():
        verdict = {t: (a[k][t] if a[k][t] == b[k][t] else c[k][t]) for t in axes}
        if m['unavailable']:
            verdict = dict.fromkeys(axes, 0)
        groups[m['arm'], m['case']][m['stage']] = dict(id=k, **verdict)
        info = meta.setdefault((m['arm'], m['case']), dict(
            regime=m['regime'], kind=m['kind'], view=m['view'], packet_chars=0, est_tokens=0,
        ))
        info['packet_chars'] += m['packet_chars']
        info['est_tokens'] += m['est_tokens']
    rows = [
        dict(
            arm=arm,
            case=case,
            regime=meta[arm, case]['regime'],
            kind=meta[arm, case]['kind'],
            view=meta[arm, case]['view'],
            packet_chars=meta[arm, case]['packet_chars'],
            est_tokens=meta[arm, case]['est_tokens'],
            stages=stages,
            ok=all(q[t] for q in stages.values() for t in axes),
        )
        for (arm, case), stages in sorted(groups.items())
    ]
    metrics = {}
    for arm in ARMS:
        armrows = [r for r in rows if r['arm'] == arm]
        scale_rows = [r for r in armrows if r['regime'] == 'scale']
        mf_rows = [r for r in armrows if r['regime'] == 'multifact']
        metrics[arm] = dict(
            n=len(armrows),
            success=sum(r['ok'] for r in armrows),
            multifact=sum(r['ok'] for r in mf_rows),
            scale=sum(r['ok'] for r in scale_rows),
            mean_est_tokens=round(sum(r['est_tokens'] for r in armrows) / max(1, len(armrows)), 1),
            scale_mean_est_tokens=round(sum(r['est_tokens'] for r in scale_rows) / max(1, len(scale_rows)), 1),
            **{t: sum(all(q[t] for q in r['stages'].values()) for r in armrows) for t in axes},
        )
    create_or_check(out / 'outcomes.jsonl', rows)
    create_or_check(out / 'report.jsonl', [dict(arms=metrics, agreement=agree, third=len(diff), reliable=min(agree.values()) >= 0.9)])
    print(json.dumps(metrics, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='mode', required=True)
    p = sub.add_parser('prepare')
    p.add_argument('--view', choices=('claims_only', 'full_packet'), default='full_packet')
    for arg in ('data', 'raw', 'out'):
        p.add_argument(arg, type=Path)
    for mode in ('grade', 'score'):
        sub.add_parser(mode).add_argument('out', type=Path)
    args = parser.parse_args()
    if args.mode == 'prepare':
        prepare(args.data, args.raw, args.out, view=args.view)
    elif args.mode == 'grade':
        grade(args.out)
    else:
        score(args.out)
