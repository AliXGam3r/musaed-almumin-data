# حزمة قسم «التدبّر» (MPK1): المعنى المختصر لكل آية من ثمانية مصادر + فائدة كل آية. تُنزَّل عند أول دخول للقسم وتُحذف متى شاء المستخدم.
#   pack_tdb.py <رقم الإصدار> <مجلد الإخراج> --src <مجلد التفاسير المحلي أو url> [--fw <مجلد نتائج الفوائد: صفحة.json>] [--sumv <إصدار حِزم الخلاصات tdb/ar-*.vN.json.gz، الافتراضي 1>]
# الملفات داخل الحزمة:
#   m.json                 وصف الحزمة والمصادر
#   t/<slug>/<سورة>.json   {"t":[نص لكل آية أو ""], "vb":[أرقام آيات منقولة بنصها], "gr":{"أول آية":آخر آية}}   (الميسّر والمختصر: النص كاملاً كما هو)
#                          gr: التفسير يجمع هذه الآيات في معنى واحد؛ نصه عند أولاها وبقيتها ""
#   i/<سورة>.json          [[عنوان، [بنود]] …] «تسمية السورة» و«من مقاصد السورة» من «التفسير الميسّر» (كانت ملحقة بتفسير أول آية)
#   f/<سورة>.json          [[فائدة، …] لكل آية]   الفائدة التي تبدأ بـ * منقولة بنصّها من كتاب «المختصر»، وغيرها مُعدّة آلياً من التفاسير
import json, os, sys, gzip, hashlib, struct, re, glob, urllib.request, zstandard as zstd
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
PV = int(sys.argv[1]); O = sys.argv[2].rstrip('/') + '/'; os.makedirs(O, exist_ok=True)
SUMV = int(sys.argv[sys.argv.index('--sumv') + 1]) if '--sumv' in sys.argv else 1
SRC = sys.argv[sys.argv.index('--src') + 1].rstrip('/') + '/'; FW = sys.argv[sys.argv.index('--fw') + 1].rstrip('/') + '/' if '--fw' in sys.argv else None
AYS = [7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6]
FULL = [('ar-tafsir-muyassar', 'التفسير الميسّر'), ('ar-tafsir-al-mukhtasar', 'المختصر في التفسير')]
SUM = [('ar-tafseer-al-saddi', 'تفسير السعدي'), ('ar-tafsir-ibn-kathir', 'تفسير ابن كثير'), ('ar-tafsir-al-baghawi', 'تفسير البغوي'), ('ar-tafseer-al-qurtubi', 'تفسير القرطبي'), ('ar-tafsir-al-tabari', 'تفسير الطبري'), ('ar-tafsir-al-wasit', 'التفسير الوسيط')]
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).encode('utf8')
def get(slug, s):
    p = f'{SRC}{slug}/{s}.gz'
    raw = urllib.request.urlopen(urllib.request.Request(p, headers={'User-Agent': 'musaed'}), timeout=60).read() if SRC.startswith('http') else open(p, 'rb').read()
    return json.loads(gzip.decompress(raw))
clean = lambda t: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', re.sub(r'\[\[.*?\]\]', ' ', t))).strip()
files = {}; blocks = []; body = []; off = 0; raw = 0; c = zstd.ZstdCompressor(level=19)
def block(parts):
    global off, raw
    cl = 0
    for p, d in parts: files[p] = [len(blocks), cl, len(d)]; cl += len(d)
    z = c.compress(b''.join(d for _, d in parts)); blocks.append([off, len(z), cl]); body.append(z); off += len(z); raw += cl
def flush(parts, cap=900_000):      # كتل بحجم معتدل: فتح سورة لا يفكّ إلا كتلتها
    cur = []; n = 0
    for p, d in parts:
        if cur and n + len(d) > cap: block(cur); cur = []; n = 0
        cur.append((p, d)); n += len(d)
    if cur: block(cur)
def intro_split(t):      # الميسّر: «تسمية السورة» و«من مقاصد السورة» ثم «[التفسير]» قبل تفسير أول آية (ومع كل آيات مجموعتها)
    ps = [x.strip() for x in t.split('\n\n') if x.strip()]
    if not ps or ps[0] != 'تسمية السورة': return None, t
    if '[التفسير]' in ps: i = ps.index('[التفسير]'); return ps[:i], '\n\n'.join(ps[i + 1:])
    return ps[:-1], ps[-1]
