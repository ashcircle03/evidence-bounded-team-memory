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

INDEX_UNIT = 'records'


def readers(*, llm, embed_model, tokenizer, index_unit=INDEX_UNIT, context_window=32768, num_output=1024):
    """(retrieval_factory, answering_factory) as used by the eval-v1 main run."""
    from team_memory.retrieval.retriever import Retriever
    from team_memory.answering.strategies.attribution import AttributedQA

    def retrieval(store):
        return Retriever(store, embed_model=embed_model, tokenizer=tokenizer, profile='team', index_unit=index_unit)

    def answering(store):
        return AttributedQA(store, llm=llm, embed_model=embed_model, tokenizer=tokenizer,
                            context_window=context_window, num_output=num_output, index_unit=index_unit)
    return retrieval, answering


def connect(root, *, workspace_id, retrieval_factory, answering_factory, generate, record_builder=None,
            cache_root=None, max_evidence=256):
    """generate(system, prompt) -> text is used by relations; record_builder(source) by records."""
    root = Path(root)
    cache = Path(cache_root) if cache_root else root.parent / ('.module-cache-' + root.name)
    records = RecordsAdapter(root, workspace_id, record_builder=record_builder)
    relations = RelationsAdapter(workspace_id, generate, snapshot_loader=records.snapshot, cache_root=cache / 'relations')
    retrieval = RetrievalAdapter(workspace_id, retrieval_factory, cache / 'retrieval', snapshot_loader=records.snapshot)
    answering = AnsweringAdapter(workspace_id, answering_factory, cache / 'answering', snapshot_loader=records.snapshot)
    return GatewayAdapter(workspace_id, records, relations, retrieval, answering,
                          journal_root=cache / 'gateway', max_evidence=max_evidence,
                          record_builder=record_builder)


def connect_managed(root, *, workspace_id, manager, llm, embed_model, tokenizer,
                    generate, record_builder=None, cache_root=None, max_evidence=256,
                    comparison_flags=('sent', 'whole')):
    """Standard v2 Gateway for one manager's reviewed team entries.

    Defaults to zero-extraction sentence-span grounding (record_builder=None) and
    whole,sent comparison flags.
    """
    if not isinstance(manager, str) or not manager.strip():
        raise ValueError('A team manager is required')
    retrieval, answering = readers(llm=llm, embed_model=embed_model, tokenizer=tokenizer)
    gateway = connect(root, workspace_id=workspace_id, retrieval_factory=retrieval,
                      answering_factory=answering, generate=generate,
                      record_builder=record_builder, cache_root=cache_root,
                      max_evidence=max_evidence)
    gateway.managed_updates = True
    gateway.update_manager = manager
    gateway.default_flags = tuple(comparison_flags)
    return gateway
