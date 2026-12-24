#!/usr/bin/env python3
"""Usage: python check_map.py path/to/mod/asturias_universalis   (read-only)"""
import os, re, struct, sys

root = sys.argv[1]
bad = []

def path(p): return os.path.join(root, *p.split('/'))
def text(p):
    with open(path(p), encoding='latin-1') as f:
        return re.sub(r'#.*', '', f.read())
def bmp(p):
    with open(path(p), 'rb') as f: d = f.read()
    off = struct.unpack_from('<I', d, 10)[0]
    w, h = struct.unpack_from('<ii', d, 18)
    bits = struct.unpack_from('<H', d, 28)[0]
    stride = (w * bits + 31) // 32 * 4
    rows = [d[off+y*stride : off+y*stride+w*bits//8] for y in range(abs(h))]
    return w, abs(h), bits, rows

if not os.path.isfile(path('map/default.map')):
    sys.exit('No map/default.map here: wrong folder, or the file is missing.')
dm = text('map/default.map')
def num(k): return int(re.search(r'\b%s\s*=\s*(\d+)' % k, dm).group(1))
W, H, MAX = num('width'), num('height'), num('max_provinces')
if W % 256 or H % 256: bad.append(f'map size {W}x{H} is not a multiple of 256')

images = {}
for name, bits, div in [('provinces',24,1), ('heightmap',8,1), ('terrain',8,1),
                        ('rivers',8,1), ('world_normal',24,2), ('trees',8,0)]:
    p = f'map/{name}.bmp'
    if not os.path.isfile(path(p)):
        bad.append(f'{p} missing (the vanilla 5632x2048 version gets used)'); continue
    w, h, b, rows = images[name] = bmp(p)
    if b != bits: bad.append(f'{p} is {b}-bit, must be {bits}-bit')
    if div and (w, h) != (W//div, H//div):
        bad.append(f'{p} is {w}x{h}, must be {W//div}x{H//div}')

if (W, H) != (5632, 2048):
    for s in ['colormap_autumn','colormap_spring','colormap_summer','colormap_winter','colormap_water']:
        p = f'map/terrain/{s}.dds'
        if not os.path.isfile(path(p)): bad.append(f'{p} missing: vanilla one does not fit {W}x{H}'); continue
        with open(path(p), 'rb') as f: h, w = struct.unpack_from('<II', f.read(20), 12)
        if (w, h) != (W//2, H//2): bad.append(f'{p} is {w}x{h}, must be {W//2}x{H//2}')
    if not os.path.isfile(path('map/lakes/00_lakes.txt')):
        bad.append('map/lakes/00_lakes.txt missing: vanilla lake coordinates get used (add an empty file)')

ids, colours = set(), {}
for line in text('map/definition.csv').splitlines()[1:]:
    c = line.split(';')
    if len(c) < 4 or not c[0].strip(): continue
    i, rgb = int(c[0]), tuple(int(v) for v in c[1:4])
    if i in ids: bad.append(f'definition.csv: ID {i} twice')
    if rgb in colours: bad.append(f'definition.csv: IDs {colours[rgb]} and {i} share a colour')
    ids.add(i); colours[rgb] = i
if not ids: sys.exit('definition.csv has no provinces (it must be separated by semicolons)')
if MAX <= max(ids): bad.append(f'max_provinces={MAX}, must be above {max(ids)}')

if 'provinces' in images and images['provinces'][2] == 24:
    used = set()
    for r in images['provinces'][3]:
        used.update(r[i:i+3] for i in range(0, len(r), 3))
    used = {(c[2], c[1], c[0]) for c in used}
    for c in used:
        if c in [(0,0,0), (255,255,255)]: bad.append(f'provinces.bmp has forbidden colour {c}')
        elif c not in colours: bad.append(f'provinces.bmp colour {c} is not in definition.csv')
    unpainted = sorted(i for c, i in colours.items() if c not in used)
    if unpainted: bad.append(f'IDs with no pixels on the map: {unpainted[:20]}')

if 'rivers' in images and images['rivers'][2] == 8 and not any(p < 12 for r in images['rivers'][3] for p in r):
    bad.append('rivers.bmp has no river pixels: the wiki says to paint at least one')
if 'trees' in images and images['trees'][2] == 8 and not any(any(r) for r in images['trees'][3]):
    bad.append('trees.bmp has no trees: paint at least a few')

def check_ids(p, found):
    missing = sorted(set(found) - ids)
    if missing: bad.append(f'{p} uses IDs not in definition.csv: {missing[:20]}')

for f in ['area', 'climate', 'continent']:
    p = f'map/{f}.txt'
    if not os.path.isfile(path(p)): bad.append(f'{p} missing'); continue
    t = re.sub(r'color\s*=\s*\{[^}]*\}', '', text(p))
    check_ids(p, [int(n) for b in re.findall(r'\{([^{}]*)\}', t) for n in re.findall(r'\b\d+\b', b)])
for key in ['sea_starts', 'lakes']:
    m = re.search(r'\b%s\s*=\s*\{([^}]*)\}' % key, dm)
    if m: check_ids(f'default.map {key}', map(int, m.group(1).split()))
if os.path.isfile(path('map/positions.txt')):
    check_ids('map/positions.txt', map(int, re.findall(r'\b(\d+)\s*=\s*\{', text('map/positions.txt'))))
else: bad.append('map/positions.txt missing')
if os.path.isfile(path('map/adjacencies.csv')):
    rows = [l for l in text('map/adjacencies.csv').splitlines()[1:] if l.split(';')[0].strip().isdigit()]
    if not rows: bad.append('adjacencies.csv needs at least one real entry')
    check_ids('map/adjacencies.csv', [int(v) for l in rows for v in l.split(';')[:2]])
else: bad.append('map/adjacencies.csv missing')

n = 'common/natives/00_natives.txt'
if not os.path.isfile(path(n)):
    mod = text('descriptor.mod') if os.path.isfile(path('descriptor.mod')) else ''
    if 'common/natives' not in mod: bad.append(f'{n} missing: vanilla natives still load')
else:
    check_ids(n, [int(v) for b in re.findall(r'provinces\s*=\s*\{([^}]*)\}', text(n)) for v in b.split()])

print('\n'.join(bad) if bad else 'No problems found by these checks.')
