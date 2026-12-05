"""Frozen N1 counterfactuals. Only the model's registry-need verdict is stubbed."""
import json
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from team_memory.answering import scope8
from team_memory.retrieval.official_history import retry_history
from team_memory.retrieval.stages import Trace


SITES = (("Maple", ("x", "y")), ("Juniper", ("p", "q")))
EVENTS = (
    (0, "capacity", "Ada", "approve"),
    (1, "capacity", "Noor", "approve"),
    (0, "interval", "Chao", "reject"),
    (0, "capacity", "Rio", "reject"),
)
QUESTIONS = (
    ("Who reviewed Maple capacity?", (1, 4)),
    ("How did the panel rule on capacity at Maple?", (1, 4)),
    ("How did the panel rule on capacity at Juniper?", (2,)),
    ("Who reviewed Maple interval?", (3,)),
    ("Who reviewed capacity?", (1, 2, 3, 4)),
)


def snapshot(events=EVENTS):
    sources = [
        dict(id=key, text=f"{site} capacity and interval", location=site)
        for site, keys in SITES for key in keys
    ]
    reviews = [
        dict(source_ids=list(SITES[index][1]), subject=subject, actor=actor,
             choice=choice, revision=i, at=f"2026-01-0{i}T00:00:00Z")
        for i, (index, subject, actor, choice) in enumerate(events, 1)
    ]
    return dict(id="current", sources=sources, review_events=reviews, revision=len(reviews))


def make_reader(required=True):
    result = json.dumps({"requires_registry": required})
    chat = Mock(return_value=SimpleNamespace(message=SimpleNamespace(content=result)))
    return SimpleNamespace(lock=RLock(), llm=SimpleNamespace(chat=chat))


def lookup(reader, data, question, *, present=None, room=1):
    return retry_history(reader, data, {"text": question}, [], room, present, Trace())


def test_only_retry_and_l1_source_binding_enabled():
    with scope8.trial("L1", {}):
        assert not scope8.retry_enabled()
        with scope8.trial("N1", {}):
            assert scope8.retry_enabled() and scope8.bound_sources()
            assert not any(scope8.enabled(i) for i in (1, 2, 3))
        assert not scope8.retry_enabled()
    assert not scope8.retry_enabled()


@pytest.mark.parametrize("question, revisions", QUESTIONS)
def test_ledger_scope_and_query_only_request(question, revisions):
    reader = make_reader()
    data = snapshot()
    with scope8.trial("N1", {}):
        ledger = lookup(reader, data, question)
        assert lookup(reader, data, question) is None
    reader.llm.chat.assert_called_once()
    messages = reader.llm.chat.call_args.args[0]
    assert json.loads(messages[-1].content) == {"question": {"text": question}}
    assert ledger["history_scope"]["snapshot_id"] == data["id"]
    record = json.loads(ledger["quote"])
    assert record["actions"] == [data["review_events"][i-1] for i in revisions]
    assert record["complete"] and record["through_revision"] == data["revision"]
    assert "operating value" in record["authority"]


@pytest.mark.parametrize("events, choice", [
    (EVENTS, "reject"),
    (EVENTS[:-1], "approve"),
    (EVENTS[::-1], "approve"),
])
def test_latest_visible_disposition(events, choice):
    with scope8.trial("N1", {}):
        ledger = lookup(make_reader(), snapshot(events), QUESTIONS[0][0])
    assert json.loads(ledger["quote"])["actions"][-1]["choice"] == choice


def test_operational_question_does_not_gain_review_as_evidence():
    reader = make_reader(required=False)
    with scope8.trial("N1", {}):
        assert lookup(reader, snapshot(), "Which capacity did Maple put into use?") is None
    reader.llm.chat.assert_called_once()


def test_existing_history_budget_empty_and_classifier_failure():
    reader = make_reader()
    reader.llm.chat.side_effect = TimeoutError
    audit = {}
    present = {"kind": "official_history"}
    question = QUESTIONS[0][0]
    with scope8.trial("N1", audit):
        assert lookup(reader, snapshot(), question, present=present) is present
        assert lookup(reader, snapshot(), question, room=0) is None
        assert lookup(reader, snapshot(()), question) is None
        reader.llm.chat.assert_not_called()
        assert lookup(reader, snapshot(), question) is None
        assert lookup(reader, snapshot(), question) is None
    reader.llm.chat.assert_called_once()
    assert audit["retrieval10"]["classification_failure"] == "TimeoutError"