stat = {}; INTRO = {}; ngr = {}
for slug, name in FULL:
    parts = []; n = 0; ngr[slug] = 0
    for s in range(1, 115):
        arr = get(slug, s); assert len(arr) == AYS[s - 1], (slug, s); t = []
        for i, x in enumerate(arr):
            hd, bd = intro_split(x)
            if hd is not None:
                sec = []
                for h in hd:
                    if h.startswith('•'): assert sec, (slug, s); sec[-1][1].append(clean(h.lstrip('•')))
                    else: sec.append([clean(h), []])
                assert [h for h, _ in sec] == ['تسمية السورة', 'من مقاصد السورة'] and all(b for _, b in sec), (slug, s, i)
                if s in INTRO: assert INTRO[s] == sec, (slug, s, i)
                else: assert i == 0, (slug, s, i); INTRO[s] = sec
            t.append(clean(bd))
        assert all(t), (slug, s); gr = {}; i = 0
        while i < len(t):        # آيات متتالية بتفسير واحد: يبقى النص عند أولاها
            j = i
            while j + 1 < len(t) and t[j + 1] == t[i]: j += 1
            if j > i:
                gr[str(i + 1)] = j + 1; ngr[slug] += 1
                for x in range(i + 1, j + 1): t[x] = ''
            i = j + 1
        o = {'t': t}
        if gr: o['gr'] = gr
        n += sum(1 for x in t if x); parts.append((f't/{slug}/{s}.json', J(o)))
    flush(parts); stat[slug] = n
assert sorted(INTRO) == list(range(1, 115)), len(INTRO)
flush([(f'i/{s}.json', J(INTRO[s])) for s in range(1, 115)])
for slug, name in SUM:
    d = json.load(gzip.open(f'{ROOT}/tdb/{slug}.v{SUMV}.json.gz', 'rt', encoding='utf8')); parts = []; n = 0
    for s in range(1, 115):
        t = d['t'][str(s)]; assert len(t) == AYS[s - 1]; o = {'t': t}; n += sum(1 for x in t if x)
        if d.get('vb', {}).get(str(s)): o['vb'] = d['vb'][str(s)]
        parts.append((f't/{slug}/{s}.json', J(o)))
    flush(parts); stat[slug] = n
# الفوائد
BOOK = json.load(gzip.open(f'{HERE}/fw_book.json.gz', 'rt', encoding='utf8')); PAGES = {int(k): v for k, v in json.load(gzip.open(f'{HERE}/pages.json.gz', 'rt', encoding='utf8')).items()}
F = {s: [[] for _ in range(AYS[s - 1])] for s in range(1, 115)}; nb = na = npg = 0
if FW:
    for p in range(1, 605):
        fp = f'{FW}{p}.json'
        if not os.path.exists(fp): continue
        A = json.load(open(fp, encoding='utf8')); npg += 1; bk = BOOK['p'].get(str(p)) or []
        for k, items in A.items():
            s, a = map(int, k.split(':'))
            for it in items:
                if it.startswith('*'): F[s][a - 1].append('*' + bk[int(it[1:]) - 1]); nb += 1
                else:
                    x = re.sub(r'\s+', ' ', it).strip()
                    if x and x[-1] not in '.!؟…»': x += '.'
                    F[s][a - 1].append(x); na += 1
flush([(f'f/{s}.json', J(F[s])) for s in range(1, 115)])
meta = {'v': PV, 'src': [{'k': k, 'n': n, 'full': 1} for k, n in FULL] + [{'k': k, 'n': n} for k, n in SUM], 'fw': {'pages': npg, 'book': nb, 'ai': na, 'src': BOOK['src']}, 'n': stat, 'intro': 'ar-tafsir-muyassar', 'gr': ngr, 'sumv': SUMV}
block([('m.json', J(meta))])
idx = zstd.ZstdCompressor(level=19).compress(J({'v': PV, 'name': 'tdb', 'blocks': blocks, 'files': files}))
fn = f'{O}tdb.v{PV}.mpk'; h = hashlib.sha256()
with open(fn, 'wb') as f:
    for part in [b'MPK1', struct.pack('<I', len(idx)), idx] + body: f.write(part); h.update(part)
ent = {'id': 'tdb', 'file': os.path.basename(fn), 'bytes': os.path.getsize(fn), 'raw': raw, 'files': len(files), 'sha256': h.hexdigest(), 'v': PV}
open(O + 'manifest.json', 'w').write(json.dumps({'v': PV, 'packs': [ent], 'fw': meta['fw']}, ensure_ascii=False))
print('tdb pack', ent['file'], 'files', ent['files'], 'blocks', len(blocks), 'raw %.2fMB' % (raw / 1e6), 'pack %.2fMB' % (ent['bytes'] / 1e6), ent['sha256'][:12], '| fawaid pages', npg, 'book', nb, 'ai', na, '|', stat)
