"""Structural and referential checks, deliberately not semantic entailment."""

from functools import lru_cache
from datetime import datetime
import re
from jsonschema import Draft202012Validator, FormatChecker
from .schema import build_schema, OPERATIONS


class ContractError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ContractError(message)


@lru_cache(maxsize=None)
def validator(kind):
    schema = build_schema()
    schema["oneOf"] = [{"$ref": f"#/$defs/{kind}"}]
    formats = FormatChecker()

    @formats.checks('date-time', raises=(ValueError, TypeError))
    def timestamp(value):
        if not isinstance(value, str):
            return True  # The type validator supplies that error.
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})', value):
            return False
        return datetime.fromisoformat(value.upper().replace('Z', '+00:00')).tzinfo is not None

    return Draft202012Validator(schema, format_checker=formats)


def validate(kind, value):
    errors = list(validator(kind).iter_errors(value))
    if errors:
        # Bound diagnostics: the full oneOf error can embed every input document.
        error = errors[0]
        path = "/".join(str(p) for p in error.absolute_path) or "<root>"
        raise ContractError(f"{kind}: invalid {path} ({error.validator})")


def sources(snapshot):
    return {source["id"]: source for source in snapshot["sources"]}


def check_span(span, source_map):
    require(span["source_id"] in source_map, "unknown source")
    text = source_map[span["source_id"]]["text"]
    start, end = span["start"], span["end"]
    require(type(start) is int and type(end) is int, "offsets must be integers")
    require(0 <= start < end <= len(text), "span outside original text")
    require(text[start:end] == span["quote"], "quote differs from original text")


def check_candidate(candidate, snapshot):
    validate("candidate", candidate)
    source_map = sources(snapshot)
    for key in ("previous", "incoming"):
        check_span(candidate[key], source_map)
    require(candidate["previous"]["source_id"] != candidate["incoming"]["source_id"],
            "candidate must link different records")
    if 'comparison_snapshot_id' in candidate or 'history_source_ids' in candidate:
        require('comparison_snapshot_id' in candidate and 'history_source_ids' in candidate,'Comparison provenance must be paired')
        history=candidate['history_source_ids']
        require(len(history)==len(set(history)) and all(sid in source_map for sid in history),'Invalid comparison history')
        require(candidate['previous']['source_id'] in history and candidate['incoming']['source_id'] not in history,'Invalid comparison boundary')
    for key in ("previous", "incoming"):
        child, parent = candidate[key + "_assertion"], candidate[key]
        if candidate["kind"] == "correction":
            require(child is not None, "correction requires both exact assertion spans")
            check_span(child, source_map)
            require(child["source_id"] == parent["source_id"] and
                    parent["start"] <= child["start"] < child["end"] <= parent["end"],
                    "assertion must be inside its context span")
        else:
            require(child is None, "only correction can request assertion replacement")


def proposal_reviewer(candidate, snapshot):
    """An exact approved replacement can inherit its original reviewer, never its neighbours."""
    rows = {p['id']:p for p in snapshot['proposals']}
    seen = set()
    reviewer = None
    while 'inherited_from' in candidate:
        pid = candidate['inherited_from']
        require(pid in rows and pid not in seen, 'Unknown or cyclic approval lineage')
        seen.add(pid)
        parent = rows[pid]
        require(candidate['kind'] in ('correction','reconsider') and 'comparison_snapshot_id' in candidate,
                'Only grounded managed changes can inherit approval')
        require(parent['status']=='approved' and parent['effect']=='replace_assertion'
                and parent['candidate']['kind']=='correction'
                and parent['candidate']['incoming_assertion']==(candidate['previous_assertion'] or candidate['previous']),
                'Prior approval must match the exact target')
        if reviewer is None:
            reviewer = parent['reviewer']
        require(reviewer==parent['reviewer'], 'Approval lineage changed reviewer')
        candidate = parent['candidate']
    owner = sources(snapshot)[candidate['previous']['source_id']]['owner']
    require(reviewer is None or reviewer==owner, 'Approval lineage must lead to original owner')
    return owner


