"""Freeze-verified packager for external baselines (Mem0 + Graphiti) on v2 data.

Usage:
  python3 pack_ext_v2.py <name> <smoke|dev|test> [arms...]
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile


ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent


def pack_tar_gz(dest: Path, items: list[tuple[str, bytes]]) -> None:
    with dest.open('xb') as f, gzip.GzipFile(fileobj=f, mode='wb', mtime=0) as gz, tarfile.open(fileobj=gz, mode='w') as archive:
        for name, data in items:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))


def select_smoke_rows(all_rows: list[dict]) -> list[dict]:
    """Select 12 stratified dev rows covering all 8 scenario subtypes (6 multifact + 6 scale)."""
    by_cat: dict[str, list[dict]] = {}
    for r in all_rows:
        by_cat.setdefault(r['category'], []).append(r)
    mf_cats = ['partial_adopt_sibling', 'partial_reject_coexist', 'partial_adopt_target', 'partial_retain_target']
    sc_cats = ['chain_2hop_drift', 'scale_adopt_drift', 'scale_retain', 'scale_coexist']
    picked = []
    # Pick 2 each from the two highest-signal subtypes per regime, 1 each from the others => 6 + 6 = 12.
    for i, cat in enumerate(mf_cats):
        picked.extend(by_cat[cat][:2 if i < 2 else 1])
    for i, cat in enumerate(sc_cats):
        picked.extend(by_cat[cat][:2 if i < 2 else 1])
    assert len(picked) == 12, len(picked)
    return picked


def _parse_walltime_sec(walltime: str) -> int:
    days = 0
    rest = walltime
    if '-' in rest:
        d_str, rest = rest.split('-', 1)
        days = int(d_str)
    parts = [int(p) for p in rest.split(':')]
    if len(parts) == 3:
        h, m, s = parts
    elif len(parts) == 2:
        h, m, s = 0, parts[0], parts[1]
    else:
        raise ValueError(f'Unsupported walltime format: {walltime}')
    return days * 86400 + h * 3600 + m * 60 + s


def build_sbatch(name: str, split: str, arms: list[str], num_gpus: int, workers_per_gpu: int, walltime: str, node: str) -> str:
    cpus_per_gpu = 8  # aurora-g* nodes have 64 CPUs / 428 GB / 8 GPUs
    mem_gb_per_gpu = 48
    threads = max(1, min(4, cpus_per_gpu // max(1, workers_per_gpu)))
    walltime_sec = _parse_walltime_sec(walltime)
    soft_margin = 300 if walltime_sec > 600 else 60
    node_line = f'#SBATCH --nodelist={node}\n' if node else ''
    return f"""#!/bin/bash
#SBATCH --job-name={name}
#SBATCH --partition=batch_ugrad
#SBATCH --account=ugrad
#SBATCH --gres=gpu:{num_gpus}
#SBATCH --cpus-per-task={num_gpus * cpus_per_gpu}
#SBATCH --mem={num_gpus * mem_gb_per_gpu}G
#SBATCH --time={walltime}
{node_line}#SBATCH --no-requeue
#SBATCH --output=slurm-%j.log
set -euo pipefail
root=$PWD
data_base=/data/pjw031003/ext-baselines
model=/data/jsc66519075/models/Qwen3-8B
embed=$data_base/embed
base_py=/data/jsc66519075/anaconda3/envs/team-memory/bin/python

echo "Node: $(hostname) Job: $SLURM_JOB_ID"
df -h /local_datasets /tmp || true

work=/local_datasets/pjw031003/work-$SLURM_JOB_ID
cleanup() {{
  pkill -P $$ 2>/dev/null || true
  wait 2>/dev/null || true
  rm -rf "$work" || true
}}
trap cleanup EXIT

(
  cd "$root"
  sha256sum -c freeze
  sha256sum code.tar.gz run.sbatch trial.tar.gz > /tmp/manifest-$SLURM_JOB_ID
)

rm -rf "$work"
mkdir -p "$work" "$work/venv" "$work/current" "$work/output" "$work/data" \\
  "$work/cache/xdg" "$work/tmp/pip_cache" "$work/hf_home" "$work/torch_ext"
mv -f /tmp/manifest-$SLURM_JOB_ID "$work/manifest"
tar xzf "$root/code.tar.gz" -C "$work/current"
tar xzf "$root/trial.tar.gz" -C "$work/data"
cd "$work"

export TMPDIR="$work/tmp"
export XDG_CACHE_HOME="$work/cache/xdg"
export HF_HOME="$work/hf_home"
export TORCH_EXTENSIONS_DIR="$work/torch_ext"
export PIP_CACHE_DIR="$work/tmp/pip_cache"
export VLLM_NO_USAGE_STATS=1 HF_HUB_DISABLE_TELEMETRY=1 MEM0_TELEMETRY=false OPENAI_API_KEY=local-no-secret
export TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS={threads} MKL_NUM_THREADS={threads} OPENBLAS_NUM_THREADS={threads} NUMEXPR_NUM_THREADS={threads}

"$base_py" -m venv "$work/venv"
py="$work/venv/bin/python"
"$work/venv/bin/pip" install --no-cache-dir --quiet --upgrade pip
"$work/venv/bin/pip" install --no-cache-dir --quiet torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
"$work/venv/bin/pip" install --no-cache-dir --quiet mem0ai qdrant-client sentence-transformers openai httpx aiohttp "graphiti-core[relate]"

if [ -f "$embed/config.json" ]; then
  cp -r "$embed" "$work/embed"
