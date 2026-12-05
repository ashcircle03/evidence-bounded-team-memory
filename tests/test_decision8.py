import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from team_memory.answering.decision8 import decide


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
    check = dict(no_competing_decision=True, independent_of_disputed_observations=True, decision_requested=case != 'wrong_intent', status_supported=case != 'reported',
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
    result = decide(reader, bundle, {}, [])
    if case in ('adopted', 'deferred'):
        assert result[0]['original_text'] == text + ' [1]'
    elif case == 'missing':
        assert result[0]['outcome'] == 'abstained' and not result[0]['claims']
    else:
        assert result is None


@pytest.mark.parametrize('case', ['observation', 'competing', 'malformed', 'approval'])
def test_registry_and_dispute(case):
    texts = ['Council selected pine.', 'Oak measured higher.']
    if case == 'competing':
        texts[1] = 'Council selected oak.'
    sources = [dict(id=str(i), text=t) for i, t in enumerate(texts)]
    evidence = [dict(kind='official_history', id='h', quote='Correction approved.')]
    evidence.extend(dict(kind='source', id=s['id'], source_id=s['id'], start=0,
                         end=len(s['text']), quote=s['text'], conditions=[]) for s in sources)
    bundle = dict(query=dict(text='What was chosen?', conditions=[]),
                  snapshot=dict(id='snap', sources=sources, proposals=[]),
                  unresolved_proposal_ids=['p'], evidence=evidence)
    relations = [dict(proposal_id='p', relevance='relevant', reason='same subject',
                      supporting_evidence_ids=['0', '1'])]
    if case == 'malformed':
        relations.clear()
    row = dict(status='adopted', source='2', quote=texts[0], value='pine', answer=texts[0])
    check = dict(no_competing_decision=case != 'competing',
                 independent_of_disputed_observations=True, decision_requested=case != 'approval',
                 status_supported=True, scope_and_time_match=True, fully_grounded=True)
    reader = SimpleNamespace(llm=Mock())
    reader.llm.chat.side_effect = [SimpleNamespace(message=SimpleNamespace(content=json.dumps(x)))
                                   for x in (row, check)]
    result = decide(reader, bundle, {}, relations)
    if case == 'observation':
        assert result[0]['original_text'] == texts[0] + ' [2]'
    else:
        assert result is None
