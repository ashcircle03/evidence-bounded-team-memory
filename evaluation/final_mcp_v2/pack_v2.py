"""Freeze-verified packager for final_mcp_v2 experiments."""
import gzip
import hashlib
import io
import json
import os
import sys
import tarfile
from pathlib import Path

name, split, *arms = sys.argv[1:]
assert name.isalnum() and arms
base = Path('../../..')
dest = Path(name)

inputs = {
    'dev': ['dev_v2.jsonl'],
    'test': ['test_v2.jsonl'],
    'history': ['../final_mcp/history.jsonl'],
    'smoke': ['dev_v2.jsonl'],
}[split]
all_rows = [json.loads(line) for p in inputs for line in open(p) if line.strip()]
if split == 'smoke':
    mf = [r for r in all_rows if r['regime'] == 'multifact'][:6]
    sc = [r for r in all_rows if r['regime'] == 'scale'][:6]
    rows = mf + sc
else:
    rows = all_rows

assert len({r['id'] for r in rows}) == len(rows)
dest.mkdir()


def pack(file, items):
    with file.open('xb') as f, gzip.GzipFile(fileobj=f, mode='wb', mtime=0) as gz, tarfile.open(fileobj=gz, mode='w') as archive:
        for key, data in items:
            entry = tarfile.TarInfo(key)
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))


files = [(str(p.relative_to(base)), p.read_bytes()) for p in sorted((base / 'team_memory').rglob('*.py'))]
for p in map(Path, [
    'gateway_trial_v2.py',
    'trial_v2.py',
    '../final_mcp/memo.py',
    '../experiment.py',
    '../../team_e2e/runtime/run.py',
    '../../team_e2e/runtime/rag.py',
]):
    files.append((p.name, p.read_bytes()))

pack(dest / 'code.tar.gz', files)
pack(dest / 'trial.tar.gz', [(f'input-{i}.jsonl', b''.join((json.dumps(r) + '\n').encode() for r in rows[i::12])) for i in range(12)])

node = os.getenv('AURORA_NODE', 'aurora-g8')
script = (
    Path('../plan1/validP1/run.sbatch')
    .read_text()
    .replace('validP1', name)
    .replace("m0 hybrid full d1_d2 d1 d1_d2_d9", ' '.join(arms))
    .replace('--nodelist=aurora-g2', f'--nodelist={node}')
    .replace('mkdir "$work"', 'mkdir -p "$work"')
    .replace('SLURM_JOB_ID % 8000', 'SLURM_JOB_ID % 4000')
    .replace('import trial', 'import trial_v2')
    .replace('current/trial.py', 'current/trial_v2.py')
)
if split != 'test':
    script = script.replace('export SPLIT=test', 'export DEV_MEMO=1')
script = script.replace('mkdir current output', 'sha256sum -c freeze\nmkdir current output')
(dest / 'run.sbatch').write_text(script)
(dest / 'freeze').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n' for p in sorted(dest.iterdir())))
print(name, len(rows), node, arms)
