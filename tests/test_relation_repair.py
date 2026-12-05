import json

import pytest

from team_memory.adapters.relations import repair_enabled, _repairs
from team_memory.review.claim_relation import classify

PID = 'p:0123456789abcdef12345678'
TYPO = PID[:-1] + '9'


def run(raw, log=None, retry=None):
    pair = dict(pair_id=PID, previous=dict(quote='a'), incoming=dict(quote='b'))
    seen = []
    def generate(prompt, body, **kwargs):
        if kwargs:
            assert not seen
            seen.append(kwargs)
            fmt = kwargs['response_format']
            assert fmt['type'] == 'json_schema'
            props = fmt['json_schema']['schema']['properties']['relations']['items']['properties']
            assert props['pair_id']['enum'] == [PID]
            assert set(props['kind']['enum']) == {'conflict','coexist','unrelated'}
            return retry if retry is not None else raw
        return raw
    return classify(generate, pair, dict(previous=['a'], incoming=['b']), repairs=log)


def response(pid=PID, kind='unrelated'):
    return json.dumps(dict(relations=[dict(pair_id=pid, kind=kind, reason='because')]))


@pytest.mark.parametrize('raw', [
    response(TYPO), response().replace('because', r"it\'s different"),
    response().replace('because', 'a" and "b" are different'),
])
def test_opt_in_and_audit(raw):
    with pytest.raises(ValueError):
        run(raw)
    with repair_enabled() as log:
        assert _repairs.get() is log
        assert run(raw, log, response())['pair_id'] == PID
        assert len(log) == 1
    assert _repairs.get() is None


@pytest.mark.parametrize('raw', [
    response('p:' + '9'*24), response(TYPO, 'invalid'), response()[:-1],
    response().replace('because', 'a", "kind": "conflict'),
    response().replace('because', r'bad\x'), response().replace('because', ''),
    response().replace('because', 'a" and "b" are different').replace(PID, TYPO),
])
def test_ambiguous_invalid_or_multiple_faults_rejected(raw):
    log = []
    with pytest.raises(ValueError):
        run(raw, log)
    assert len(log) <= 1 and all(r["final_kind"] is None for r in log)


def test_nearby_other_inventory_id_is_never_corrected():
    with pytest.raises(ValueError):
        run(response(TYPO), [], response(TYPO))


@pytest.mark.parametrize('kind', ['conflict', 'coexist', 'unrelated'])
def test_preserve_kind_and_recheck(kind):
    log = []
    assert run(response(TYPO, kind), log, response(PID, kind)) == run(response(PID, kind))
    assert log[0]['kind'] == kind

def test_new_verdict_is_audited_and_no_retries_for_valid_rows():
    log = []
    assert run(response(), log, response(TYPO))['kind'] == 'unrelated'
    assert not log
    result = run(response(TYPO, 'conflict'), log, response())
    assert result['kind'] == 'unrelated'
    assert log[0]['changed'] and log[0]['final_kind'] == 'unrelated'
