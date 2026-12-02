from copy import deepcopy

import pytest

from team_memory.answering.year_answer import year_answer
from team_memory.contracts.validation import ContractError, check_answer, render_state


@pytest.fixture
def dynasty_bundle():
    text = "The Vale project lasted 31 years (1890–1920)."
    metadata = dict(location="archive", owner="team", speaker="clerk", observed_at="2025-01-01T00:00:00Z")
    sources = [dict(id=sid, text=text, **metadata) for sid in ("first", "second")]
    left, right = [dict(source_id=s["id"], start=0, end=len(text), quote=text) for s in sources]
    proposal = dict(id="p", reviewer="team", status="pending", effect="none", decided_at=None,
                    candidate=dict(kind="conflict", previous=left, incoming=right, previous_assertion=None,
                                   incoming_assertion=None, reason="Duration under review"))
    snapshot = dict(id="snap", as_of=metadata["observed_at"], revision=1, sources=sources, proposals=[proposal])
    state = render_state(proposal, snapshot["id"])
    evidence = [dict(id="e1", kind="source", state_record=None, conditions=[], **metadata, **left),
                dict(id="e2", kind="review_state", source_id=None, quote=state, start=0, end=len(state),
                     speaker=None, owner=None, observed_at=None, location=None, conditions=[],
                     state_record=dict(snapshot_id="snap", proposal_id="p", text=state))]
    return dict(coverage="hits", snapshot=snapshot, evidence=evidence, unresolved_proposal_ids=["p"],
                query=dict(text="Did the Vale project last more than 30 years?", conditions=[],
                           time_scope="current", as_of=None))


def test_same_source_claims_preserve_review_and_validate(dynasty_bundle):
    answer = year_answer(dynasty_bundle)
    check_answer(answer, dynasty_bundle)
    reported, derived, review = answer['claims']
    assert reported['evidence_ids'] == derived['evidence_ids']
    assert reported['alternative_group'] == derived['alternative_group'] == dynasty_bundle['unresolved_proposal_ids'][0]
    assert review['kind'] == 'state' and 'pending' in review['text']
    altered = deepcopy(answer)
    for claim in altered['claims'][:2]:
        claim['alternative_group'] = 'invented'
    with pytest.raises(ContractError):
        check_answer(altered, dynasty_bundle)


def test_source_only_conflict_and_scope_guards(dynasty_bundle):
    dynasty_bundle['snapshot']['proposals'] = []
    dynasty_bundle['unresolved_proposal_ids'] = []
    dynasty_bundle['evidence'] = [e for e in dynasty_bundle['evidence'] if e['kind'] == 'source']
    answer = year_answer(dynasty_bundle)
    assert len(answer['claims']) == 2 and all(c['alternative_group'] is None for c in answer['claims'])
    check_answer(answer, dynasty_bundle)
    dynasty_bundle['query']['time_scope'] = 'historical'
    assert year_answer(dynasty_bundle) is None