def check_snapshot(snapshot):
    validate("snapshot", snapshot)
    for source in snapshot['sources']:
        if 'record_arguments' in source:
            from team_memory.records.arguments import validate_arguments
            validate_arguments(source)
        if 'record_graph' in source:
            from team_memory.records.graph import validate_graph
            validate_graph(source,source['record_graph'])
    require(len(sources(snapshot)) == len(snapshot["sources"]), "duplicate source ID")
    require(len({p['id'] for p in snapshot['proposals']}) == len(snapshot['proposals']),
            "duplicate proposal ID")
    events = snapshot.get('review_events', [])
    revisions = [e['revision'] for e in events]
    require(revisions == sorted(set(revisions)) and all(r <= snapshot['revision'] for r in revisions),
            'Invalid official event revision')
    require(len({e['event_id'] for e in events}) == len(events), 'Duplicate official event')
    require(all(e['source_ids'] == sorted(e['source_ids']) and set(e['source_ids']) <= sources(snapshot).keys()
                for e in events), 'Unknown or unordered official review pair')
    for proposal in snapshot["proposals"]:
        candidate = proposal["candidate"]
        check_candidate(candidate, snapshot)
        if 'history_source_ids' in proposal:
            history=proposal['history_source_ids']
            require(len(history)==len(set(history)) and all(sid in sources(snapshot) for sid in history), 'Invalid proposal history')
            require(candidate['previous']['source_id'] in history and candidate['incoming']['source_id'] not in history,
                    'Proposal history changed the comparison boundary')
        require(proposal["reviewer"] == proposal_reviewer(candidate, snapshot),
                "reviewer must be derived from original record owner")
        kind, status = candidate["kind"], proposal["status"]
        require((kind == "coexist") == (status == "informational"), "coexist is informational")
        expected = {"correction": "replace_assertion", "reconsider": "authorize_reconsideration"}
        effect = expected.get(kind, "none") if status == "approved" else "none"
        require(proposal["effect"] == effect, "approval effect exceeds relation authority")
        if status in ("pending", "informational", "review_conflict"):
            require(proposal["decided_at"] is None, "unresolved proposal has decision timestamp")


def render_state(proposal, snapshot_id):
    """Canonical evidence text for a recorded state, never a source quotation."""
    return (f"snapshot={snapshot_id}; proposal={proposal['id']}; "
            f"kind={proposal['candidate']['kind']}; status={proposal['status']}; "
            f"effect={proposal['effect']}; reviewer={proposal['reviewer']}; "
            f"decided_at={proposal['decided_at'] or 'unknown'}")


