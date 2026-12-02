"""Answering port: routes a fixed evidence bundle through team_memory.answering.

The steps live in answering/pipeline.py; this port checks the snapshot,
builds the reader, maps failures to contract errors and persists diagnostics.
Sentence-local citation ownership is mechanical, not a new semantic verifier.
Uncited text stays in private diagnostics, never receives fabricated evidence.
"""
from team_memory.storage.objects import Store
from team_memory.answering.applicability import review_applicability
from team_memory.answering.answer_review import review_answer
from team_memory.answering.scoped import public_answer
from team_memory.answering.grounding import repair_grounding
from team_memory.answering.pipeline import evidence_problem,use_scoped,run_strategies,claims_from_result
from .base import Adapter,Failure,issue
from .reader_bridge import reader_for,witnesses_from,context_from,query_text,claim_views


class AnsweringAdapter(Adapter):
    module='answering'
    capabilities={'answer.generate':'answer:generate'}

    def __init__(self,workspace_id,reader_factory,cache_root,*,snapshot_loader):
        super().__init__(workspace_id);self.factory=reader_factory;self.cache_root=cache_root;self.snapshot_loader=snapshot_loader
        self.diagnostics=Store(cache_root)

    def execute(self,operation,payload,context):
        bundle=payload['bundle'];witnesses=witnesses_from(bundle);self.verify_snapshot(bundle['snapshot'])
        if bundle['query']['time_scope']=='historical':raise Failure('TIME_SCOPE_UNAVAILABLE','Historical state is not supported by this bridge')
        answer=dict(snapshot_id=bundle['snapshot']['id'],outcome='abstained',claims=[],reason='No retrieved evidence supports an answer.')
        if not witnesses:return answer,[]
        if bundle['coverage']=='incomplete':
            answer['reason']='Evidence bundle is incomplete; no answer generated.'
            return answer,[issue('BUDGET_EXCEEDED','Retrieve a complete evidence bundle before generation')]
        problem=evidence_problem(bundle)
        if problem:
            answer['reason']=problem[0]
            return answer,[problem[1]]
        reader=reader_for(self.factory,self.cache_root,bundle['snapshot'])
        question=query_text(bundle['query']);review=context_from(bundle,reader)
        try:
            with reader.lock:
                features = getattr(reader, 'quality_features', ())
                assessment = {}
                if 'evidence_gate' in features or 'evidence_writer' in features:
                    from team_memory.answering.evidence_first import assess
                    checked = assess(reader,bundle,assessment,render_supported='evidence_writer' in features,
                                     bind_scope='bind_scope' in features)
                    if checked is not None:
                        diagnostic = dict(bundle=bundle,assessment=assessment)
                        checked = review_answer(reader,bundle,checked,diagnostic)
                        try:
                            self.diagnostics.put('answer_diagnostics',diagnostic)
                        except OSError:
                            return checked,[issue('IO_FAILURE','Answer preserved but diagnostic persistence failed')]
                        return checked,[]
                if 'year_duration' in getattr(reader, 'quality_features', ()):
                    from team_memory.answering.year_answer import year_answer
                    checked = year_answer(bundle)
                    if checked is not None:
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
                        diagnostic = dict(bundle=bundle, scoped_draft=draft.model_dump())
                        errors = []
                        if assessment:
                            diagnostic['assessment'] = assessment
                        if 'applicability' in getattr(reader, 'quality_features', ()):
                            response, errors = review_applicability(reader,bundle,response,errors,diagnostic)
                        response = review_answer(reader,bundle,response,diagnostic)
                        try:
                            self.diagnostics.put('answer_diagnostics', diagnostic)
                        except OSError:
                            return response,[issue('IO_FAILURE','Answer preserved but diagnostic persistence failed')]
                        return response,errors
                result=run_strategies(reader,question,witnesses,review)
                if assessment:result=dict(result,assessment=assessment)
                if scoped_rejected:result=dict(result,scoped_rejected=scoped_rejected)
                features = getattr(reader, 'quality_features', ())
                if features:
                    answer, errors = claims_from_result(answer,bundle,witnesses,views,result,[],strict_conflicts='conflict' in features)
                    answer, errors = repair_grounding(reader,bundle,result,answer,errors,
                                                      check_scope='scope' in features,check_citations='citation' in features,
                                                      check_conflict='conflict' in features, guarded='guarded_review' in features)
                    if 'applicability' in features:
                        answer, errors = review_applicability(reader,bundle,answer,errors,result)
                else:
                    answer, errors = claims_from_result(answer,bundle,witnesses,views,result,[])
                answer = review_answer(reader,bundle,answer,result)
        except TimeoutError:raise Failure('MODEL_TIMEOUT','Answer generation timed out')
        except Exception:raise Failure('MODEL_OUTPUT_INVALID','Answer generation failed')
        try:self.diagnostics.put('answer_diagnostics',dict(bundle=bundle,result=result))
        except OSError:errors.append(issue('IO_FAILURE','Answer preserved but diagnostic persistence failed'))
        return answer, errors
