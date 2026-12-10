"""Aurora shard runner for fair external baselines (Mem0 + Graphiti) on v2 data.

Usage:
  python run_ext_v2.py <vllm_url> <model_path> <embed_path> <work_dir> <input_shard_jsonl>
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback

# Must be set before importing mem0/transformers so telemetry and online checks stay off.
os.environ.setdefault('OPENAI_API_KEY', 'local-no-secret')
os.environ.setdefault('MEM0_TELEMETRY', 'false')
os.environ.setdefault('HF_HUB_OFFLINE', '1')
os.environ.setdefault('TOKENIZERS_PARALLELISM', 'false')

import numpy as np  # noqa: E402
from sentence_transformers import SentenceTransformer  # noqa: E402

from proxy import UsageProxy  # noqa: E402


def save_gz(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8')
    tmp = path.with_suffix('.tmp')
    tmp.write_bytes(gzip.compress(raw, mtime=0))
    tmp.replace(path)


def iso_dt(ts: str) -> datetime:
    if ts.endswith('Z'):
        ts = ts[:-1] + '+00:00'
    return datetime.fromisoformat(ts).astimezone(timezone.utc)


def _soft_deadline() -> int:
    try:
        return int(os.environ.get('SOFT_DEADLINE_EPOCH', '0') or '0')
    except ValueError:
        return 0


def _deadline_reached(deadline: int) -> bool:
    return bool(deadline and time.time() >= deadline)


def _apply_thread_cap() -> None:
    try:
        import torch

        threads = max(1, int(os.environ.get('OMP_NUM_THREADS', '2') or '2'))
        torch.set_num_threads(threads)
    except Exception:
        pass


def build_events(row: dict) -> list[dict]:
    """Build identical chronological document + manager review event stream for external systems."""
    events: list[dict] = []
    priors = row['priors']
    for i, text in enumerate(priors, 1):
        sid = f'doc{i}'
        obs = f'2026-01-{i:02d}T00:00:00Z'
        events.append(dict(
            kind='document',
            source_id=sid,
            speaker='team',
            observed_at=obs,
            text=text,
        ))
    updates = row.get('updates') or []
    for step_idx, upd in enumerate(updates):
        n = len(priors) + step_idx + 1
        sid = f'doc{n}'
        obs = f'2026-01-{n:02d}T00:00:00Z'
        events.append(dict(
            kind='document',
            source_id=sid,
            speaker='member',
            observed_at=obs,
            text=upd['text'],
        ))
        dec = upd.get('decision', 'none')
        target_sid = upd.get('target_sid') or 'prior record'
        rev_obs = f'2026-01-{n:02d}T12:00:00Z'
        if dec == 'adopt':
            events.append(dict(
                kind='review',
                source_id=f'review_{n}',
                speaker='manager',
                observed_at=rev_obs,
                text=(
                    f"Manager review decision (APPROVED): The update in {sid} is APPROVED "
                    f"to replace the prior claim in {target_sid}."
                ),
            ))
        elif dec == 'retain':
            events.append(dict(
                kind='review',
                source_id=f'review_{n}',
                speaker='manager',
                observed_at=rev_obs,
                text=(
                    f"Manager review decision (REJECTED): The proposed change in {sid} "
                    f"regarding {target_sid} is REJECTED; keep the prior value from {target_sid} in force."
                ),
            ))
    return events


def query_slots(row: dict):
    yield 'current', row['current']
    if row.get('current_secondary'):
        yield 'secondary', row['current_secondary']


def run_mem0(row: dict, embed_path: str, st_model: SentenceTransformer, proxy: UsageProxy, work_dir: Path, result: dict) -> None:
    from mem0 import Memory

    case_dir = work_dir / row['id'] / 'mem0'
    if case_dir.exists():
        shutil.rmtree(case_dir, ignore_errors=True)
    case_dir.mkdir(parents=True, exist_ok=True)

    # Share the already-loaded SentenceTransformer instance across Mem0 Memory creations
    # when HuggingFaceEmbedding constructs SentenceTransformer(embed_path).
    import mem0.embeddings.huggingface as hf_mod

    orig_st_cls = getattr(hf_mod, 'SentenceTransformer', None)
    if orig_st_cls is not None:
        hf_mod.SentenceTransformer = lambda *a, **kw: st_model  # type: ignore[misc]

    ingest_errors = []
    events_log = []
    mem = None
    try:
        cfg = {
            'vector_store': {
                'provider': 'qdrant',
                'config': {
                    'path': str(case_dir / 'qdrant'),
                    'collection_name': f'm_{row["id"]}',
                    'embedding_model_dims': 384,
                },
            },
            'llm': {
                'provider': 'openai',
                'config': {
                    'model': 'Qwen3-8B',
                    'openai_base_url': proxy.base_url,
                    'api_key': 'local-no-secret',
                    'temperature': 0.0,
                    'max_tokens': 2048,
                },
            },
            'embedder': {
                'provider': 'huggingface',
                'config': {
                    'model': embed_path,
                    'embedding_dims': 384,
                },
            },
            'history_db_path': str(case_dir / 'history.db'),
            'version': 'v1.1',
        }
        mem = Memory.from_config(cfg)

        stream = build_events(row)
        proxy.set_stage('ingest')
        for ev in stream:
            sid = ev['source_id']
            obs = ev['observed_at']
            msg = [{'role': 'user', 'content': f"[{sid}] ({obs}, {ev['speaker']}) {ev['text']}"}]
            meta = {'source_id': sid, 'observed_at': obs, 'speaker': ev['speaker'], 'kind': ev['kind']}
            try:
                out = mem.add(msg, user_id=row['id'], metadata=meta)
                events_log.append({'source_id': sid, 'result': out})
            except Exception as exc:
                ingest_errors.append({'source_id': sid, 'error': f'{type(exc).__name__}: {exc}'})
        result['ingest_errors'] = ingest_errors
        result['add_events'] = events_log

        for stage, q in query_slots(row):
            proxy.set_stage(stage)
            raw = mem.search(q, filters={'user_id': row['id']}, limit=10)
            items = raw.get('results', []) if isinstance(raw, dict) else list(raw or [])
            claims = []
            cleaned = []
            for it in items:
                text = it.get('memory') or it.get('text') or ''
                meta = it.get('metadata') or {}
                sid = meta.get('source_id') or 'mem0'
                score = it.get('score')
                cleaned.append({'id': it.get('id'), 'memory': text, 'score': score, 'metadata': meta})
                if text:
                    claims.append({
                        'text': f"[{sid}] {text}" if sid != 'mem0' and not text.startswith(f'[{sid}]') else text,
                        'refs': [{
                            'source_id': sid,
                            'start': 0,
                            'end': len(text),
                            'quote': text,
                            'score': score,
                        }],
                    })
            result[stage] = {
                'claims': claims,
                'context': [],
                'state': [],
                'retrieved_raw': cleaned,
            }
    finally:
        if orig_st_cls is not None:
            hf_mod.SentenceTransformer = orig_st_cls
        try:
            if mem is not None and hasattr(mem, 'vector_store') and hasattr(mem.vector_store, 'client'):
                mem.vector_store.client.close()
        except Exception:
            pass
        shutil.rmtree(case_dir, ignore_errors=True)


async def _run_graphiti_async(row: dict, st_model: SentenceTransformer, proxy: UsageProxy, work_dir: Path, result: dict) -> None:
    from graphiti_core import Graphiti
    from graphiti_core.cross_encoder.client import CrossEncoderClient
    from graphiti_core.driver.relate_driver import RelateDriver
    from graphiti_core.embedder.client import EmbedderClient
    from graphiti_core.llm_client.config import LLMConfig
    from graphiti_core.llm_client.openai_generic_client import OpenAIGenericClient
    from graphiti_core.nodes import EpisodeType

    class LocalEmbedder(EmbedderClient):
        async def create(self, input_data):
            if isinstance(input_data, str):
                vec = st_model.encode(input_data, normalize_embeddings=True, show_progress_bar=False)
                return np.asarray(vec, dtype=float).tolist()
            if isinstance(input_data, list) and input_data and isinstance(input_data[0], str):
                vecs = st_model.encode(input_data, normalize_embeddings=True, show_progress_bar=False)
                return np.asarray(vecs[0], dtype=float).tolist()
            txt = ' '.join(str(x) for x in input_data)
            vec = st_model.encode(txt, normalize_embeddings=True, show_progress_bar=False)
            return np.asarray(vec, dtype=float).tolist()

        async def create_batch(self, input_data_list: list[str]) -> list[list[float]]:
            if not input_data_list:
                return []
            vecs = st_model.encode(input_data_list, normalize_embeddings=True, show_progress_bar=False)
            return np.asarray(vecs, dtype=float).tolist()

    class CosineCrossEncoder(CrossEncoderClient):
        async def rank(self, query: str, passages: list[str]) -> list[tuple[str, float]]:
            if not passages:
                return []
            qv = np.asarray(st_model.encode(query, normalize_embeddings=True, show_progress_bar=False), dtype=float)
            pvs = np.asarray(st_model.encode(passages, normalize_embeddings=True, show_progress_bar=False), dtype=float)
            scores = (pvs @ qv).tolist()
            ranked = sorted(zip(passages, scores), key=lambda pair: float(pair[1]), reverse=True)
            return [(p, float(s)) for p, s in ranked]

    case_dir = work_dir / row['id'] / 'graphiti'
    if case_dir.exists():
        shutil.rmtree(case_dir, ignore_errors=True)
    case_dir.mkdir(parents=True, exist_ok=True)

    driver = None
    graphiti = None
    ingest_errors = []
    ep_map: dict[str, str] = {}
    try:
        driver = RelateDriver(database=str(case_dir / 'graph.relate'))
        llm_cfg = LLMConfig(
            api_key='local-no-secret',
            model='Qwen3-8B',
            small_model='Qwen3-8B',
            base_url=proxy.base_url,
            temperature=0.0,
            max_tokens=1024,
        )
        llm_client = OpenAIGenericClient(
            config=llm_cfg,
            cache=False,
            max_tokens=1024,
            structured_output_mode='json_schema',
        )
        graphiti = Graphiti(
            graph_driver=driver,
            llm_client=llm_client,
            embedder=LocalEmbedder(),
            cross_encoder=CosineCrossEncoder(),
            max_coroutines=1,
        )
        await graphiti.build_indices_and_constraints()

        stream = build_events(row)
        proxy.set_stage('ingest')
        for ev in stream:
            sid = ev['source_id']
            obs = ev['observed_at']
            try:
                add_res = await asyncio.wait_for(
                    graphiti.add_episode(
                        name=sid,
                        episode_body=f"[{sid}] ({obs}, {ev['speaker']}) {ev['text']}",
                        source=EpisodeType.text,
                        source_description=f"{ev['speaker']} report {sid}",
                        reference_time=iso_dt(obs),
                        group_id=row['id'],
                    ),
                    timeout=240.0,
                )
                ep = getattr(add_res, 'episode', None)
                if ep is not None and getattr(ep, 'uuid', None):
                    ep_map[ep.uuid] = sid
            except Exception as exc:
                ingest_errors.append({'source_id': sid, 'error': f'{type(exc).__name__}: {exc}'})

        search_errors = []
        for stage, q in query_slots(row):
            proxy.set_stage(stage)
            try:
                edges = await asyncio.wait_for(
                    graphiti.search(q, group_ids=[row['id']], num_results=10),
                    timeout=60.0,
                )
            except Exception as exc:
                search_errors.append({'stage': stage, 'error': f'{type(exc).__name__}: {exc}'})
                edges = []
            claims = []
            cleaned = []
            for e in edges:
                ep_sids = [ep_map.get(u, u) for u in (e.episodes or [])]
                primary_sid = ep_sids[-1] if ep_sids else 'graphiti'
                inv = e.invalid_at.isoformat() if e.invalid_at else None
                val = e.valid_at.isoformat() if e.valid_at else None
                exp = e.expired_at.isoformat() if e.expired_at else None
                fact = e.fact or ''
                status_tag = f" [INVALIDATED at {inv}]" if inv else ""
                sid_tag = f"[{','.join(ep_sids)}]" if ep_sids else "[graphiti]"
                display_fact = f"{sid_tag}{status_tag} {fact}"
                cleaned.append({
                    'uuid': e.uuid,
                    'name': e.name,
                    'fact': fact,
                    'source_ids': ep_sids,
                    'valid_at': val,
                    'invalid_at': inv,
                    'expired_at': exp,
                })
                if fact:
                    claims.append({
                        'text': display_fact,
                        'refs': [{
                            'source_id': primary_sid,
                            'start': 0,
                            'end': len(display_fact),
                            'quote': display_fact,
                            'source_ids': ep_sids,
                            'valid_at': val,
                            'invalid_at': inv,
                        }],
                    })
            result[stage] = {
                'claims': claims,
                'context': [],
                'state': [],
                'retrieved_raw': cleaned,
            }
        result['ingest_errors'] = ingest_errors
        if search_errors:
            result['search_errors'] = search_errors
        result['episode_map_size'] = len(ep_map)
    finally:
        try:
            if graphiti is not None and hasattr(graphiti, 'close'):
                await graphiti.close()
            elif driver is not None and hasattr(driver, 'close'):
                await driver.close()
        except Exception:
            pass
        shutil.rmtree(case_dir, ignore_errors=True)


def run_graphiti(row: dict, st_model: SentenceTransformer, proxy: UsageProxy, work_dir: Path, result: dict) -> None:
    asyncio.run(_run_graphiti_async(row, st_model, proxy, work_dir, result))


def main() -> None:
    _apply_thread_cap()
    vllm_url, _model_path, embed_path, work_dir_str, input_path = sys.argv[1:]
    work_dir = Path(work_dir_str)
    arms = os.environ.get('ARMS', 'mem0 graphiti').split()
    deadline = _soft_deadline()

    st_model = SentenceTransformer(embed_path, device='cpu', local_files_only=True)
    proxy = UsageProxy(vllm_url, forced_model='Qwen3-8B', max_tokens=2048)
    proxy.start()
    try:
        out_dir = Path('output')
        out_dir.mkdir(parents=True, exist_ok=True)
        for line in Path(input_path).read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            if _deadline_reached(deadline):
                print('SOFT_DEADLINE_REACHED before case', flush=True)
                return
            row = json.loads(line)
            results = {}
            stopped_early = False
            for arm in arms:
                if _deadline_reached(deadline):
                    stopped_early = True
                    print('SOFT_DEADLINE_REACHED before arm', row['id'], arm, flush=True)
                    break
                proxy.reset_records('ingest')
                start = time.monotonic()
                res = results[arm] = {}
                try:
                    if arm == 'mem0':
                        run_mem0(row, embed_path, st_model, proxy, work_dir, res)
                    elif arm == 'graphiti':
                        run_graphiti(row, st_model, proxy, work_dir, res)
                    else:
                        raise ValueError(f'Unknown external arm: {arm}')
                except Exception:
                    res['fatal'] = traceback.format_exc()
                    print(row['id'], arm, 'FATAL:', res['fatal'], flush=True)
                res['seconds'] = time.monotonic() - start
                res['calls'] = proxy.snapshot_records()
            if stopped_early and len(results) < len(arms):
                print('PARTIAL_CASE_SKIPPED', row['id'], list(results), flush=True)
                return
            dest = out_dir / f"{row['id']}.json.gz"
            if dest.exists():
                raise ValueError(f'Duplicate output for {row["id"]}')
            save_gz(dest, results)
            print('DONE', row['id'], {a: round(results[a]['seconds'], 1) for a in arms}, flush=True)
    finally:
        proxy.close()


if __name__ == '__main__':
    main()
