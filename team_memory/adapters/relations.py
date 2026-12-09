"""Read-only classification over the snapshot's fixed claim-pair inventory."""
from team_memory.contracts.relation_pairs import claim_parts, comparison_pairs, proposal_for
from team_memory.contracts.validation import check_snapshot, check_span
from team_memory.review.claim_relation import classify
from team_memory.storage.objects import Store
from team_memory.review.state import view
from team_memory.review import managed_comparison
from .base import Adapter, Failure, issue
from .legacy import FrozenStore, envelope, native_objects


class RelationsAdapter(Adapter):
    module = 'relations'
    capabilities = {'relations.compare': 'relations:compare'}

    def __init__(self, workspace_id, generate, *, snapshot_loader, cache_root):
        super().__init__(workspace_id)
        self.generate = generate
        self.snapshot_loader = snapshot_loader
        self.diagnostics = Store(cache_root)

    def execute(self, operation, payload, context):
        snapshot = payload['snapshot']
        check_snapshot(snapshot)
        self.verify_snapshot(snapshot)
        sources = {s['id']: s for s in snapshot['sources']}
        if 'history_spans' in payload:
            spans = payload['history_spans']
            if [s['source_id'] for s in spans] != payload['history_source_ids']:
                raise Failure('INVALID_INPUT', 'History spans must follow ranked source IDs')
            for span in spans:
                check_span(span, sources)

        whole_context = managed_comparison.whole_context()
        if whole_context is not None:
            from team_memory.review.whole import compare
            audit, manager = whole_context
            try:
                result = compare(self.generate, payload, sources, audit, manager)
            except TimeoutError as exc:
                raise Failure('MODEL_TIMEOUT', 'Document comparison timed out') from exc
            except Exception as exc:
                raise Failure('MODEL_OUTPUT_INVALID', 'Invalid document comparison') from exc
            self.diagnostics.put('comparison_diagnostics', dict(result=result, whole=audit, errors=[]))
            return result, []

        result = dict(snapshot_id=snapshot['id'], judgments=[], candidates=[])
        errors = []
        prior = None

        def full_context(body, pair):
            nonlocal prior
            if prior is None:
                prior = view(FrozenStore(self.diagnostics.root, native_objects(snapshot)),
                             visible=payload['history_source_ids'])
            old_id = pair['previous']['source_id']
            new_id = pair['incoming']['source_id']
            old = next(s for s in prior['sources'] if s['id'] == old_id)
            new = dict(id=new_id, **envelope(sources[new_id]))
            result = {}
            for key, record in [('earlier', old), ('incoming', new)]:
                source = dict(record['source'])
                source.pop('text')
                source.update(body[key]['source'])
                result[key] = dict(record, source=source)
            result['earlier_relations'] = [r for r in prior['relations'] if old_id in
                                           (r['previous']['source_id'], r['incoming']['source_id'])]
            result['pairs'] = [dict(pair, **{s: dict(pair[s], quote=body['pairs'][0][s]['quote'])
                                             for s in ('previous', 'incoming')})]
            return result

        try:
            for pair, docs in comparison_pairs(payload):
                key = pair['pair_id']
                selected = {'pair_id': key}
                for side in ('previous', 'incoming'):
                    parts = claim_parts(pair, side)
                    selected[side] = {'quote': ' '.join(p['quote'] for p in parts)}
                try:
                    def baseline():
                        return classify(self.generate, selected, docs, full_context=lambda body: full_context(body, pair))
                    row = managed_comparison.compare(self.generate, selected, docs, baseline)
                except TimeoutError:
                    errors.append(issue('MODEL_TIMEOUT', 'Comparison timed out', key))
                    continue
                except Exception:
                    errors.append(issue('MODEL_OUTPUT_INVALID', 'No valid comparison for claim pair', key))
                    continue
                result['judgments'].append(dict(row, previous=claim_parts(pair, 'previous'), incoming=claim_parts(pair, 'incoming')))
                if row['kind'] != 'unrelated':
                    result['candidates'].append(proposal_for(row, pair, payload))
        except (LookupError, ImportError) as exc:
            raise Failure('IO_FAILURE', 'Sentence tokenizer unavailable') from exc
        if errors and not result['judgments']:
            first = errors[0]
            raise Failure(first['code'], first['message'], item_id=first['item_id'])
        try:
            self.diagnostics.put('comparison_diagnostics', dict(result=result, errors=errors))
        except OSError:
            if not result['judgments']:
                raise Failure('IO_FAILURE', 'Comparison diagnostic persistence failed')
            errors.append(issue('IO_FAILURE', 'Comparison diagnostic persistence failed'))
        return result, errors
