"""Offline asset verification. Only the explicit installer can access the model host."""
from pathlib import Path
from functools import lru_cache
import hashlib

ROOT = Path(__file__).resolve().parent / 'models' / 'voice' / 'base'
REVISION = 'ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66'
FILES = {
    'config.json': (2309, '867cf1a0fece1394e01d55e287ba2f09a577c046'),
    'tokenizer.json': (2203239, '7818adb6de9fa3064d3ff81226fdd675be1f6344'),
    'vocabulary.txt': (459861, 'c9074644d9d1205686f16d411564729461324b75'),
    'model.bin': (145217532, 'd01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9'),
}


def verify(path, name):
    size, digest = FILES[name]
    if path.stat().st_size != size:
        raise ValueError('Unexpected voice asset size')
    # Auxiliary files use the upstream Git blob identifier, weights use LFS SHA-256.
    h = hashlib.sha256() if len(digest) == 64 else hashlib.sha1(f'blob {size}\0'.encode())
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            h.update(block)
    if h.hexdigest() != digest:
        raise ValueError('Unexpected voice asset checksum')


@lru_cache(maxsize=1)
def verified_path():
    for name in FILES:
        verify(ROOT / name, name)
    return str(ROOT)


def install():
    import requests
    ROOT.mkdir(parents=True, exist_ok=True)
    for name, (size, _) in FILES.items():
        target = ROOT / name
        if not target.exists():
            url = f'https://huggingface.co/Systran/faster-whisper-base/resolve/{REVISION}/{name}'
            temp = target.with_suffix(target.suffix+'.partial')
            with requests.get(url, stream=True, timeout=(10, 75)) as response:
                if not response.ok:
                    raise RuntimeError(f'Public asset returned HTTP {response.status_code}')
                with temp.open('wb') as stream:
                    for block in response.iter_content(1024*512):
                        if stream.tell() + len(block) > size:
                            raise ValueError('Oversized voice asset')
                        stream.write(block)
            verify(temp, name)
            temp.replace(target)
        verify(target, name)
        print('Verified', name, size, flush=True)


if __name__ == '__main__':
    install()
