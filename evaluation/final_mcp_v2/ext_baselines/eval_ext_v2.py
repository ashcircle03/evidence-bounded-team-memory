"""Blind host-model preparation, grading, and scoring for external baselines (Mem0 + Graphiti)."""
from __future__ import annotations

import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import random
import re
import sys

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from evaluate_v2 import _auth_spans, read, write  # noqa: E402

ARMS = ('mem0', 'graphiti')
CITES = re.compile(r'\[(\d+)\]')


def keyed(rows):
    result = {r['id']: r for r in rows}
    if not rows or len(result) != len(rows):
        raise ValueError('Empty input or duplicate IDs')
    return result


def create_or_check(path: Path, rows: list[dict]):
    if path.exists():
        if read(path) != rows:
            raise ValueError(f'Existing output differs: {path}')
    else:
        write(path, rows)


def visible_ext(packet: dict) -> tuple[dict, dict[int, list[str]]]:
    """Map Mem0 / Graphiti retrieved claims into the host-model blind prompt schema."""
    sources = []
    positions: dict[tuple[str, str], int] = {}
    sids_by_n: dict[int, list[str]] = {}

    def add_ref(ref: dict, fallback_text: str) -> int:
        raw_sids = ref.get('source_ids') or [ref.get('source_id') or 'unknown']
        doc = ','.join(str(s) for s in raw_sids)
        quote = str(ref.get('quote') or fallback_text)
        key = (doc, quote)
        if key not in positions:
            n = len(sources) + 1
            positions[key] = n
            sources.append(dict(n=n, document=doc, quote=quote))
            sids_by_n[n] = [str(s) for s in raw_sids]
        return positions[key]

    claims = []
    for c in packet.get('claims', []):
        ev = []
        refs = c.get('refs') or [dict(source_id='unknown', quote=c.get('text', ''))]
        for ref in refs:
            ev.append(add_ref(ref, c.get('text', '')))
        claims.append(dict(text=c.get('text', ''), evidence=ev))

    return dict(claims=claims, context=[], sources=sources, reviews=[]), sids_by_n


def prepare(data: Path, raw: Path, out: Path) -> None:
    cases = keyed(read(data))
    paths = {p.name[:-8]: p for p in raw.glob('*.json.gz')}
    if paths.keys() != cases.keys():
        raise ValueError(f'Data and output cases mismatch: {len(paths)} vs {len(cases)}')

    rng = random.Random(20261210)
    shards: list[list[dict]] = [[], [], [], []]
    mapping = []
    for idx, case in enumerate(sorted(cases)):
        x = cases[case]
        docs = {f'doc{i}': s for i, s in enumerate(x['priors'] + [u['text'] for u in x['updates']], 1)}
        with gzip.open(paths[case]) as f:
            results = json.load(f)
        arms = list(ARMS)
        rng.shuffle(arms)
        for arm_off, arm in enumerate(arms):
            shard = (idx + arm_off) % 4
            for stage, field in [('current', 'current'), ('secondary', 'current_secondary')]:
                if not x.get(field):
                    continue
                packet = results[arm].get(stage) or {}
                body, sids_by_n = visible_ext(packet)
                uid = f'{rng.getrandbits(96):024x}'
                item = dict(id=uid, question=x[field], **body)
                packet_chars = len(json.dumps(item, ensure_ascii=False))
                est_tokens = round(packet_chars / 4)
                shards[shard].append(item)
                auth_spans, auth_texts = _auth_spans(x, docs, stage == 'secondary')
                auth_sids = {asid for asid, _, _ in auth_spans}
                allowed = sorted(
                    n for n, sids in sids_by_n.items()
                    if any(sid in auth_sids for sid in sids)
                )
                mapping.append(dict(
                    id=uid,
                    arm=arm,
                    case=case,
                    regime=x['regime'],
                    kind=x['category'],
                    stage=stage,
                    shard=shard,
                    view='ext_claims',
                    authorized=auth_texts,
                    allowed=allowed,
                    packet_chars=packet_chars,
                    est_tokens=est_tokens,
                    unavailable=not bool(packet),
                ))
    keyed(mapping)
    out.mkdir(parents=True, exist_ok=True)
    for i, rows in enumerate(shards):
        rng.shuffle(rows)
        create_or_check(out / f'input-{i}.jsonl', rows)
    create_or_check(out / 'private.jsonl', mapping)
    print('Prepared external blind shards:', [len(s) for s in shards], 'total=', sum(len(s) for s in shards))


def grade(out: Path) -> None:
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
    print('Blind questions ready for dual judges:', len(rows))


def cohen_kappa(ys_a: list[int], ys_b: list[int]) -> float:
    n = len(ys_a)
    po = sum(x == y for x, y in zip(ys_a, ys_b)) / n
    pa1 = sum(ys_a) / n
    pb1 = sum(ys_b) / n
    pe = pa1 * pb1 + (1 - pa1) * (1 - pb1)
    if abs(1.0 - pe) < 1e-12:
        return 1.0
    return (po - pe) / (1.0 - pe)


def bootstrap_diff(a_vals: list[int], b_vals: list[int], n_boot: int = 5000, seed: int = 42) -> tuple[float, float, float]:
    assert len(a_vals) == len(b_vals)
    n = len(a_vals)
    obs = 100.0 * (sum(a_vals) - sum(b_vals)) / n
    rng = random.Random(seed)
    diffs = []
    for _ in range(n_boot):
        idxs = [rng.randrange(n) for _ in range(n)]
        da = sum(a_vals[i] for i in idxs)
        db = sum(b_vals[i] for i in idxs)
        diffs.append(100.0 * (da - db) / n)
    diffs.sort()
    lo = diffs[int(0.025 * n_boot)]
    hi = diffs[int(0.975 * n_boot)]
    return obs, lo, hi