else
  "$py" -c "from huggingface_hub import snapshot_download; snapshot_download('sentence-transformers/all-MiniLM-L6-v2', local_dir='$work/embed')"
  mkdir -p "$data_base"
  if [ ! -e "$embed" ]; then
    cp -r "$work/embed" "${{embed}}.tmp.$SLURM_JOB_ID"
    mv -T "${{embed}}.tmp.$SLURM_JOB_ID" "$embed" 2>/dev/null || true
    rm -rf "${{embed}}.tmp.$SLURM_JOB_ID" 2>/dev/null || true
  fi
fi

export HF_HUB_OFFLINE=1
export SPLIT={split}
export ARMS='{' '.join(arms)}'
export PYTHONPATH="$work/current"
export SOFT_DEADLINE_EPOCH=$(( $(date +%s) + {walltime_sec - soft_margin} ))

"$py" -c "import run_ext_v2, mem0, graphiti_core"
IFS=, read -ra devices <<< "$CUDA_VISIBLE_DEVICES"
[[ ${{#devices[@]}} -eq {num_gpus} ]]

worker() (
  shard=$1
  export CUDA_VISIBLE_DEVICES="${{devices[$shard]}}"
  export VLLM_CACHE_ROOT="$work/cache/vllm-$shard" TRITON_CACHE_DIR="$work/cache/triton-$shard"
  port=$((22000 + (SLURM_JOB_ID % 4000) * 8 + shard))
  url="http://127.0.0.1:$port/v1"
  /data/jsc66519075/harness/env/bin/python -m vllm.entrypoints.openai.api_server \\
    --model "$model" --served-model-name Qwen3-8B --host 127.0.0.1 --port "$port" \\
    --max-model-len 32768 --gpu-memory-utilization 0.9 --enforce-eager \\
    --max-num-seqs 8 --max-num-batched-tokens 4096 --enable-chunked-prefill \\
    --disable-log-requests --seed 42 > "$work/vllm-$shard.log" 2>&1 &
  server=$!
  stop_server() {{
    kill "$server" 2>/dev/null || true
    wait "$server" 2>/dev/null || true
  }}
  trap stop_server EXIT
  for _ in $(seq 1 150); do
    if curl -fsS "$url/models" >/dev/null 2>&1; then break; fi
    kill -0 "$server" || exit 1
    sleep 4
  done
  curl -fsS "$url/models" >/dev/null

  ids=()
  for ((j=0;j<{workers_per_gpu};j++)); do
    i=$((shard+{num_gpus}*j))
    "$py" -u "$work/current/run_ext_v2.py" "$url" "$model" "$work/embed" "$work" "$work/data/input-$i.jsonl" > "$work/output/part-$i.log" 2>&1 &
    ids+=($!)
  done
  status=0
  for pid in "${{ids[@]}}"; do wait "$pid" || status=1; done
  exit "$status"
)

ids=()
for ((i=0;i<{num_gpus};i++)); do
  worker "$i" >"$work/output/server-$i.log" 2>&1 &
  ids+=($!)
done
rc=0
for pid in "${{ids[@]}}"; do wait "$pid" || rc=1; done

tar czf "$work/traces.tar.gz" -C "$work" output manifest $(cd "$work" && compgen -G 'vllm-*.log' || true)
cp "$work/traces.tar.gz" "$root/traces.tar.gz.tmp"
mv -f "$root/traces.tar.gz.tmp" "$root/traces.tar.gz"
exit "$rc"
"""


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit('Usage: pack_ext_v2.py <name> <smoke|dev|test> [arms...]')
    name, split, *arms = sys.argv[1:]
    assert name.isalnum(), name
    if not arms:
        arms = ['mem0', 'graphiti']

    data_file = BASE / ('dev_v2.jsonl' if split in ('smoke', 'dev') else 'test_v2.jsonl')
    all_rows = [json.loads(line) for line in data_file.read_text(encoding='utf-8').splitlines() if line.strip()]
    rows = select_smoke_rows(all_rows) if split == 'smoke' else all_rows
    slice_spec = os.getenv('EXT_SLICE', '').strip()
    if slice_spec:
        k_str, n_str = slice_spec.split('/')
        k_idx, n_parts = int(k_str), int(n_str)
        assert 0 <= k_idx < n_parts
        rows = rows[k_idx::n_parts]
    assert len({r['id'] for r in rows}) == len(rows)

    if split == 'smoke':
        num_gpus = int(os.getenv('EXT_GPUS', '2'))
        workers_per_gpu = int(os.getenv('EXT_WORKERS_PER_GPU', '2'))
        walltime = os.getenv('EXT_TIME', '01:30:00')
    else:
        num_gpus = int(os.getenv('EXT_GPUS', '4'))
        workers_per_gpu = int(os.getenv('EXT_WORKERS_PER_GPU', '3'))
        walltime = os.getenv('EXT_TIME', '04:00:00')

    total_shards = num_gpus * workers_per_gpu
    node = os.getenv('AURORA_NODE', '')

    dest = ROOT / name
    dest.mkdir(parents=False)

    code_items = [(p.name, p.read_bytes()) for p in (ROOT / 'proxy.py', ROOT / 'run_ext_v2.py')]
    pack_tar_gz(dest / 'code.tar.gz', code_items)

    shard_items = [
        (f'input-{i}.jsonl', b''.join((json.dumps(r, ensure_ascii=False) + '\n').encode('utf-8') for r in rows[i::total_shards]))
        for i in range(total_shards)
    ]
    pack_tar_gz(dest / 'trial.tar.gz', shard_items)

    (dest / 'run.sbatch').write_text(build_sbatch(name, split, arms, num_gpus, workers_per_gpu, walltime, node), encoding='utf-8')
    (dest / 'freeze').write_text(
        ''.join(hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n' for p in sorted(dest.iterdir())),
        encoding='utf-8',
    )
    print(name, len(rows), f'gpus={num_gpus}x{workers_per_gpu}={total_shards}', arms)


if __name__ == '__main__':
    main()
