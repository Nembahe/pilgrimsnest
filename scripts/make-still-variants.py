"""Make 640px WebP still variants and update their manifest metadata. Requires Pillow."""
from pathlib import Path
import hashlib
import json
import re

from PIL import Image


def main():
    root = Path(__file__).resolve().parents[1]
    manifest_path = root / 'films.json'
    raw = manifest_path.read_bytes()
    newline = '\r\n' if b'\r\n' in raw else '\n'
    trailing = '\n' if raw.endswith(b'\n') else ''
    manifest = json.loads(raw.decode('utf-8'))
    output = root / 'assets/film-stills-640'
    output.mkdir(parents=True, exist_ok=True)
    expected = set()
    for video in manifest['videos']:
        identity = video['id']
        assert re.fullmatch(r'\d{19}', identity), 'Invalid video ID'
        still = video['still']
        assert still['src'] == f'assets/film-stills/{identity}.webp', 'Unexpected still path'
        source = root / still['src']
        assert hashlib.sha256(source.read_bytes()).hexdigest() == still['sha256'], 'Still content changed without verification'
        with Image.open(source) as image:
            assert image.size == (still['width'], still['height']), 'Still dimensions mismatch'
            longest = max(image.size)
            if longest <= 640:
                still.pop('variant', None)
                continue
            size = tuple(max(1, round(side * 640 / longest)) for side in image.size)
            target = output / f'{identity}.webp'
            with image.resize(size, Image.Resampling.LANCZOS) as resized:
                resized.save(target, format='WEBP', quality=80, method=6)
        expected.add(target.name)
        still['variant'] = {
            'src': f'assets/film-stills-640/{identity}.webp',
            'width': size[0],
            'height': size[1],
            'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
        }
    # This generated directory must contain exactly the current variants.
    for stale in output.glob('*.webp'):
        if stale.name not in expected:
            stale.unlink()
    text = json.dumps(manifest, indent=2, ensure_ascii=False) + trailing
    manifest_path.write_bytes(text.replace('\n', newline).encode('utf-8'))
    print(f'Wrote {len(expected)} responsive still variants and updated films.json')


if __name__ == '__main__':
    main()
