"""Validate recorded local weights lazily, before the first model load."""
from pathlib import Path
from functools import lru_cache
import hashlib,json

@lru_cache(maxsize=8)
def verify_file(name):
    manifest=json.loads((Path(__file__).resolve().parent/'models'/'runtime-manifest.json').read_text(encoding='utf-8'))
    expected=manifest['weights'].get(name)
    if expected is None:raise RuntimeError('Model is not in the reviewed asset manifest')
    path=Path('models')/name
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
    if digest.hexdigest()!=expected:raise RuntimeError('Model checksum differs from the reviewed manifest. Preserve data and review reindexing before changing models.')
    return str(path)
