"""Classify one fixed pair, with source-local evidence and grounded rechecks."""
import json
import re

from . import relation_prompts as prompts

SIDES = (('previous', 'earlier'), ('incoming', 'incoming'))
LABELS = ('conflict', 'coexist', 'unrelated')
REFERENCE = re.compile(r'^(?:(?:on|in|at|during|under|after|before|for|from|with|within|outside)\s+)?(?:it|its|they|their|there|then|this|that|these|those|such|the same|the former|the latter)\b', re.I)
DECISION = re.compile(r'\b(?:plan|decid\w*|postpon\w*|reject\w*|withheld|suspend\w*|disabled)\b', re.I)
CAUSE = re.compile(r'\b(?:because|due to|on account of|the reason|in order to)\b', re.I)


def unique_fields(items):
    fields = dict(items)
    if len(fields) != len(items):
        raise ValueError('Duplicate JSON field')
    return fields


def object_response(generate, prompt, body):
    if any('claim_context' in pair.get(side, {}) for pair in body.get('pairs', [body]) for side, _ in SIDES):
        prompt += ("\nUse claim_context to interpret the selected quote within its own claim. "
                   "Apply its scope and read same_claim_assertions together when they jointly "
                   "express a comparison or complete a statement. Keep the selected quote as "
                   "the anchor. Do not transfer a companion assertion to a different subject.")
    raw = generate(prompt, json.dumps(body, ensure_ascii=False)).strip()
    if raw.startswith('```'):
        raw = raw.partition('\n')[2].rsplit('```', 1)[0]
    obj = json.loads(raw, object_pairs_hook=unique_fields)
    if not isinstance(obj, dict):
        raise ValueError('Expected a JSON object')
    return obj


def local_inputs(pair, documents):
    plain = {'pairs': [pair]}
    full = {}
    antecedents = {}
    needs_rationale = False
    for side, env in SIDES:
        sentences = documents[side]
        numbered = [dict(id=i, text=t) for i, t in enumerate(sentences)]
        full[env] = {'source': {'sentences': numbered}}
        quote = pair[side]['quote']
        anchors = [i for i, text in enumerate(sentences) if quote in text]
        if len(anchors) == 1 and DECISION.search(quote) and not CAUSE.search(quote):
            i = anchors[0]
            needs_rationale |= any(CAUSE.search(sentences[j]) for j in (i-1, i+1) if 0 <= j < len(sentences))
        if REFERENCE.search(quote) and sentences.count(quote) == 1:
            i = sentences.index(quote)
            if i:
                antecedents[env] = numbered[i-1]
    full.update(plain)
    if needs_rationale:
        antecedents.clear()
    first = full if needs_rationale else plain
    enhanced = dict(first)
    for env, sentence in antecedents.items():
        if env not in enhanced:
            enhanced[env] = {'source': {'sentences': [sentence]}}
    return first, enhanced, antecedents


def grounded(obj, body, stage):
    conflict = stage == prompts.CONFLICT
    parts = ('quote', 'scope', 'context') if conflict else ('subject', 'attribute', 'quote')
    if stage == prompts.CONTEXT_LINK:
        parts += ('context',)
    keys = {f'{side}_{part}' for side, _ in SIDES for part in parts}
    if set(obj) != keys | {'reason', 'finding'}:
        return False
    if any(not isinstance(v, str) or not (v.strip() or k.endswith('_context') and v == '') for k, v in obj.items()):
        return False
    for side, env in SIDES:
        if obj[side+'_quote'] not in body['pairs'][0][side]['quote']:
            return False
        excerpt = obj.get(side+'_context')
        sentences = body.get(env, {}).get('source', {}).get('sentences', [])
        if excerpt and not any((excerpt == s['text'] if conflict else excerpt in s['text']) for s in sentences):
            return False
    return True


def comparison_format(pair_id):
    row = dict(type='object', additionalProperties=False, required=['pair_id', 'kind', 'reason'],
               properties=dict(pair_id=dict(type='string', enum=[pair_id]),
                               kind=dict(type='string', enum=list(LABELS)),
                               reason=dict(type='string', minLength=1)))
    schema = dict(type='object', additionalProperties=False, required=['relations'],
                  properties=dict(relations=dict(type='array', minItems=1, maxItems=1, items=row)))
    return dict(type='json_schema', json_schema=dict(name='comparison', schema=schema))


