"""40-item stratified arm-blind & verdict-blind Human Audit generator and Cohen's kappa scorer."""
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


def read_jsonl(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s.strip()]


def prepare(eval_dir):
    eval_dir = Path(eval_dir)
    blind = {r['id']: r for r in read_jsonl(eval_dir / 'blind.jsonl')}
    outcomes = read_jsonl(eval_dir / 'outcomes.jsonl')

    rng = random.Random(20261209)
    arms = sorted({r['arm'] for r in outcomes})
    kinds = sorted({r['kind'] for r in outcomes})
    target_per_kind = 40 // len(kinds)
    target_per_arm = 40 // len(arms)

    # Candidate pool: (kind, arm, blind_id, ok, item) using primary slot ('current' or 'secondary').
    candidates = defaultdict(list)
    for r in outcomes:
        for slot in ('current', 'secondary'):
            bid = r['ids'].get(slot)
            if bid and bid in blind:
                ax = r['axes'].get(slot, {})
                llm_c = ax.get('content', 0)
                llm_cit = ax.get('citation', 0)
                candidates[(r['kind'], r['arm'])].append(dict(
                    blind_id=bid,
                    arm=r['arm'],
                    regime=r['regime'],
                    kind=r['kind'],
                    slot=slot,
                    llm_content=llm_c,
                    llm_citation=llm_cit,
                    item=blind[bid],
                ))

    selected = []
    used_ids = set()
    arm_counts = Counter()

    # For each subtype, sample across arms preserving arm balance (8 per arm across 8 subtypes x 5 = 40)
    # and mixing ok=True and ok=False when available.
    for kind in kinds:
        pool = []
        for a in arms:
            rows = [c for c in candidates[(kind, a)] if c['blind_id'] not in used_ids]
            rng.shuffle(rows)
            # Prefer a failure item first on half the arms to ensure error coverage.
            rows.sort(key=lambda c: (c['llm_content'] and c['llm_citation']), reverse=False)
            if rows:
                pool.append((a, rows))
        # Sort arms by lowest global count so every arm gets ~8 items.
        chosen_arms = sorted(arms, key=lambda a: (arm_counts[a], rng.random()))[:target_per_kind]
        for a in chosen_arms:
            rows = [c for c in candidates[(kind, a)] if c['blind_id'] not in used_ids]
            if not rows:
                continue
            neg = [c for c in rows if not (c['llm_content'] and c['llm_citation'])]
            pos = [c for c in rows if (c['llm_content'] and c['llm_citation'])]
            pick = None
            if neg and pos:
                pick = neg[0] if len([x for x in selected if not (x['llm_content'] and x['llm_citation'])]) % 3 == 0 else pos[0]
            else:
                pick = rows[0]
            selected.append(pick)
            used_ids.add(pick['blind_id'])
            arm_counts[a] += 1

    # Top up to 40 if needed without reusing blind IDs.
    if len(selected) < 40:
        rest = [c for lst in candidates.values() for c in lst if c['blind_id'] not in used_ids]
        rng.shuffle(rest)
        for c in rest:
            if len(selected) >= 40:
                break
            if arm_counts[c['arm']] < target_per_arm + 1:
                selected.append(c)
                used_ids.add(c['blind_id'])
                arm_counts[c['arm']] += 1

    rng.shuffle(selected)
    assert len(selected) == 40, f'Expected 40 items, got {len(selected)}'

    lines = [
        "# Human Audit Sheet (40 Stratified Blind Items)",
        "",
        "Instructions: Score each item independently using `judge_v2.md` (`0` or `1` for both `content` and `citation`).",
        "Arm names and LLM judge verdicts are hidden. Fill `content:` and `citation:` with `0` or `1`, then run:",
        f"`python3 human_audit.py score {eval_dir.name}/human_audit_sheet.md`",
        "",
    ]
    key_rows = []
    for idx, entry in enumerate(selected, 1):
        it = entry['item']
        lines.append(f"## Item {idx}")
        lines.append(f"- **Question**: {it['question']}")
        lines.append(f"- **Authorized**: {json.dumps(it['authorized'], ensure_ascii=False)}")
        lines.append(f"- **Claims**: {json.dumps(it['claims'], ensure_ascii=False)}")
        lines.append(f"- content: _")
        lines.append(f"- citation: _")
        lines.append("")
        key_rows.append(dict(
            item_no=idx,
            blind_id=entry['blind_id'],
            arm=entry['arm'],
            regime=entry['regime'],
            kind=entry['kind'],
            slot=entry['slot'],
            llm_content=entry['llm_content'],
            llm_citation=entry['llm_citation'],
        ))

    (eval_dir / 'human_audit_sheet.md').write_text("\n".join(lines) + "\n")
    (eval_dir / 'human_audit_key.jsonl').write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in key_rows)
    )
    print("Prepared 40-item blind human audit sheet:", eval_dir / 'human_audit_sheet.md')
    print("Arm balance:", dict(arm_counts))


