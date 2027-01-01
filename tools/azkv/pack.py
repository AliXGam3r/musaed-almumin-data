# حزمة صوت إضافي للأذكار (MPK1): مقاطع cNNN.ogg لصوت واحد. تُنزَّل عند اختيار الصوت في إعدادات الأذكار وتُحذف من «التحميلات».
#   pack.py <اسم الصوت: yas|nab> <مجلد المقاطع> <رقم الإصدار> <مجلد الإخراج>
import sys, os, json, struct, hashlib, zstandard as zstd
V, SRC, PV, O = sys.argv[1], sys.argv[2].rstrip('/') + '/', int(sys.argv[3]), sys.argv[4].rstrip('/') + '/'
os.makedirs(O, exist_ok=True)
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).encode('utf8')
files = {}; blocks = []; body = []; off = 0; raw = 0; c = zstd.ZstdCompressor(level=3)
def block(parts):
    global off, raw
    cl = 0
    for p, d in parts: files[p] = [len(blocks), cl, len(d)]; cl += len(d)
    z = c.compress(b''.join(d for _, d in parts)); blocks.append([off, len(z), cl]); body.append(z); off += len(z); raw += cl
cur = []; n = 0
for f in sorted(os.listdir(SRC)):
    if not f.endswith('.ogg'): continue
    d = open(SRC + f, 'rb').read()
    if cur and n + len(d) > 400_000: block(cur); cur = []; n = 0      # كتل صغيرة: تشغيل مقطع لا يفكّ إلا كتلته
    cur.append((f, d)); n += len(d)
if cur: block(cur)
idx = zstd.ZstdCompressor(level=19).compress(J({'v': PV, 'name': 'azk-' + V, 'blocks': blocks, 'files': files}))
fn = f'{O}azk-{V}.v{PV}.mpk'; h = hashlib.sha256()
with open(fn, 'wb') as w:
    for part in [b'MPK1', struct.pack('<I', len(idx)), idx] + body: w.write(part); h.update(part)
print(json.dumps({'id': 'azk-' + V, 'file': os.path.basename(fn), 'bytes': os.path.getsize(fn), 'files': len(files), 'sha256': h.hexdigest(), 'v': PV}))