def check_bundle(bundle):
    validate("bundle", bundle)
    snapshot = bundle["snapshot"]
    check_snapshot(snapshot)
    source_map = sources(snapshot)
    proposals = {p["id"]: p for p in snapshot["proposals"]}
    ids = [e["id"] for e in bundle["evidence"]]
    require(len(ids) == len(set(ids)), "duplicate evidence ID")
    if bundle["coverage"] == "no_hits":
        require(not ids, "no_hits cannot contain evidence")
    if bundle["coverage"] == "hits":
        require(bool(ids), "hits requires evidence")
    for pid in bundle["unresolved_proposal_ids"]:
        require(pid in proposals, "unknown unresolved proposal")
        require(proposals[pid]["status"] in ("pending", "review_conflict") or
                (proposals[pid]["candidate"]["kind"] == "conflict" and
                 proposals[pid]["status"] == "approved"), "resolved proposal listed as unresolved")
    for evidence in bundle["evidence"]:
        require(('history_scope' in evidence) == (evidence['kind'] == 'official_history'), 'Invalid official history scope')
        if evidence['kind'] == 'official_history':
            from team_memory.contracts.official_history import render_history
            scope = evidence['history_scope']
            require(scope['snapshot_id'] == snapshot['id'], 'Wrong official history snapshot')
            require(scope['source_ids'] == sorted(scope['source_ids']) and
                    set(scope['source_ids']) <= source_map.keys(), 'Unknown official history pair')
            require(all(evidence[k] is None for k in ('state_record', 'source_id', 'owner', 'speaker', 'observed_at', 'location'))
                    and not evidence['conditions'], 'Official history cannot masquerade as an original')
            text = render_history(snapshot, scope)
            require((evidence['start'], evidence['end'], evidence['quote']) == (0, len(text), text),
                    'Official history differs from the complete scoped ledger')
        elif evidence["kind"] == "source":
            require(evidence["state_record"] is None, "source must not contain synthetic state")
            check_span(evidence, source_map)
            original = source_map[evidence["source_id"]]
            for key in ("owner", "speaker", "observed_at", "location"):
                require(evidence[key] == original[key], f"lost or changed source {key}")
        else:
            require(all(evidence[k] is None for k in
                        ("source_id", "owner", "speaker", "observed_at", "location")),
                    "state evidence must not masquerade as source metadata")
            state = evidence["state_record"]
            require(state is not None and state["proposal_id"] in proposals, "unknown state proposal")
            require(state["snapshot_id"] == snapshot["id"], "stale state evidence")
            require(state["text"] == render_state(proposals[state["proposal_id"]], snapshot["id"]),
                    "state text differs from recorded state")
            check_span({**evidence, "source_id": "state"}, {"state": {"text": state["text"]}})


def check_answer(answer, bundle):
    validate("answer", answer)
    check_bundle(bundle)
    require(answer["snapshot_id"] == bundle["snapshot"]["id"], "answer uses a different snapshot")
    evidence = {e["id"]: e for e in bundle["evidence"]}
    if 'unverified_revision' in answer:
        revision=answer['unverified_revision']
        require(revision['candidate_text']==answer.get('original_text'),'Revision differs from returned answer')
        require(all(eid in evidence for eid in revision['original_evidence_ids']),'Prior answer cites absent evidence')
    claims = answer["claims"]
    require(len({c['id'] for c in claims}) == len(claims), "duplicate claim ID")
    if answer["outcome"] in ("abstained", "needs_clarification"):
        require(answer["reason"] is not None, "abstention needs a reason")
    else:
        require(bool(claims), "successful answer needs claims")
    groups = {}
    for claim in claims:
        citations = claim["evidence_ids"]
        require(len(citations) == len(set(citations)), "duplicate claim citation")
        require(all(cid in evidence for cid in citations), "claim cites absent evidence")
        if 'record_claim_id' in claim:
            from team_memory.records.graph import describe
            require(len(citations) == 1, 'record claim requires one containing passage')
            hit = evidence[citations[0]]
            require(hit['kind'] == 'source', 'record claim requires a source')
            source = sources(bundle['snapshot'])[hit['source_id']]
            context = describe(source, hit['start'], hit['end'])
            selected = next((c for c in (context or {}).get('claims', [])
                             if c['id'] == claim['record_claim_id']), None)
            require(selected is not None, 'record claim outside cited passage')
            require(claim['conditions'] == list(dict.fromkeys(s['quote'] for s in selected['condition'])),
                    'conditions differ from cited record claim')
        if claim["kind"] != "uncertainty":
            require(bool(citations), "claim has no evidence")
        if claim["kind"] == "reported_fact":
            require(any(evidence[cid]["kind"] == "source" for cid in citations), "fact needs original source")
        if claim["kind"] == "state":
            require(any(evidence[cid]["kind"] in ("review_state", "official_history") for cid in citations), "state needs state evidence")
        if claim["alternative_group"] is not None:
            groups.setdefault(claim["alternative_group"], []).append(claim)
    if answer["outcome"] == "conflict":
        separate = any(len(group) >= 2 and len({tuple(c['evidence_ids']) for c in group}) >= 2
                       for group in groups.values())
        if not separate and any(c['kind'] == 'inference' for c in claims):
            # One sentence may support both a reported duration and a different
            # endpoint calculation. Verify the exact certificate from the input.
            from team_memory.answering.year_answer import year_answer
            separate = year_answer(bundle) == answer
        require(separate, "conflict requires separately cited alternatives")
    if 'original_text' in answer or 'unattributed' in answer:
        require('original_text' in answer and 'unattributed' in answer,'Lossless answer fields must be paired')
        raw=answer['original_text'];segments=[]
        for claim in claims:
            require('answer_span' in claim,'Lossless claims need answer offsets')
            segments.append(dict(claim['answer_span'],text=claim['text']))
        segments+=answer['unattributed']
        cursor=0
        for segment in sorted(segments,key=lambda s:s['start']):
            a,b=segment['start'],segment['end']
            require(type(a) is int and type(b) is int and a==cursor and a<b<=len(raw),'Answer spans overlap or omit text')
            require(raw[a:b]==segment['text'],'Claim changed original answer text')
            cursor=b
        require(cursor==len(raw),'Original answer text was lost')