def cohen_kappa(y1, y2):
    assert len(y1) == len(y2) and len(y1) > 0
    n = len(y1)
    po = sum(a == b for a, b in zip(y1, y2)) / n
    p1_1 = sum(a == 1 for a in y1) / n
    p2_1 = sum(b == 1 for b in y2) / n
    pe = p1_1 * p2_1 + (1 - p1_1) * (1 - p2_1)
    if pe >= 1.0:
        return 1.0 if po == 1.0 else 0.0
    return (po - pe) / (1.0 - pe)


def parse_sheet(path):
    text = Path(path).read_text()
    if path.suffix == '.jsonl':
        return {r['item_no']: (r['content'], r['citation']) for r in read_jsonl(path)}
    scores = {}
    cur = None
    c_val = cit_val = None
    for line in text.splitlines():
        m = re.match(r'^##\s+Item\s+(\d+)\s*$', line.strip())
        if m:
            if cur is not None:
                if c_val is None or cit_val is None:
                    raise ValueError(f'Missing score on Item {cur}')
                scores[cur] = (c_val, cit_val)
            cur = int(m.group(1))
            c_val = cit_val = None
            continue
        mc = re.match(r'^-\s*content:\s*([01])\s*$', line.strip())
        if mc:
            c_val = int(mc.group(1))
        mk = re.match(r'^-\s*citation:\s*([01])\s*$', line.strip())
        if mk:
            cit_val = int(mk.group(1))
    if cur is not None:
        if c_val is None or cit_val is None:
            raise ValueError(f'Missing score on Item {cur}')
        scores[cur] = (c_val, cit_val)
    return scores


def score(sheet_path):
    sheet_path = Path(sheet_path)
    key_path = sheet_path.parent / 'human_audit_key.jsonl'
    key = read_jsonl(key_path)
    human = parse_sheet(sheet_path)
    assert set(human) == {r['item_no'] for r in key}, f'Expected items 1..{len(key)}'

    h_c = [human[r['item_no']][0] for r in key]
    l_c = [r['llm_content'] for r in key]
    h_k = [human[r['item_no']][1] for r in key]
    l_k = [r['llm_citation'] for r in key]

    agree_c = sum(a == b for a, b in zip(h_c, l_c)) / len(key)
    agree_k = sum(a == b for a, b in zip(h_k, l_k)) / len(key)
    kappa_c = cohen_kappa(h_c, l_c)
    kappa_k = cohen_kappa(h_k, l_k)
    print(f"Human vs LLM Agreement (n={len(key)}):")
    print(f"  content : agree={agree_c:.3f}, kappa={kappa_c:.3f}")
    print(f"  citation: agree={agree_k:.3f}, kappa={kappa_k:.3f}")
    disagreements = [
        (r['item_no'], r['arm'], r['kind'], human[r['item_no']], (r['llm_content'], r['llm_citation']))
        for r in key
        if human[r['item_no']] != (r['llm_content'], r['llm_citation'])
    ]
    print(f"Disagreements ({len(disagreements)}):", disagreements)


if __name__ == '__main__':
    cmd, arg = sys.argv[1], sys.argv[2]
    if cmd == 'prepare':
        prepare(arg)
    elif cmd == 'score':
        score(arg)
    else:
        raise ValueError(cmd)
