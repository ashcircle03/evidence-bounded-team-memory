"""Answering port: routes a fixed evidence bundle through team_memory.answering.

The steps live in answering/pipeline.py; this port checks the snapshot,
builds the reader, maps failures to contract errors and persists diagnostics.
Sentence-local citation ownership is mechanical, not a new semantic verifier.
Uncited text stays in private diagnostics, never receives fabricated evidence.
"""
from copy import deepcopy
from team_memory.storage.objects import Store
from team_memory.answering.applicability import review_applicability
from team_memory.answering.answer_review import review_answer
from team_memory.answering.scoped import public_answer
from team_memory.answering.grounding import repair_grounding
from team_memory.answering.pipeline import validate_returned,evidence_problem,use_scoped,run_strategies,claims_from_result
from .base import Adapter,Failure,issue
from .reader_bridge import reader_for,witnesses_from,context_from,query_text,claim_views


class AnsweringAdapter(Adapter):
    module='answering'
    capabilities={'answer.generate':'answer:generate'}

    def __init__(self,workspace_id,reader_factory,cache_root,*,snapshot_loader):
        super().__init__(workspace_id);self.factory=reader_factory;self.cache_root=cache_root;self.snapshot_loader=snapshot_loader
        self.diagnostics=Store(cache_root)

    def execute(self,operation,payload,context):
        answer, errors = self._generate(operation, payload, context)
        from team_memory.answering import scope8
        if scope8.enabled(3) and answer.get('claims'):
            from team_memory.answering.time10 import check
            bundle = payload['bundle']
            reader = reader_for(self.factory, self.cache_root, bundle['snapshot'])
            with reader.lock:
                answer = check(reader, bundle, answer, scope8.audit10())
        return answer, errors

    def _generate(self,operation,payload,context):
        bundle=payload['bundle'];witnesses=witnesses_from(bundle);self.verify_snapshot(bundle['snapshot'])
        if bundle['query']['time_scope']=='historical':raise Failure('TIME_SCOPE_UNAVAILABLE','Historical state is not supported by this bridge')
        answer=dict(snapshot_id=bundle['snapshot']['id'],outcome='abstained',claims=[],reason='No retrieved evidence supports an answer.')
        if not witnesses:return answer,[]
        if bundle['coverage']=='incomplete':
            answer['reason']='Evidence bundle is incomplete; no answer generated.'
            return answer,[issue('BUDGET_EXCEEDED','Retrieve a complete evidence bundle before generation')]
        from . import ablation
        mode = ablation.current_mode()
        if mode:
            if mode in ('A2','A4') and bundle.get('unresolved_proposal_ids'):
                raise Failure('EVIDENCE_INVALID','Unexpected proposal identifiers')
            ablation.check_evidence(bundle['evidence'], mode)
            bundle = dict(bundle, snapshot=ablation.query_view(bundle['snapshot'], mode))
        problem=evidence_problem(bundle)
        if problem:
            answer['reason']=problem[0]
            return answer,[problem[1]]
        reader=reader_for(self.factory,self.cache_root,bundle['snapshot'])
        question=query_text(bundle['query']);review=context_from(bundle,reader)
        try:
            with reader.lock:
                features = getattr(reader, 'quality_features', ())
                def reviewed_adoption(answer):
                    if 'adoption_guard' in features:
                        from team_memory.answering.adoption_guard import guard_adoption
                        return guard_adoption(bundle, answer)
                    return answer

                from team_memory.answering import scope8
                scope8.prepare(reader,bundle)
                from team_memory.answering.candidates import try7
                audit7 = {}
                chosen = try7(reader, bundle, audit7)
                if chosen is not None:
                    checked, errors = chosen
                    checked = reviewed_adoption(checked)
                    errors = validate_returned(reader, bundle, checked, errors, audit7)
                    try:
                        self.diagnostics.put('answer_diagnostics', dict(bundle=bundle, routing=audit7,
                                             final_answer=checked, issues=errors))
                    except OSError:
                        errors = errors + [issue('IO_FAILURE','Answer diagnostics unavailable')]
                    return checked, errors
                from team_memory.answering.routing import route
                if route() in (None, 'official') and 'official_review' in features:
                    from team_memory.answering.official_review import activates, assess_official
                    if activates(bundle):
                        audit = {}
                        try:
                            checked = assess_official(reader, bundle, audit)
                        finally:
                            try:
                                self.diagnostics.put('answer_diagnostics', dict(bundle=bundle, official_review=audit,
                                                     final_answer=audit.get('final_answer')))
                            except OSError:
                                audit['persistence_failure'] = True
                        if checked is not None:
                            errors = ([issue('IO_FAILURE','Answer preserved but diagnostic persistence failed')]
                                      if audit.get('persistence_failure') else [])
                            if audit.get('error_code'):
                                errors.append(issue(audit['error_code'], 'Official review could not verify the answer'))
                            return checked, errors

                extra=scope8.special(reader,bundle)
                if extra is not None:
                    answer8, errors8 = extra
                    return reviewed_adoption(answer8), errors8
                from team_memory.answering.candidates import specialized
                routing = {}
                answer_candidate = specialized(reader, bundle, routing)
                if answer_candidate is not None:
                    checked, errors = answer_candidate
                    try:
                        self.diagnostics.put('answer_diagnostics', dict(bundle=bundle, routing=routing,
                                             final_answer=checked, issues=errors))
                    except OSError:
                        errors = errors + [issue('IO_FAILURE','Answer preserved but diagnostic persistence failed')]
                    return checked, errors

                if route() in (None, 'official') and 'history_answer' in features:
                    from team_memory.answering.history import answer_from_history
                    history = answer_from_history(bundle)
                    if history is not None:
                        history = reviewed_adoption(history)
                        try:
                            self.diagnostics.put('answer_diagnostics',dict(bundle=bundle,history_answer=history))
                        except OSError:
                            return history,[issue('IO_FAILURE','Answer preserved but diagnostic persistence failed')]
                        return history,[]
                assessment = {}
                if 'evidence_gate' in features or 'evidence_writer' in features:
                    from team_memory.answering.evidence_first import assess
                    checked = assess(reader,bundle,assessment,render_supported='evidence_writer' in features,
                                     bind_scope='bind_scope' in features, direct_answer='direct_answer' in features)
                    if checked is not None:
                        diagnostic = dict(bundle=bundle,assessment=assessment,before_final_review=deepcopy(checked))
                        if 'direct_source' not in assessment:
                            checked = review_answer(reader,bundle,checked,diagnostic)
                        checked = reviewed_adoption(checked)
                        try:
                            self.diagnostics.put('answer_diagnostics',dict(diagnostic,final_answer=checked))
                        except OSError:
                            return checked,[issue('IO_FAILURE','Answer preserved but diagnostic persistence failed')]
                        return checked,[]
                if 'year_duration' in getattr(reader, 'quality_features', ()):
                    from team_memory.answering.year_answer import year_answer
                    checked = year_answer(bundle)
                    if checked is not None:
                        checked = reviewed_adoption(checked)
                        try:
                            self.diagnostics.put('answer_diagnostics',dict(bundle=bundle,year_duration=checked))
                        except OSError:
                            return checked,[issue('IO_FAILURE','Answer preserved but diagnostic persistence failed')]
                        return checked,[]
                views = claim_views(bundle['evidence'], bundle['snapshot'])
                scoped_rejected=None
                if use_scoped(reader,bundle,views,review):
                    draft=response=None
                    try:
                        draft = reader.generate_scoped(bundle['query'], views)
                        response = public_answer(draft, bundle, views)
                    except ValueError as exc:
                        # The scoped draft failed a mechanical check (fewer than two grounded
                        # scopes, a quote missing from its evidence, malformed output). The
                        # check stays; the question is answered on the regular path instead.
                        scoped_rejected=dict(reason=str(exc)[:300],draft=draft.model_dump() if draft is not None else None)
                    if response is not None:
                        diagnostic = dict(bundle=bundle, scoped_draft=draft.model_dump(),before_verification=deepcopy(response))
                        errors = []
                        if assessment:
                            diagnostic['assessment'] = assessment
                        if 'applicability' in getattr(reader, 'quality_features', ()):
                            response, errors = review_applicability(reader,bundle,response,errors,diagnostic)
                        response = review_answer(reader,bundle,response,diagnostic)
                        response = reviewed_adoption(response)
                        try:
                            self.diagnostics.put('answer_diagnostics', dict(diagnostic,final_answer=response,issues=errors))
                        except OSError:
                            return response,[issue('IO_FAILURE','Answer preserved but diagnostic persistence failed')]
                        return response,errors
                result=run_strategies(reader,question,witnesses,review)
                if assessment:result=dict(result,assessment=assessment)
                if scoped_rejected:result=dict(result,scoped_rejected=scoped_rejected)
                features = getattr(reader, 'quality_features', ())
                if features:
                    answer, errors = claims_from_result(answer,bundle,witnesses,views,result,[],strict_conflicts='conflict' in features)
                    result['before_grounding'] = deepcopy(answer)
                    answer, errors = repair_grounding(reader,bundle,result,answer,errors,
                                                      check_scope='scope' in features,check_citations='citation' in features,
                                                      check_conflict='conflict' in features, guarded='guarded_review' in features)
                    if 'applicability' in features:
                        result['before_applicability'] = deepcopy(answer)
                        answer, errors = review_applicability(reader,bundle,answer,errors,result)
                else:
                    answer, errors = claims_from_result(answer,bundle,witnesses,views,result,[])
                result['before_final_review'] = deepcopy(answer)
                answer = review_answer(reader,bundle,answer,result)
                answer = reviewed_adoption(answer)
                errors = validate_returned(reader, bundle, answer, errors, result)
        except TimeoutError:raise Failure('MODEL_TIMEOUT','Answer generation timed out')
        except Exception:raise Failure('MODEL_OUTPUT_INVALID','Answer generation failed')
        try:self.diagnostics.put('answer_diagnostics',dict(bundle=bundle,result=result,final_answer=answer,issues=errors))
        except OSError:errors.append(issue('IO_FAILURE','Answer preserved but diagnostic persistence failed'))
        return answer, errors
