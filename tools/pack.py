"""Shrinks an exported .glb and embeds it in index.html (used by the build_*.py scripts).

Positions snap to 1/4 mm, normals to 1/127 and colours to 8 bits, which the eye cannot
tell apart but gzip can: the page stays one file and downloads several times faster.
"""
import base64, gzip, json, os, re, struct
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TYPES = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}

def shrink(data):
    n = struct.unpack_from('<I', data, 12)[0]
    g = json.loads(data[20:20 + n]); blob = data[28 + n:]
    kind = {a: name for m in g['meshes'] for p in m['primitives'] for name, a in p['attributes'].items()}
    out, views = b'', []
    for i, a in enumerate(g['accessors']):
        v = g['bufferViews'][a['bufferView']]; w = WIDTH[a['type']]
        x = np.frombuffer(blob, TYPES[a['componentType']], a['count'] * w, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, w)
        name = kind.get(i, '')
        if name == 'POSITION':
            x = (np.round(x * 4096) / 4096).astype('<f4'); a['min'], a['max'] = x.min(0).tolist(), x.max(0).tolist()
        elif name == 'NORMAL': x = (np.round(x * 127) / 127).astype('<f4')
        elif name.startswith('TEXCOORD'): x = (np.round(x * 4096) / 4096).astype('<f4')
        elif name.startswith('COLOR'):
            x = x.astype('f8') / (1 if a['componentType'] == 5126 else np.iinfo(x.dtype).max)
            if w == 3: x = np.c_[x, np.ones(len(x))]
            x = np.round(np.clip(x, 0, 1) * 255).astype('u1'); a.update(componentType=5121, normalized=True, type='VEC4')
        raw = x.tobytes(); view = {'buffer': 0, 'byteOffset': len(out), 'byteLength': len(raw)}
        if 'target' in v: view['target'] = v['target']
        views.append(view); out += raw + b'\0' * (-len(raw) % 4)
        a['bufferView'] = i; a.pop('byteOffset', None)
    g['bufferViews'] = views; g['buffers'] = [{'byteLength': len(out)}]
    j = json.dumps(g, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
    return struct.pack('<4sII', b'glTF', 2, 28 + len(j) + len(out)) + struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(out), b'BIN\0') + out

def embed(name):
    path = os.path.join(ROOT, 'assets', name + '.glb')
    data = shrink(open(path, 'rb').read()); open(path, 'wb').write(data)
    z = gzip.compress(data, 9, mtime=0)
    page = os.path.join(ROOT, 'index.html'); html = open(page, encoding='utf8').read()
    tag = f'<script type="text/plain" id="{name}-glb">'
    new, n = re.subn(re.escape(tag) + r'.*?</script>', lambda m: tag + base64.b64encode(z).decode() + '</script>', html, flags=re.S)
    assert n == 1, f'index.html has no slot for {name}'
    if new != html: open(page, 'w', encoding='utf8').write(new)
    print(f'{name}: {len(data) // 1024} KB, embedded as {len(z) // 1024} KB')
