"""Server settings and the gateway assembly behind the MCP tools.

The caller's identity comes from the server's own start-up settings (stdio, one local
user), never from tool arguments. Capabilities default to read-only. Ingestion, proposal voting and recording pair
observations each require their own startup flag.
"""
from contextlib import contextmanager
from copy import copy
from dataclasses import dataclass, field
import argparse
import importlib.util
import os
from pathlib import Path
import threading

READ = frozenset({'records:read', 'evidence:read', 'answer:generate'})
WRITE = frozenset({'records:write', 'relations:compare'})
REVIEW = frozenset({'review:vote'})
RECORD_REVIEW_EVENT = frozenset({'review:record_event'})


def use_bundled_nltk_data():
    """Point NLTK at the punkt data that llama-index ships, unless NLTK_DATA is already set."""
    if os.environ.get('NLTK_DATA'):
        return
    spec = importlib.util.find_spec('llama_index.core')
    if spec and spec.submodule_search_locations:
        path = Path(list(spec.submodule_search_locations)[0]) / '_static' / 'nltk_cache'
        if path.is_dir():
            os.environ['NLTK_DATA'] = str(path)


@dataclass
class Settings:
    root: Path
    workspace: str = 'team'
    principal: str = 'me'
    model_url: str | None = None          # OpenAI-compatible endpoint, e.g. http://127.0.0.1:8000/v1
    model_name: str = 'Qwen3-8B'
    model_key: str = 'local-no-secret'    # vLLM --api-key; read from the environment, not the command line
    tokenizer_path: str | None = None     # local Hugging Face tokenizer folder for the model
    embedding_path: str | None = None     # local sentence-transformers folder (MiniLM in eval-v1)
    allow_write: bool = False
    allow_review: bool = False
    max_evidence: int = 256
    answer_pipeline: str = "standard"
    allow_record_review_event: bool = False
    capabilities: frozenset = field(init=False)

    def __post_init__(self):
        if self.answer_pipeline not in ("standard", "adaptive", "history"):
            raise ValueError("Unknown answer pipeline")
        self.root = Path(self.root)
        caps = set(READ)
        if self.allow_write:
            caps |= WRITE
        if self.allow_review:
            caps |= REVIEW
        if self.allow_record_review_event:
            caps |= RECORD_REVIEW_EVENT
        self.capabilities = frozenset(caps)

    @property
    def mock(self):
        """No model endpoint: mock LLM, tokenizer and embedding (development and tests)."""
        return self.model_url is None


def pipeline_features(profile):
    from team_memory.adapters.runtime import READBACK_FEATURES
    if profile == 'standard':
        return READBACK_FEATURES
    if profile == 'history':
        return (*READBACK_FEATURES, 'official_review')
    if profile == 'adaptive':
        return (*READBACK_FEATURES, 'history_answer', 'direct_answer')
    raise ValueError('Unknown answer pipeline')


def _model_key():
    """TEAM_MEMORY_MODEL_KEY, or the first line of the file named by TEAM_MEMORY_MODEL_KEY_FILE."""
    key = os.environ.get('TEAM_MEMORY_MODEL_KEY')
    path = os.environ.get('TEAM_MEMORY_MODEL_KEY_FILE')
    if not key and path and Path(path).is_file():
        key = Path(path).read_text(encoding='utf-8').strip().splitlines()[0]
    return key or 'local-no-secret'


def parse(argv=None):
    env = os.environ.get
    p = argparse.ArgumentParser(description='Team memory MCP server (stdio)')
    p.add_argument('--root', default=env('TEAM_MEMORY_ROOT'), required=env('TEAM_MEMORY_ROOT') is None,
                   help='records folder (created if missing)')
    p.add_argument('--workspace', default=env('TEAM_MEMORY_WORKSPACE', 'team'))
    p.add_argument('--principal', default=env('TEAM_MEMORY_PRINCIPAL', 'me'), help='the local user every call acts as')
    p.add_argument('--model-url', default=env('TEAM_MEMORY_MODEL_URL'), help='omit to run with mock models')
    p.add_argument('--model-name', default=env('TEAM_MEMORY_MODEL_NAME', 'Qwen3-8B'))
    p.add_argument('--tokenizer-path', default=env('TEAM_MEMORY_TOKENIZER'))
    p.add_argument('--embedding-path', default=env('TEAM_MEMORY_EMBEDDING'))
    p.add_argument('--answer-pipeline', choices=('standard','adaptive','history'), default=env('TEAM_MEMORY_ANSWER_PIPELINE','standard'),
                   help='select the standard, adaptive or history QA path')
    p.add_argument('--allow-write', action='store_true')
    p.add_argument('--allow-review', action='store_true')
    p.add_argument('--allow-record-review-event', action='store_true')
    a = p.parse_args(argv)
    if a.model_url and not (a.tokenizer_path and a.embedding_path):
        p.error('--model-url needs --tokenizer-path and --embedding-path (local folders)')
    return Settings(root=a.root, workspace=a.workspace, principal=a.principal, model_url=a.model_url,
                    model_name=a.model_name, model_key=_model_key(), tokenizer_path=a.tokenizer_path, embedding_path=a.embedding_path,
                    allow_write=a.allow_write, allow_review=a.allow_review, answer_pipeline=a.answer_pipeline,
                    allow_record_review_event=a.allow_record_review_event)


# ---- model components -------------------------------------------------------------

class _MockBackend:
    def to_str(self):
        return 'mock-tokenizer'


