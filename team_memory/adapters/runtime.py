"""Assembly entrypoint: one GatewayAdapter over the five ports.

Model components and the authenticated identity are injected by the caller (an MCP or
API transport). The default assembly is the evaluated system configuration B-S2-e2e:
records extract a record graph on append (records owns extraction), retrieval indexes
record claims, and answering uses AttributedQA (S2) over the retrieved bundle.
"""
from pathlib import Path
from .records import RecordsAdapter
from .relations import RelationsAdapter
from .retrieval import RetrievalAdapter
from .answering import AnsweringAdapter
from .gateway import GatewayAdapter

# Source-readback configuration evaluated at dev 87/100 and held-out 82/100.
READBACK_FEATURES = ('scope', 'applicability', 'guarded_review', 'evidence_gate', 'bind_scope',
                     'answer_review', 'premise_check', 'selective_premises', 'source_readback', 'readback_rewrite')

INDEX_UNIT = 'records'


def readers(*, llm, embed_model, tokenizer, index_unit=INDEX_UNIT, context_window=32768, num_output=1024, quality_features=()):
    """(retrieval_factory, answering_factory) as used by the eval-v1 main run."""
    from team_memory.retrieval.retriever import Retriever
    from team_memory.answering.strategies.attribution import AttributedQA

    def retrieval(store):
        from team_memory.answering import scope8
        return Retriever(store, embed_model=embed_model, tokenizer=tokenizer,
                         llm=llm if scope8.retry_enabled() else None, profile='team', index_unit=index_unit)

    def answering(store):
        return AttributedQA(store, llm=llm, embed_model=embed_model, tokenizer=tokenizer,
                            context_window=context_window, num_output=num_output, index_unit=index_unit, quality_features=quality_features)
    return retrieval, answering


def connect(root, *, workspace_id, retrieval_factory, answering_factory, generate, record_builder=None,
            cache_root=None, max_evidence=256, user_answering_factory=None, retry_abstained=False,
            retrieval_profile='baseline'):
    """generate(system, prompt) -> text is used by relations; record_builder(source) by records."""
    root = Path(root)
    cache = Path(cache_root) if cache_root else root.parent / ('.module-cache-' + root.name)
    records = RecordsAdapter(root, workspace_id, record_builder=record_builder)
    relations = RelationsAdapter(workspace_id, generate, snapshot_loader=records.snapshot, cache_root=cache / 'relations')
    retrieval = RetrievalAdapter(workspace_id, retrieval_factory, cache / 'retrieval', snapshot_loader=records.snapshot,
                                 retrieval_profile=retrieval_profile)
    answering = AnsweringAdapter(workspace_id, answering_factory, cache / 'answering', snapshot_loader=records.snapshot)
    user_answering = (AnsweringAdapter(workspace_id, user_answering_factory, cache / 'answering-user',
                                       snapshot_loader=records.snapshot) if user_answering_factory else None)
    return GatewayAdapter(workspace_id, records, relations, retrieval, answering,
                          journal_root=cache / 'gateway', max_evidence=max_evidence, user_answering=user_answering,
                          retry_abstained=retry_abstained)
