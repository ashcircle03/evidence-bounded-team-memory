import json
from copy import deepcopy

import pytest

from team_memory.adapters.base import request
from team_memory.adapters.relations import RelationsAdapter
from team_memory.contracts.ports import CallContext
from team_memory.contracts.validation import ContractError, validate_exchange


def compare(tmp_path, kinds, *, history=('a',)):
    def source(sid):
        return dict(id=sid, owner='owner', speaker='speaker', observed_at='2026-01-01T00:00:00Z',
                    location='office', text='Claim ' + sid + '.')
    snapshot = dict(id='snapshot', revision=1, as_of='2026-01-01T00:00:00Z',
                    sources=[source(s) for s in (*history, 'b')], proposals=[])
    choices = iter(kinds)

    def generate(prompt, content):
        body = json.loads(content)
        if not prompt.startswith('Classify'):
            return '{}'
        pair, = body['pairs']
        labels = next(choices)
        return json.dumps(dict(relations=[dict(pair_id=pair['pair_id'], kind=k, reason='Evidence.') for k in labels]))

    adapter = RelationsAdapter('w', generate, snapshot_loader=lambda _: snapshot, cache_root=tmp_path)
    req = request('relations.compare', dict(snapshot=snapshot, incoming_source_id='b', history_source_ids=list(history)),
                  workspace_id='w', request_id='req')
    ctx = CallContext('w', 'tester', frozenset({'relations:compare'}))
    return req, adapter.handle(req, context=ctx)


@pytest.mark.parametrize('kind', ['unrelated', 'conflict', 'coexist'])
def test_projection_and_coverage(tmp_path, kind):
    req, response = compare(tmp_path, [[kind]])
    assert response['status'] == 'ok'
    row, = response['data']['judgments']
    assert row['kind'] == kind
    assert len(response['data']['candidates']) == int(kind != 'unrelated')
    for broken in ([], [row, row]):
        changed = deepcopy(response)
        changed['data']['judgments'] = broken
        with pytest.raises(ContractError):
            validate_exchange(req, changed)


@pytest.mark.parametrize('invalid', [[], ['conflict', 'unrelated']])
def test_missing_and_duplicate_model_rows(tmp_path, invalid):
    _, res = compare(tmp_path, [invalid])
    assert res['status'] == 'error'
    assert res['errors'][0]['code'] == 'MODEL_OUTPUT_INVALID'
    _, partial = compare(tmp_path, [invalid, ['unrelated']], history=('a', 'c'))
    assert partial['status'] == 'partial'
    assert len(partial['data']['judgments']) == 1


@pytest.mark.parametrize('citation, expected', [('Rule A', 'coexist'), ('invented', 'conflict')])
def test_conflict_recheck_requires_grounded_citations(citation, expected):
    from team_memory.review.claim_relation import classify
    from team_memory.review import relation_prompts as prompts

    pair = dict(pair_id='p', previous={'quote': 'Rule A applies indoors.'}, incoming={'quote': 'Rule A applies outdoors.'})
    documents = {s: [pair[s]['quote']] for s in ('previous', 'incoming')}
    replies = {
        prompts.FIRST: dict(relations=[dict(pair_id='p', kind='conflict', reason='Initial decision.')]),
        prompts.CONFLICT: dict(previous_quote=citation, incoming_quote='Rule A', previous_scope='indoors',
                               incoming_scope='outdoors', previous_context='', incoming_context='',
                               reason='Same rule under different conditions.', finding='distinct_conditions')
    }
    row = classify(lambda stage, _: json.dumps(replies[stage]), pair, documents)
    assert row['kind'] == expected
