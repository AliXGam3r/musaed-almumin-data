# يفحص تلاوة قارئ واحد (ملفات السور المضغوطة على خادمنا): فجوات الصمت الميت عند نهايات الآيات، ومؤشرات صفاء الصوت.
# الناتج: d/sil/<id>.v1.json.gz  = {"id","dead":{سورة:[[بداية_مللي,مدة_مللي],…]},"stat":{…}}  (لا يُعدَّل أي صوت هنا)
import json, os, subprocess, sys, gzip, glob, numpy as np, concurrent.futures as cf
rid = sys.argv[1]
cfg = json.load(open('audio-config.json'))
BASE = f"https://{cfg['bucket']}.fra1.digitaloceanspaces.com/{cfg.get('prefix','a')}/{rid}/"
SR = 16000; FR = 320  # 20ms
def db(x): return 20 * np.log10(np.maximum(x, 1e-7))
def one(s):
    u = BASE + f'{s:03d}.ogg'
    for attempt in range(4):
        p = subprocess.run(['ffmpeg', '-v', 'error', '-i', u, '-vn', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True)
        if p.returncode == 0 and len(p.stdout) > 3200: break
    else:
        return s, None
    x = np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    n = len(x) // FR
    fr = x[:n * FR].reshape(n, FR)
    rms = np.sqrt((fr * fr).mean(1)); d = db(rms)
    voiced = d > -38
    if voiced.sum() < 50: return s, None
    sp = float(np.median(d[voiced])); floor = float(np.percentile(d, 3))
    def runs(mask, minfr):
        out = []; i = 0; m = mask.astype(np.int8); e = np.diff(np.concatenate([[0], m, [0]])); st = np.where(e == 1)[0]; en = np.where(e == -1)[0]
        for a, b in zip(st, en):
            if b - a >= minfr: out.append((int(a), int(b)))
        return out
    dead = runs(d < -66, 10)            # صمت ميت (رقمي) ≥ 200ms
    quiet = runs(d < sp - 32, 15)       # سكتة طبيعية ≥ 300ms
    # قفزة مفاجئة بعد صمت ميت = بداية مقطوعة (نقرة)
    clicks = 0
    for a, b in dead:
        if b + 1 < n and d[b] - d[b - 1] > 30: clicks += 1
    peak = float(np.abs(x).max()); clip = int((np.abs(x) > 0.985).sum())
    return s, {'dur': round(n * 0.02, 1), 'dead': [[a * 20, (b - a) * 20] for a, b in dead], 'nq': len(quiet),
               'qs': round(sum(b - a for a, b in quiet) * 0.02, 1), 'sp': round(sp, 1), 'floor': round(floor, 1), 'peak': round(peak, 3), 'clip': clip, 'clk': clicks}
def band(s):
    # عرض النطاق الفعلي من أول 100 ثانية (48k)
    u = BASE + f'{s:03d}.ogg'
    p = subprocess.run(['ffmpeg', '-v', 'error', '-t', '100', '-i', u, '-vn', '-ac', '1', '-ar', '48000', '-f', 's16le', '-'], capture_output=True)
    x = np.frombuffer(p.stdout, dtype=np.int16).astype(np.float32)
    if len(x) < 48000 * 5: return None
    N = 4096; k = len(x) // N; S = np.abs(np.fft.rfft(x[:k * N].reshape(k, N) * np.hanning(N), axis=1)) ** 2
    ps = S.mean(0); c = np.cumsum(ps) / ps.sum(); f = np.fft.rfftfreq(N, 1 / 48000)
    return [int(f[np.searchsorted(c, q)]) for q in (0.95, 0.99, 0.999)]
with cf.ThreadPoolExecutor(3) as ex: res = dict(ex.map(one, range(1, 115)))
ok = {s: r for s, r in res.items() if r}
tot = sum(r['dur'] for r in ok.values())
out = {'id': rid, 'v': 1, 'files': len(ok), 'missing': [s for s, r in res.items() if not r],
       'dead': {str(s): r['dead'] for s, r in ok.items() if r['dead']},
       'stat': {'hours': round(tot / 3600, 2), 'dead_n': sum(len(r['dead']) for r in ok.values()),
                'dead_s': round(sum(sum(g[1] for g in r['dead']) for r in ok.values()) / 1000, 1),
                'quiet_n': sum(r['nq'] for r in ok.values()), 'quiet_s': round(sum(r['qs'] for r in ok.values()), 1),
                'speech_db': round(float(np.median([r['sp'] for r in ok.values()])), 1), 'floor_db': round(float(np.median([r['floor'] for r in ok.values()])), 1),
                'peak': max(r['peak'] for r in ok.values()), 'clip': sum(r['clip'] for r in ok.values()), 'clicks': sum(r['clk'] for r in ok.values()),
                'band': [band(s) for s in (2, 36, 78)]}}
os.makedirs('out', exist_ok=True)
fn = f'out/{rid}.v1.json.gz'
gzip.open(fn, 'wb', 9).write(json.dumps(out, separators=(',', ':')).encode())
print(json.dumps(out['stat']), 'missing', out['missing'], os.path.getsize(fn))
ep = ['--endpoint-url', cfg['endpoint']]
subprocess.run(['aws', 's3', 'cp', fn, f"s3://{cfg['bucket']}/d/sil/{rid}.v1.json.gz", '--acl', 'public-read', '--content-type', 'application/gzip',
                '--cache-control', 'no-cache', '--only-show-errors'] + ep, check=True)