def validated_row(obj):
    rows = obj.get('relations')
    if set(obj) != {'relations'} or not isinstance(rows, list) or len(rows) != 1:
        raise ValueError('Expected exactly one result for the supplied claim pair')
    row = rows[0]
    if (not isinstance(row, dict) or set(row) != {'pair_id', 'kind', 'reason'}
            or row['kind'] not in LABELS
            or not isinstance(row['reason'], str) or not row['reason'].strip()):
        raise ValueError('Invalid claim-pair result')
    return row


def first_result(generate, body, pair_id, repairs):
    try:
        row = validated_row(object_response(generate, prompts.FIRST, body))
    except json.JSONDecodeError as exc:
        if repairs is None:
            raise
        # For audit only. A malformed response never supplies a judgment.
        labels = re.findall(r'"kind"\s*:\s*"(\w+)"', exc.doc[:exc.pos])
        original = labels[0] if len(labels) == 1 and labels[0] in LABELS else None
        failure = 'malformed_json'
    else:
        if row['pair_id'] == pair_id:
            return row
        if repairs is None:
            raise ValueError('Invalid claim-pair result')
        original = row['kind']
        failure = 'id_mismatch'

    audit = dict(pair_id=pair_id, repair=failure, original_kind=original,
                 kind=None, changed=None, final_kind=None)
    repairs.append(audit)

    def constrained(prompt, content):
        return generate(prompt, content, response_format=comparison_format(pair_id))

    row = validated_row(object_response(constrained, prompts.FIRST, body))
    if row['pair_id'] != pair_id:
        raise ValueError('Invalid claim-pair result')
    audit.update(kind=row['kind'], changed=None if original is None else original != row['kind'])
    return row


def classify(generate, pair, documents, *, full_context=None, repairs=None):
    first, enhanced, antecedents = local_inputs(pair, documents)
    if 'earlier' in first and full_context is not None:
        first = enhanced = full_context(first)
    offset = len(repairs) if repairs is not None else 0
    row = first_result(generate, first, pair['pair_id'], repairs)
    result = refine(generate, pair, row, first, enhanced, antecedents)
    if repairs is not None and len(repairs) > offset:
        repairs[offset]['final_kind'] = result['kind']
    return result


def refine(generate, pair, row, first, enhanced, antecedents):
    def recheck(stage, body):
        try:
            return object_response(generate, stage, body)
        except (TypeError, AttributeError, ValueError):
            return {}

    def changed(kind, obj):
        return dict(pair_id=row['pair_id'], kind=kind, reason=obj['reason'])

    if row['kind'] == 'conflict':
        found = recheck(prompts.CONFLICT, enhanced)
        if grounded(found, enhanced, prompts.CONFLICT) and found['finding'] in ('restatement', 'distinct_conditions', 'decision_premise'):
            return changed('coexist', found)
    if row['kind'] == 'coexist':
        link = recheck(prompts.LINK, first)
        if set(link) == {'linked', 'reason'} and link['linked'] == 'no' and isinstance(link['reason'], str) and link['reason'].strip():
            found = recheck(prompts.CONFIRM, enhanced)
            if grounded(found, enhanced, prompts.CONFIRM) and found['finding'] == 'unlinked':
                return changed('unrelated', found)
        for side, env in SIDES:
            if env not in antecedents:
                continue
            assertion = pair[side]['quote']
            preceding = antecedents[env]['text']
            ref = recheck(prompts.REFERENCE, dict(preceding=preceding, assertion=assertion))
            if (set(ref) == {'expression', 'antecedent', 'status'} and ref['status'] == 'resolved'
                    and all(isinstance(ref[k], str) and ref[k].strip() and ref[k] in source
                            for k, source in [('expression', assertion), ('antecedent', preceding)])):
                enhanced[env]['reference_resolution'] = {k: ref[k] for k in ('expression', 'antecedent')}
        if antecedents:
            found = recheck(prompts.CONTEXT_LINK, enhanced)
            if grounded(found, enhanced, prompts.CONTEXT_LINK) and found['finding'] == 'unlinked':
                return changed('unrelated', found)
    return row
