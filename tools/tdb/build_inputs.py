# يعيد بناء ملفات إدخال التلخيص كما هي تماماً: ينزّل نص التفسير من خادمنا، يقصّه بالدوال نفسها، ويتحقق بـ sha256.
#   build_inputs.py <معرّفات مفصولة بفاصلة | all> [--src مجلد محلي بدل التنزيل]
# لا يُطبع أي نص من التفسير في السجل.
import gzip, hashlib, json, os, sys, urllib.request, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prep_lib as P
BASE = os.environ.get('TDB_SRC_URL') or 'https://musaed-audio.fra1.digitaloceanspaces.com/d/taf/'
JOBS = json.load(gzip.open(os.path.join(HERE, 'jobs.json.gz'), 'rt', encoding='utf8'))
OUT = os.environ.get('TDB_IN') or 'in'
LOCAL = sys.argv[sys.argv.index('--src') + 1] if '--src' in sys.argv else None
_C = {}
def surah(taf, s):
    k = (taf, s)
    if k not in _C:
        slug = P.TAF[taf]
        if LOCAL: raw = open(f'{LOCAL}/{slug}/{s}.gz', 'rb').read()
        else:
            for a in range(6):
                try:
                    rq = urllib.request.Request(f'{BASE}{slug}/{s}.gz', headers={'User-Agent': 'musaed-almumin tdb'})
                    raw = urllib.request.urlopen(rq, timeout=60).read(); break
                except Exception as ex:
                    err = ex; time.sleep(2 + 2 * a)
            else: raise SystemExit(f'fetch failed {slug}/{s}: {err!r}')
        _C[k] = json.loads(gzip.decompress(raw))
    return _C[k]
def build(cid):
    taf = cid.split('-')[0]; J = JOBS[cid]; blocks = []
    if J.get('m') == 'full':      # الجولة الثانية: نص الوحدة كاملاً، والمطلوب آيات محددة والباقي للسياق
        for s, a1, a2, req in J['u']:
            arr = surah(taf, s); t = arr[a1 - 1]
            if any(arr[a - 1] != t and not (J.get('j') and not arr[a - 1].strip()) for a in range(a1, a2 + 1)): raise SystemExit(f'{cid}: unit {s}:{a1}-{a2} is not one text')
            hd = f'### سورة {P.SN[s-1]} ({s}) | الآيات {a1}' + (f'-{a2}' if a2 > a1 else '')
            ay = '\n'.join((f'[{s}:{a}] ' if a in req else f'({s}:{a}) ') + P.AYT[f'{s}:{a}'] for a in range(a1, a2 + 1))
            blocks.append(hd + '\n' + ay + '\n--- نص التفسير (كامل) ---\n' + '\n'.join(P.plain(x) for x in P.paras(t)) + '\n')
        return '\n'.join(blocks).encode('utf8')
    for s, a1, a2 in J['u']:
        arr = surah(taf, s); t = arr[a1 - 1]
        if any(arr[a - 1] != t for a in range(a1, a2 + 1)): raise SystemExit(f'{cid}: unit {s}:{a1}-{a2} is not one text')
        e, _, _ = P.extract(taf, s, a1, a2, t)
        hd = f'### سورة {P.SN[s-1]} ({s}) | الآيات {a1}' + (f'-{a2}' if a2 > a1 else '')
        ay = '\n'.join(f'[{s}:{a}] {P.AYT[f"{s}:{a}"]}' for a in range(a1, a2 + 1))
        blocks.append(hd + '\n' + ay + '\n--- نص التفسير ---\n' + e + '\n')
    return '\n'.join(blocks).encode('utf8')
if __name__ == '__main__':
    sel = sys.argv[1] if len(sys.argv) > 1 else 'all'
    ids = sorted(JOBS) if sel == 'all' else [x.strip() for x in sel.split(',') if x.strip()]
    ok = bad = 0
    for cid in ids:
        if cid not in JOBS: print('unknown id', cid); bad += 1; continue
        b = build(cid); h = hashlib.sha256(b).hexdigest()
        if h != JOBS[cid]['sha']: print('MISMATCH', cid, len(b), JOBS[cid]['n']); bad += 1; continue
        taf, name = cid.split('-', 1); os.makedirs(f'{OUT}/{taf}', exist_ok=True)
        open(f'{OUT}/{taf}/{name}.txt', 'wb').write(b); ok += 1
    print('inputs ok', ok, 'bad', bad)
    if bad: sys.exit(1)
