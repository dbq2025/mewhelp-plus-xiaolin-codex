"""Fetch a pinned public base model into the project, with LFS hash checks."""
import hashlib
import json
from pathlib import Path
import httpx

repo = 'hfl/chinese-roberta-wwm-ext'
host = 'https://hf-mirror.com'
out = Path('data/ch10/base_model')
out.mkdir(parents=True, exist_ok=True)
with httpx.Client(follow_redirects=True, timeout=120) as client:
    response = client.get(f'{host}/api/models/{repo}?blobs=true')
    response.raise_for_status()
    meta = response.json()
    revision = meta['sha']
    files = {item['rfilename']: item for item in meta['siblings']}
    weights = 'model.safetensors' if 'model.safetensors' in files else 'pytorch_model.bin'
    selected = ['config.json', weights, 'vocab.txt', 'tokenizer.json', 'tokenizer_config.json', 'special_tokens_map.json']
    manifest = {'repo': repo, 'revision': revision, 'source': host, 'files': {}}
    for name in selected:
        if name not in files:
            continue
        target = out / name
        expected = files[name].get('lfs', {}).get('sha256')
        if not target.exists() or (expected and hashlib.sha256(target.read_bytes()).hexdigest() != expected):
            temp = out / (name + '.part')
            with client.stream('GET', f'{host}/{repo}/resolve/{revision}/{name}') as stream:
                stream.raise_for_status()
                with temp.open('wb') as sink:
                    for chunk in stream.iter_bytes(1024 * 1024):
                        sink.write(chunk)
            digest = hashlib.sha256(temp.read_bytes()).hexdigest()
            if expected and digest != expected:
                raise RuntimeError(f'Hash mismatch: {name}')
            temp.replace(target)
        manifest['files'][name] = hashlib.sha256(target.read_bytes()).hexdigest()
        print('Ready', name, target.stat().st_size, flush=True)
    (out / 'download_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
