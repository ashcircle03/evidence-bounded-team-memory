from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from team_memory.answering import evidence_first, scope8, source_readback


@pytest.mark.parametrize('profile,label,expected', [
    (None, 'irrelevant', (False, False)),
    ('K1', 'irrelevant', (False, False)),
    ('K2', 'irrelevant', (True, False)),
    ('K3', 'irrelevant', (False, True)),
    ('K7', 'irrelevant', (True, True)),
    ('K7', 'uncertain', (False, False)),
    ('K7', 'relevant', (False, False)),
    ('K7', None, (False, False)),
    ('K6', 'relevant', (True, True)),
    (None, 'empty', (True, True)),
])
def test_gate_calls(profile, label, expected):
    ids = [] if label == 'empty' else ['p']
    bundle = dict(query=dict(text='When?'), unresolved_proposal_ids=ids,
                  evidence=[dict(kind='source', id='s', source_id='s', start=0,
                                 end=4, quote='noon', conditions=[])])
    audit = dict(relations=[dict(proposal_id='p', relevance=label)] if label else [])
    llm = MagicMock()
    llm.model_copy.return_value = llm
    llm.chat.return_value.message.content = '{}'
    reader = SimpleNamespace(llm=llm)
    with scope8.trial(profile, audit) if profile else nullcontext():
        evidence_first.assess(reader, bundle, {})
        assessed = llm.chat.called
        llm.reset_mock()
        source_readback.review(reader, bundle, dict(outcome='answered'), {}, rewrite=True)
        assert (assessed, llm.chat.called) == expected
    assert bundle['unresolved_proposal_ids'] == ([] if label == 'empty' else ['p'])