def score(out: Path) -> None:
    items = keyed(read(out / 'blind.jsonl'))
    private = keyed(read(out / 'private.jsonl'))
    if private.keys() != items.keys():
        raise ValueError('Missing evaluation questions')
    axes = ['content', 'citation']

    def ballot(k: str, ids):
        votes = keyed(read(out / f'{k}.jsonl'))
        if set(ids) != votes.keys() or any(type(v[t]) is not int or v[t] not in (0, 1)
                                           for v in votes.values() for t in axes):
            raise ValueError(f'Invalid ballot {k}')
        return votes

    a, b = [ballot(n, items) for n in 'ab']
    diff = [k for k in items if any(a[k][t] != b[k][t] for t in axes)]
    agree = {t: sum(a[k][t] == b[k][t] for k in items) / len(items) for t in axes}
    kappa = {t: round(cohen_kappa([a[k][t] for k in items], [b[k][t] for k in items]), 4) for t in axes}
    print('Agreement:', agree, 'Kappa:', kappa, 'Recheck:', len(diff))
    if diff:
        create_or_check(out / 'third.jsonl', [items[k] for k in diff])
        if not (out / 'c.jsonl').exists():
            print(f'Waiting for Tiebreaker Judge C on {len(diff)} items -> write {out / "c.jsonl"}')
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
            content_ok=all(q['content'] for q in stages.values()),
            citation_ok=all(q['citation'] for q in stages.values()),
            ok=all(q[t] for q in stages.values() for t in axes),
        )
        for (arm, case), stages in sorted(groups.items())
    ]

    metrics = {}
    for arm in ARMS:
        armrows = [r for r in rows if r['arm'] == arm]
        scale_rows = [r for r in armrows if r['regime'] == 'scale']
        mf_rows = [r for r in armrows if r['regime'] == 'multifact']
        by_cat = {}
        for cat in sorted({r['kind'] for r in armrows}):
            cr = [r for r in armrows if r['kind'] == cat]
            by_cat[cat] = dict(
                n=len(cr),
                strict=sum(r['ok'] for r in cr),
                content=sum(r['content_ok'] for r in cr),
                citation=sum(r['citation_ok'] for r in cr),
            )
        metrics[arm] = dict(
            n=len(armrows),
            strict_pass=sum(r['ok'] for r in armrows),
            content_pass=sum(r['content_ok'] for r in armrows),
            citation_pass=sum(r['citation_ok'] for r in armrows),
            multifact_strict=sum(r['ok'] for r in mf_rows),
            multifact_content=sum(r['content_ok'] for r in mf_rows),
            scale_strict=sum(r['ok'] for r in scale_rows),
            scale_content=sum(r['content_ok'] for r in scale_rows),
            mean_est_tokens=round(sum(r['est_tokens'] for r in armrows) / max(1, len(armrows)), 1),
            scale_mean_est_tokens=round(sum(r['est_tokens'] for r in scale_rows) / max(1, len(scale_rows)), 1),
            by_category=by_cat,
        )

    boot = {}
    for mode_name, ref_path in [('user_v2_claims', BASE / 'user_v2_claims' / 'outcomes.jsonl'),
                                ('user_v2_full', BASE / 'user_v2_full' / 'outcomes.jsonl')]:
        if not ref_path.exists():
            continue
        ref_rows = read(ref_path)
        m2 = {r['case']: r for r in ref_rows if r['arm'] == 'M2v2'}
        boot[mode_name] = {}
        for arm in ARMS:
            ar = {r['case']: r for r in rows if r['arm'] == arm}
            cids = sorted(m2.keys() & ar.keys())
            strict_obs, strict_lo, strict_hi = bootstrap_diff(
                [1 if m2[c]['ok'] else 0 for c in cids],
                [1 if ar[c]['ok'] else 0 for c in cids],
            )
            m2_content = [1 if all(q['content'] for q in m2[c]['stages'].values()) else 0 for c in cids]
            ar_content = [1 if ar[c]['content_ok'] else 0 for c in cids]
            cont_obs, cont_lo, cont_hi = bootstrap_diff(m2_content, ar_content)
            boot[mode_name][arm] = dict(
                n=len(cids),
                strict_diff_pp=round(strict_obs, 2),
                strict_ci95=[round(strict_lo, 2), round(strict_hi, 2)],
                content_diff_pp=round(cont_obs, 2),
                content_ci95=[round(cont_lo, 2), round(cont_hi, 2)],
            )

    create_or_check(out / 'outcomes.jsonl', rows)
    create_or_check(out / 'report.jsonl', [dict(
        arms=metrics,
        agreement=agree,
        kappa=kappa,
        third=len(diff),
        reliable=min(agree.values()) >= 0.9,
        bootstrap_vs_m2v2=boot,
    )])
    print(json.dumps({'arms': metrics, 'bootstrap_vs_m2v2': boot}, indent=2))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument('cmd', choices=['prepare', 'grade', 'score'])
    p.add_argument('--data', type=Path, default=BASE / 'test_v2.jsonl')
    p.add_argument('--raw', type=Path, default=ROOT / 'extTestMerged' / 'output')
    p.add_argument('--out', type=Path, default=ROOT / 'user_v2_ext')
    a = p.parse_args()
    if a.cmd == 'prepare':
        prepare(a.data, a.raw, a.out)
    elif a.cmd == 'grade':
        grade(a.out)
    else:
        score(a.out)


if __name__ == '__main__':
    main()
