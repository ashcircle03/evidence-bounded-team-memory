"""Score the frozen predictions over all three labels."""
import json
from pathlib import Path

LABELS = ('conflict', 'coexist', 'unrelated')


def score(rows):
    ids = set()
    counts = {label: [0, 0, 0] for label in LABELS}  # true positives, gold, predicted
    for row in rows:
        gold, pred = row['gold'], row['prediction']
        if row['pair_id'] in ids or gold not in LABELS or pred not in LABELS:
            raise ValueError('Duplicate pair or invalid label')
        ids.add(row['pair_id'])
        counts[gold][0] += gold == pred
        counts[gold][1] += 1
        counts[pred][2] += 1
    hits = sum(tp for tp, _, _ in counts.values())
    macro = sum(2*tp/(gold+pred) if gold+pred else 0 for tp, gold, pred in counts.values()) / len(LABELS)
    return hits, len(ids), macro


if __name__ == '__main__':
    rows = map(json.loads, Path(__file__).with_name('pairs.jsonl').read_text().splitlines())
    hits, total, macro = score(rows)
    print(f'{hits}/{total}  Accuracy {hits/total:.1%}  Macro-F1 {macro:.3f}')
