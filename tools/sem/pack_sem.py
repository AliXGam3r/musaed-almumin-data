# حزمة «البحث الذكي» في الأحاديث (نموذجنا المحلي): sem.v<N>.mpk من tools/sem/model/v<N>/ بالصيغة MPK1 نفسها، ووصفها يُدمج في فهرس الحِزم.
#   pack_sem.py <مجلد النموذج> <مجلد الإخراج> [فهرس الحِزم الحالي: مسار أو رابط]
# الملفات داخل الحزمة: sem/meta.json ، sem/vocab.txt ، sem/w.<i> (جدول الكلمات) ، sem/d.<i> (متجهات الأحاديث) — كل قطعة 1MB في كتلة مستقلة.
import json, os, sys, hashlib, struct, urllib.request, zstandard as zstd
M = sys.argv[1].rstrip('/') + '/'; O = sys.argv[2].rstrip('/') + '/'; LIVE = sys.argv[3] if len(sys.argv) > 3 else ''
os.makedirs(O, exist_ok=True)
meta = json.load(open(M + 'meta.json', encoding='utf8')); PV = int(meta.get('v', 1)); CH = 1 << 20
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).encode('utf8')
W = open(M + 'w.i8', 'rb').read(); Dv = open(M + 'docs.i8', 'rb').read(); vocab = open(M + 'vocab.txt', 'rb').read()
assert len(W) == meta['V'] * meta['D'] and len(Dv) == meta['n'] * meta['D'] and len(vocab.decode('utf8').split('\n')) == meta['V']
files = {}; blocks = []; body = []; off = 0; raw = 0; c = zstd.ZstdCompressor(level=19)
def block(parts):      # parts: [(path, data)] في كتلة واحدة
    global off, raw
    cl = 0
    for p, d in parts: files[p] = [len(blocks), cl, len(d)]; cl += len(d)
    z = c.compress(b''.join(d for _, d in parts)); blocks.append([off, len(z), cl]); body.append(z); off += len(z); raw += cl
wch = [W[i:i + CH] for i in range(0, len(W), CH)]; dch = [Dv[i:i + CH] for i in range(0, len(Dv), CH)]
m2 = {'v': PV, 'tok': meta.get('tok', 1), 'D': meta['D'], 'n': meta['n'], 'V': meta['V'], 'thr': meta['thr'], 'wn': len(wch), 'dn': len(dch), 'model': 'musaed-sem-v%d (طالب مقطَّر من %s)' % (PV, meta.get('model', ''))}
block([('sem/meta.json', J(m2)), ('sem/vocab.txt', vocab)])
for i, x in enumerate(wch): block([(f'sem/w.{i}', x)])
for i, x in enumerate(dch): block([(f'sem/d.{i}', x)])
idx = zstd.ZstdCompressor(level=19).compress(J({'v': PV, 'name': 'sem', 'blocks': blocks, 'files': files}))
fn = f'{O}sem.v{PV}.mpk'; h = hashlib.sha256()
with open(fn, 'wb') as f:
    for part in [b'MPK1', struct.pack('<I', len(idx)), idx] + body: f.write(part); h.update(part)
ent = {'id': 'sem', 'file': os.path.basename(fn), 'bytes': os.path.getsize(fn), 'raw': raw, 'files': len(files), 'sha256': h.hexdigest(), 'v': PV}
man = None
if LIVE:
    try: man = json.load(urllib.request.urlopen(urllib.request.Request(LIVE, headers={'User-Agent': 'musaed'}), timeout=40)) if LIVE.startswith('http') else json.load(open(LIVE, encoding='utf8'))
    except Exception as e: raise SystemExit(f'cannot read current manifest: {e!r}')
    man['packs'] = [p for p in man['packs'] if p['id'] != 'sem']; i = next((k + 1 for k, p in enumerate(man['packs']) if p['id'] == 'core'), 0); man['packs'].insert(i, ent)
    open(O + 'manifest.json', 'w').write(json.dumps(man, ensure_ascii=False))
print('sem pack', ent['file'], 'files', ent['files'], 'raw %.2fMB' % (raw / 1e6), 'pack %.2fMB' % (ent['bytes'] / 1e6), ent['sha256'][:12], '| manifest packs', [p['id'] for p in man['packs']] if man else '-')
