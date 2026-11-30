"""Canonical claim inventory shared by relations.compare and its contract validator."""
from itertools import product

from team_memory.storage.objects import digest


def sentence_bounds(text):
    if text and text == text.strip() and not any(mark in text[:-1] for mark in ".?!"):
        return [(0, len(text))]
    from nltk.tokenize import PunktTokenizer
    return list(PunktTokenizer('english').span_tokenize(text)) or ([(0, len(text))] if text.strip() else [])


def claim_inventory(source, bounds=None):
    text = source['text']
    sid = source['id']

    def span(start, end):
        return dict(source_id=sid, start=start, end=end, quote=text[start:end])

    graph = source.get('record_graph', {})
    if graph.get('status') != 'annotated':
        return {f's:{a}-{b}': span(a, b) for a, b in (sentence_bounds(text) if bounds is None else bounds)}
    units = {u['id']: u for u in graph['units']}
    result = {}
    for claim in graph['claims']:
        anchors = ([(f"{claim['id']}/{i}", a['unit_ids']) for i, a in enumerate(claim['assertions'])]
                   if 'assertions' in claim else [(claim['id'], claim['claim'])])
        for claim_id, ids in anchors:
            parts = []
            for unit in sorted((units[k] for k in ids), key=lambda u: u['start']):
                start, end = unit['start'], unit['end']
                if parts and not text[parts[-1]['end']:start].strip():
                    parts[-1] = span(parts[-1]['start'], end)
                else:
                    parts.append(span(start, end))
            first, *rest = parts
            if rest:
                first['additional_parts'] = rest
            result[claim_id] = first
    return result


def pairs_for(sid, incoming, earlier_claims, incoming_claims):
    for (aid, old), (bid, new) in product(earlier_claims.items(), incoming_claims.items()):
        yield dict(pair_id='p:' + digest([sid, aid, incoming, bid]), previous_claim_id=aid,
                   incoming_claim_id=bid, previous=old, incoming=new)


def comparison_pairs(payload):
    sources = {s['id']: s for s in payload['snapshot']['sources']}
    incoming = payload['incoming_source_id']
    history = payload['history_source_ids']
    if incoming not in sources or incoming in history or len(history) != len(set(history)) or any(s not in sources for s in history):
        raise ValueError('Invalid comparison source IDs')
    if not history:
        return
    inventories = {}
    documents = {}
    for sid in [incoming, *history]:
        source = sources[sid]
        bounds = sentence_bounds(source['text'])
        inventories[sid] = claim_inventory(source, bounds)
        documents[sid] = [source['text'][a:b] for a, b in bounds]
    for sid in history:
        docs = dict(previous=documents[sid], incoming=documents[incoming])
        for pair in pairs_for(sid, incoming, inventories[sid], inventories[incoming]):
            yield pair, docs


def claim_parts(pair, side):
    first = dict(pair[side])
    rest = first.pop('additional_parts', [])
    return [first, *rest]


def proposal_for(row, pair, payload):
    sources = {s['id']: s for s in payload['snapshot']['sources']}
    candidate = dict(kind=row['kind'], reason=row['reason'], previous_assertion=None, incoming_assertion=None,
                     comparison_snapshot_id=payload['snapshot']['id'], history_source_ids=payload['history_source_ids'])
    for side in ('previous', 'incoming'):
        span = dict(pair[side])
        parts = span.pop('additional_parts', [])
        if parts:
            span['end'] = parts[-1]['end']
            span['quote'] = sources[span['source_id']]['text'][span['start']:span['end']]
        candidate[side] = span
    return candidate
