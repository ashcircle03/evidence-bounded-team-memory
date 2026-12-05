import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from team_memory.answering.pipeline import _issue, final_validation, validate_returned
from team_memory.answering.applicability import review_applicability


def fixture():
    reader = SimpleNamespace(llm=Mock())
    bundle = dict(query={}, evidence=[dict(id='s', kind='source', quote='Blue')])
    answer = dict(outcome='answered', original_text='Blue [1]', claims=[
        dict(id='c1', text='Blue [1]', evidence_ids=['s'], answer_span=dict(start=0, end=8))])
    errors = [_issue('UNSUPPORTED_CLAIM', 'Legacy reader reports incomplete or unverified attribution')]
    return reader, bundle, answer, errors


def response(payload):
    return SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))


@pytest.mark.parametrize('supported,quote,clear', [(True,'Blue',True),(False,'Blue',False),(True,'Red',False)])
def test_final(supported, quote, clear):
    reader, bundle, answer, errors = fixture()
    reader.llm.chat.return_value = response(dict(checks=[dict(claim_id='c1', supported=supported,
        premises=[dict(evidence_id='s', quote=quote)])]))
    with final_validation():
        assert validate_returned(reader,bundle,answer,errors,dict(stage_failures=['review'])) == errors
        assert validate_returned(reader,bundle,answer,errors,{}) == ([] if clear else errors)
    assert validate_returned(reader,bundle,answer,errors,{}) == errors
    assert reader.llm.chat.call_count == 1


@pytest.mark.parametrize('success', [True, False])
def test_retry(success):
    reader, bundle, answer, errors = fixture()
    reader.llm.chat.side_effect = [response({}),response(dict(verdict='keep',claims=[],reason='ok') if success else {})]
    with final_validation():
        _, remaining = review_applicability(reader,bundle,answer,errors,{})
    assert reader.llm.chat.call_count == 2
    assert remaining == errors if success else remaining[-1]['code'] == 'REVIEW_INCOMPLETE'


def test_grounding_retry():
    from team_memory.answering.grounding import repair_grounding
    reader, bundle, answer, errors = fixture()
    bundle.update(snapshot=dict(proposals=[]), unresolved_proposal_ids=[])
    bundle['query']['conditions'] = ['test']
    bundle['evidence'][0].update(conditions=[], speaker=None, observed_at=None)
    reader.llm.chat.side_effect = [response({}), response(dict(outcome='keep', claims=[], reason='ok'))]
    result = {}
    with final_validation():
        assert repair_grounding(reader,bundle,result,answer,errors,check_scope=True) == (answer,errors)
    assert 'grounding_retry' in result
    assert reader.llm.chat.call_count == 2


def test_strict_deferral_veto_is_scoped():
    from team_memory.answering.pipeline import strict_validation

    reader, bundle, answer, errors = fixture()
    quote = 'The committee deferred the vote.'
    bundle['evidence'][0]['quote'] = quote
    text = 'The decision is unclear [1]'
    answer['original_text'] = text
    answer['claims'][0].update(text=text, answer_span=dict(start=0, end=len(text)))
    reader.llm.chat.return_value = response(dict(checks=[dict(
        claim_id='c1', supported=True, meaning='contradiction', premises=[dict(evidence_id='s', quote=quote)])]))
    with final_validation():
        with strict_validation():
            assert validate_returned(reader, bundle, answer, errors, {}) == errors
        assert validate_returned(reader, bundle, answer, errors, {}) == []


@pytest.mark.parametrize('meaning,clear', [('entailed', True), ('insufficient', False), ('contradiction', False)])
def test_j7_isolated_retry(meaning, clear):
    from team_memory.answering.pipeline import j7_validation

    reader, bundle, answer, errors = fixture()
    bundle['evidence'].append(dict(id='second', kind='source', quote='Green'))
    answer['original_text'] += ' Green [2]'
    answer['claims'].append(dict(id='c2', text=' Green [2]', evidence_ids=['second'],
                                 answer_span=dict(start=8, end=18)))
    first = dict(claim_id='c1', supported=True, meaning='entailed',
                 premises=[dict(evidence_id='s', quote='Blue')])
    second = dict(claim_id='c2', supported=True, meaning=meaning,
                  premises=[dict(evidence_id='second', quote='Green')])
    reader.llm.chat.side_effect = [response(dict(checks=[first])), response({}), response(dict(checks=[second]))]
    with j7_validation():
        assert validate_returned(reader, bundle, answer, errors, {}) == ([] if clear else errors)
    calls = reader.llm.chat.call_args_list
    assert len(calls) == 3
    assert 'Green' not in calls[0].args[0][1].content
    assert all('Blue' not in call.args[0][1].content for call in calls[1:])
    assert validate_returned(reader, bundle, answer, errors, {}) == errors