def validate_exchange(request, response):
    """Validate wires and referential invariants; not persistence or truth."""
    validate("request", request)
    validate("response", response)
    for key in ("contract_version", "request_id", "workspace_id", "operation"):
        require(request[key] == response[key], f"response changed {key}")
    operation, payload = request["operation"], request["payload"]
    require(response["module"] == OPERATIONS[operation], "wrong module")
    # Even failed responses do not excuse malformed snapshot/evidence input.
    if "snapshot" in payload:
        check_snapshot(payload["snapshot"])
    if "bundle" in payload:
        check_bundle(payload["bundle"])
    if response["status"] in ("invalid", "error"):
        return
    data = response["data"]
    if operation == "snapshot.get":
        check_snapshot(data)
        if payload['snapshot_id'] is not None:
            require(data['id'] == payload['snapshot_id'], "wrong requested snapshot")
    elif operation in ("review.events", "gateway.review_events"):
        require(data["snapshot_id"] == payload["snapshot_id"], "wrong review history snapshot")
        revisions = []
        event_ids = set()
        for event in data["events"]:
            require(event["workspace_id"] == request["workspace_id"], "wrong event workspace")
            require(event["source_ids"] == sorted(payload["source_ids"]), "wrong event pair")
            require(event["event_id"] not in event_ids, "duplicate review event")
            event_ids.add(event["event_id"])
            revisions.append(event["revision"])
        require(revisions == sorted(set(revisions)), "unordered review history")
    elif operation in ("record.append", "proposal.submit", "review.apply", "gateway.review",
                       "review.record_event", "gateway.record_review_event"):
        check_snapshot(data["snapshot"])
        if not data["replayed"]:
            require(data["snapshot"]["revision"] == payload["expected_revision"] + 1,
                    "mutation must advance exactly one revision")
        if operation == 'record.append':
            require(data['object_id'] == payload['source']['id'], 'append receipt has wrong object ID')
            stored = next((s for s in data['snapshot']['sources'] if s['id'] == payload['source']['id']), None)
            require(stored is not None, 'append receipt lost the source')
            if 'record_graph' not in payload['source'] and 'record_graph' in stored:
                # Records may run its configured extractor (record_builder); every field
                # the caller sent must still be unchanged.
                stored = {k: v for k, v in stored.items() if k != 'record_graph'}
            require(stored == payload['source'], 'append receipt lost the source')
        elif operation in ("review.record_event", "gateway.record_review_event"):
            require(set(payload["source_ids"]) <= sources(data["snapshot"]).keys(), "unknown review pair")
        else:
            proposals = {p['id']:p for p in data['snapshot']['proposals']}
            require(data['object_id'] in proposals, 'receipt refers to absent proposal')
            if operation == 'proposal.submit':
                require(proposals[data['object_id']]['candidate'] == payload['candidate'], 'stored candidate differs')
                expected_status = 'informational' if payload['candidate']['kind'] == 'coexist' else 'pending'
                require(proposals[data['object_id']]['status'] == expected_status, 'submit cannot approve candidate')
            else:
                require(data['object_id'] == payload['proposal_id'], 'review changed a different proposal')
    elif operation == "relations.compare":
        snapshot = payload["snapshot"]
        require(data["snapshot_id"] == snapshot["id"], "comparison uses wrong snapshot")
        require(payload['incoming_source_id'] in sources(snapshot), "unknown incoming source")
        require(all(s in sources(snapshot) for s in payload['history_source_ids']), "unknown history source")
        from .relation_pairs import claim_parts, comparison_pairs, proposal_for
        expected = {pair['pair_id']: pair for pair, _ in comparison_pairs(payload)}
        rows = data['judgments']
        ids = [row['pair_id'] for row in rows]
        require(len(set(ids)) == len(ids) and set(ids) <= expected.keys(), 'Unknown or duplicate pair')
        for row in rows:
            for side in ('previous', 'incoming'):
                require(row[side] == claim_parts(expected[row['pair_id']], side), 'Changed claim anchor')
        missing = expected.keys() - set(ids)
        if response['status'] == 'ok':
            require(not missing, 'Missing claim-pair result')
        else:
            require(bool(rows), 'Partial comparison requires a valid judgment')
            failed = {e['item_id'] for e in response['errors'] if e['code'] in ('MODEL_OUTPUT_INVALID', 'MODEL_TIMEOUT')}
            require(failed == missing, 'Unaccounted claim-pair failure')
        proposals = [proposal_for(row, expected[row['pair_id']], payload)
                     for row in rows if row['kind'] != 'unrelated']
        require(data['candidates'] == proposals, 'Proposal differs from claim-pair judgment')
    elif operation == "history.search":
        snapshot = payload["snapshot"]
        available = sources(snapshot)
        require(data["snapshot_id"] == snapshot["id"], "wrong history snapshot")
        ids = [span["source_id"] for span in data["candidates"]]
        require(payload["incoming_source_id"] in available and payload["incoming_source_id"] not in ids, "invalid incoming source")
        require(len(ids) == len(set(ids)) <= payload["limit"], "invalid ranked history")
        for span in data["candidates"]:
            check_span(span, available)
    elif operation == "evidence.prepare":
        require(data["snapshot_id"] == payload["snapshot"]["id"], "preparation uses wrong snapshot")
        require(data["source_count"] == len(payload["snapshot"]["sources"]), "preparation lost sources")
        require(data["prepared_documents"] + data["reused_documents"] == data["source_count"], "incomplete prepared index")
    elif operation == "evidence.retrieve":
        check_bundle(data)
        require(data["snapshot"] == payload["snapshot"], "retrieval altered snapshot")
        require(data["query"] == payload["query"], "retrieval altered query")
        require(len(data["evidence"]) <= payload["max_evidence"], "retrieval exceeded budget")
        require((response['status'] == 'partial') == (data['coverage'] == 'incomplete'),
                'incomplete retrieval must be partial')
    elif operation == "answer.generate":
        check_answer(data, payload["bundle"])
    elif operation == "gateway.ask":
        check_answer(data["answer"], data["bundle"])
        require(data['bundle']['query'] == payload['query'], "gateway altered query")
        if payload['snapshot_id'] is not None:
            require(data['bundle']['snapshot']['id'] == payload['snapshot_id'], "gateway changed snapshot")
    elif operation == "gateway.ingest":
        check_snapshot(data['receipt']['snapshot'])