class MockTokenizer:
    """One token per whitespace-separated word (tests and offline development only)."""
    backend_tokenizer = _MockBackend()

    def encode(self, text, add_special_tokens=False, **_):
        return text.split()

    def decode(self, tokens, **_):
        return " ".join(tokens)

    def apply_chat_template(self, messages, tokenize=True, **_):
        words = [w for m in messages for w in str(m['content']).split()]
        return words if tokenize else ' '.join(words)


def _mock_components():
    from llama_index.core.embeddings import MockEmbedding
    from llama_index.core.llms import LLMMetadata, MockLLM

    class SizedMockLLM(MockLLM):
        @property
        def metadata(self):
            return LLMMetadata(context_window=32768, num_output=1024, is_chat_model=True, model_name='mock')

    generate = lambda system, prompt: '{"relations": []}'
    return dict(llm=SizedMockLLM(max_tokens=1024), embed=MockEmbedding(embed_dim=8), tokenizer=MockTokenizer(),
                generate=generate, builder=None)


def _model_components(s):
    """Same model settings as the eval-v1 main run (temperature 0, seed 42, no thinking)."""
    import httpx
    from transformers import AutoTokenizer
    from llama_index.embeddings.huggingface import HuggingFaceEmbedding
    from llama_index.llms.openai_like import OpenAILike
    from team_memory.answering.generation import guard_request
    tokenizer = AutoTokenizer.from_pretrained(s.tokenizer_path, local_files_only=True)
    client = httpx.Client(trust_env=False, timeout=300, event_hooks=dict(request=[guard_request(tokenizer, 32768)]),
                          headers={'Authorization': f'Bearer {s.model_key}'})
    llm = OpenAILike(model=s.model_name, api_base=s.model_url, api_key=s.model_key, is_chat_model=True,
                     is_function_calling_model=False, context_window=32768, max_tokens=1024, tokenizer=tokenizer,
                     temperature=0, timeout=300, max_retries=0, http_client=client,
                     additional_kwargs={'extra_body': {'chat_template_kwargs': {'enable_thinking': False}, 'seed': 42}})
    embed = HuggingFaceEmbedding(model_name=s.embedding_path, device='cpu', query_instruction='', text_instruction='',
                                 embed_batch_size=32, local_files_only=True)

    def chat(system, prompt, **extra):
        body = dict(model=s.model_name, temperature=0, seed=42, max_tokens=2048,
                    chat_template_kwargs=dict(enable_thinking=False),
                    messages=[dict(role='system', content=system), dict(role='user', content=prompt)], **extra)
        r = client.post(s.model_url.rstrip('/') + '/chat/completions', json=body)
        r.raise_for_status()
        return r.json()['choices'][0]['message']['content']

    def builder(source):
        from team_memory.records import grouped, preserving
        extra = grouped.writer_kwargs(basis_types=True)['extra_body']
        return preserving.construct(source, lambda system, prompt: chat(system, prompt, **extra), model=s.model_name)
    return dict(llm=llm, embed=embed, tokenizer=tokenizer, generate=chat, builder=builder)


class Gateway:
    """Builds the GatewayAdapter once, on first use (model loading is slow)."""

    def __init__(self, settings):
        self.settings = settings
        self._gateway = None
        self._review_gateway = None
        self._lock = threading.Lock()

    def for_review_events(self):
        """Official pair history only needs the authoritative records store."""
        with self._lock:
            if self._gateway is not None:
                return self._gateway
            if self._review_gateway is None:
                from team_memory.adapters.gateway import GatewayAdapter
                from team_memory.adapters.records import RecordsAdapter
                s = self.settings
                cache = s.root.parent / ('.module-cache-' + s.root.name)
                self._review_gateway = GatewayAdapter(
                    s.workspace, RecordsAdapter(s.root, s.workspace), None, None, None,
                    journal_root=cache / 'gateway')
            return self._review_gateway

    def get(self):
        with self._lock:
            if self._gateway is None:
                from team_memory.adapters.runtime import connect, readers
                s = self.settings
                parts = _mock_components() if s.mock else _model_components(s)
                self._embed, self._tokenizer = parts['embed'], parts['tokenizer']
                retrieval, answering = readers(llm=parts['llm'], embed_model=self._embed, tokenizer=self._tokenizer,
                                                quality_features=pipeline_features(s.answer_pipeline))
                self._gateway = connect(s.root, workspace_id=s.workspace, retrieval_factory=retrieval,
                                        answering_factory=answering, generate=parts['generate'],
                                        record_builder=parts['builder'], max_evidence=s.max_evidence,
                                        retrieval_profile='refocus' if s.answer_pipeline == 'history' else 'baseline')
                self._gateway.history_pipeline = s.answer_pipeline == 'history'
                self._gateway.retrieval.event_time = s.answer_pipeline != 'history'
                self._gateway.retry_abstained = s.answer_pipeline == 'adaptive'
            return self._gateway

    @contextmanager
    def user_model(self, complete):
        from team_memory.adapters.answering import AnsweringAdapter
        from team_memory.adapters.runtime import readers
        from .host import host_llm
        # Each request owns its transport. Retrieval and the records authority are shared.
        gw = copy(self.get())
        with host_llm(self._tokenizer, complete) as llm:
            _, factory = readers(llm=llm, embed_model=self._embed, tokenizer=self._tokenizer,
                                 quality_features=pipeline_features(self.settings.answer_pipeline))
            gw.user_answering = AnsweringAdapter(gw.workspace_id, factory,
                gw.answering.cache_root.parent / 'answering-user', snapshot_loader=gw.records.snapshot)
            yield gw
