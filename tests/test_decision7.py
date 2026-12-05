import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from team_memory.answering.decision7 import decide


@pytest.mark.parametrize('case', ['adopted', 'deferred', 'ordinary', 'uncertain', 'missing',
                                  'wrong_value', 'bad_span', 'bad_scope', 'bad_quote',
                                  'reported', 'wrong_intent', 'reversal', 'invalid'])
def test_decision(case):
    text = 'The council selected pine.' if case != 'deferred' else 'The council postponed selection.'
    evidence = dict(kind='source', id='e', source_id='s', start=0, end=len(text),
                    quote=text, conditions=['west'])
    bundle = dict(query=dict(text='What did the council choose?', conditions=['west']),
                  snapshot=dict(id='snap', sources=[dict(id='s', text=text)], proposals=[]),
                  evidence=[evidence])
    row = dict(status='adopted', source='1', quote=text, value='pine', answer=text)
    check = dict(decision_requested=case != 'wrong_intent', status_supported=case != 'reported',
                 scope_and_time_match=case != 'reversal', fully_grounded=True)
    if case in ('ordinary', 'uncertain', 'missing'):
        row = dict(status=case, source='', quote='', value='', answer='')
        evidence['quote'] = bundle['snapshot']['sources'][0]['text'] = 'Pine was proposed.'
        evidence['end'] = len(evidence['quote'])
    elif case == 'deferred':
        row.update(status=case, value='')
    elif case == 'wrong_value':
        row.update(value='oak')
    elif case == 'bad_span':
        evidence['start'] = 1
    elif case == 'bad_scope':
        evidence['conditions'] = []
    elif case == 'bad_quote':
        row.update(quote='They chose pine.')
    elif case == 'invalid':
        row = {}
    reader = SimpleNamespace(llm=Mock())
    reader.llm.chat.side_effect = [SimpleNamespace(message=SimpleNamespace(content=json.dumps(x)))
                                   for x in (row, check)]
    result = decide(reader, bundle, {})
    if case in ('adopted', 'deferred'):
        assert result[0]['original_text'] == text + ' [1]'
    elif case == 'missing':
        assert result[0]['outcome'] == 'abstained' and not result[0]['claims']
    else:
        assert result is None
