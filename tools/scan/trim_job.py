# يقيس لكل ملف آية عند قارئ «آية آية»: بداية الكلام ونهايته الفعليتين ومدة الملف (بوحدة ١٠ م.ث).
# المشغّل يستعملها ليبدأ الآية عند أول صوتها ويصلها بالتي بعدها بسكتة طبيعية دون قصّ أي صوت. لا يُعدَّل أي ملف صوتي.
# الناتج: out/<sk>.v1.json.gz = {"v":1,"k":مفتاح,"t":{سورة:[[بداية,نهاية,مدة],…]},"n":عدد,"miss":[…]}
import json, os, subprocess, sys, gzip, urllib.request, numpy as np, concurrent.futures as cf
k = sys.argv[1]; only = sys.argv[2] if len(sys.argv) > 2 else ''
sk = k.replace('/', '_')
cfg = json.load(open('audio-config.json'))
BASE = f"https://{cfg['bucket']}.fra1.digitaloceanspaces.com/{cfg.get('prefix','a')}/ay/{sk}/"
AYS = [7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6]
AYS_WARSH = [7,285,200,175,122,167,206,76,130,109,121,111,44,54,99,128,110,105,99,134,111,76,119,62,77,226,95,88,69,59,33,30,73,54,46,82,182,86,72,84,53,50,89,56,36,34,39,29,18,45,60,47,61,55,77,99,28,21,24,13,14,11,11,18,12,12,31,52,52,44,30,28,18,55,39,31,50,40,45,42,29,19,36,25,22,17,19,26,32,20,15,21,11,8,5,19,5,8,8,11,11,8,3,9,5,5,6,3,6,3,5,4,5,6]
if k.startswith('warsh/'): AYS = AYS_WARSH
SUR = [int(x) for x in only.split(',')] if only else list(range(1, 115))
os.makedirs('src', exist_ok=True); os.makedirs('out', exist_ok=True)
def one(a):
    s, v = a; fn = f'src/{s:03d}{v:03d}.ogg'
    for attempt in range(4):
        try:
            if not os.path.exists(fn) or os.path.getsize(fn) < 200: urllib.request.urlretrieve(BASE + f'{s:03d}{v:03d}.ogg', fn)
            p = subprocess.run(['ffmpeg', '-v', 'error', '-i', fn, '-vn', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True)
            if p.returncode == 0 and len(p.stdout) > 3200: break
        except Exception: pass
        try: os.remove(fn)
        except OSError: pass
    else:
        return s, v, None
    x = np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    try: os.remove(fn)
    except OSError: pass
    FR = 160; n = len(x) // FR
    d = 20 * np.log10(np.maximum(np.sqrt((x[:n * FR].reshape(n, FR) ** 2).mean(1)), 1e-7))
    pk = float(np.percentile(d, 95)); thr = max(pk - 38.0, -62.0)
    a3 = (d > thr).astype(np.int8); run = np.convolve(a3, np.ones(3, dtype=np.int8), 'valid') == 3   # ثلاثة إطارات متتالية مسموعة
    ix = np.where(run)[0]
    on, off = (int(ix[0]), int(ix[-1]) + 3) if len(ix) else (0, n)
    return s, v, [on, min(off, n), n]
todo = [(s, v) for s in SUR for v in range(1, AYS[s - 1] + 1)]
with cf.ThreadPoolExecutor(6) as ex: R = list(ex.map(one, todo))
T = {}; miss = []
for s, v, r in R:
    if r is None: miss.append(f'{s}:{v}'); r = [0, 0, 0]
    T.setdefault(str(s), []).append(r)
A = np.array([r for s, v, r in R if r is not None])
st = {'n': int(len(A)), 'lead_med': int(np.median(A[:, 0]) * 10), 'lead_p90': int(np.percentile(A[:, 0], 90) * 10), 'trail_med': int(np.median(A[:, 2] - A[:, 1]) * 10), 'trail_p90': int(np.percentile(A[:, 2] - A[:, 1], 90) * 10)} if len(A) else {}
out = {'v': 1, 'k': k, 'n': len(R) - len(miss), 'miss': miss, 'st': st, 't': T}
fn = f'out/{sk}.v1.json.gz'
gzip.open(fn, 'wb', 9).write(json.dumps(out, separators=(',', ':')).encode())
print(k, json.dumps(st), 'missing', len(miss), miss[:8], 'bytes', os.path.getsize(fn))
if len(miss) > 40: raise SystemExit('too many missing files')
