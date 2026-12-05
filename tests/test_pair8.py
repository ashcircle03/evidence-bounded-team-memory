from unittest.mock import patch

import pytest

from team_memory.answering.pair8 import Audit, Report, decide


@pytest.mark.parametrize('case', ['ok', 'unknown', 'missing', 'actual', 'mixed', 'duplicate',
                                  'changed', 'unsupported', 'irrelevant', 'absent'])
def test_records(case):
    docs, evidence, statements = [], [], []
    for i, value in enumerate(['3 m', '5 m'], 1):
        text = f'Height is {value}.'
        docs.append(dict(id=str(i), text=text, speaker=f'Observer {i}'))
        evidence.append(dict(id=f'e{i}', source_id=str(i), kind='source', start=0,
                             end=len(text), quote=text, conditions=[]))
        statements.append(dict(source=str(i), quote=text, value=value,
                               statement=f'Observer {i} reported {value}.'))
    bundle = dict(snapshot=dict(id='p', sources=docs, proposals=[]), evidence=evidence,
                  unresolved_proposal_ids=['p'], query=dict(text='What did each report?', conditions=[]))
    relations = [dict(proposal_id='p', relevance='relevant', supporting_evidence_ids=['e1', 'e2'])]
    if case == 'unknown':
        relations[0]['relevance'] = 'uncertain'
    if case in ('missing', 'absent'):
        relations.clear()
    if case == 'absent':
        bundle['unresolved_proposal_ids'] = []
    if case == 'irrelevant':
        relations[0]['relevance'] = 'irrelevant'
    if case == 'duplicate':
        statements[1] = statements[0]
    if case == 'changed':
        docs[0]['text'] = 'changed'
    if case == 'unsupported':
        statements[0]['value'] = '9 m'
    row = Report(intent='actual_value' if case == 'actual' else 'record_reports', statements=statements)
    check = Audit(explicitly_requests_multiple_reports=True, attribution_and_context_correct=True,
                  no_actual_value_or_resolution_requested=case != 'mixed', complete_and_supported=True)
    with patch('team_memory.answering.pair8._ask', side_effect=[row, check]), patch(
            'team_memory.answering.pair8.compare') as compare:
        result = decide(None, bundle, {}, relations)
        if case in ('irrelevant', 'absent'):
            assert result is compare.return_value
            assert compare.call_args.args[1]['unresolved_proposal_ids'] == []
            assert bundle['unresolved_proposal_ids'] == ([] if case == 'absent' else ['p'])
        elif case == 'ok':
            answer, errors = result
            assert not errors
            assert [c['evidence_ids'] for c in answer['claims']] == [['e1'], ['e2']]
        else:
            assert result is None
