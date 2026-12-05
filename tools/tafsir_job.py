# Mirror one tafsir into the bucket: one gzip file per surah holding a JSON array of the ayah texts (text unchanged).
import json, os, re, subprocess, sys, urllib.request, concurrent.futures as cf
import zopfli.gzip as zg
k = sys.argv[1]
cfg = json.load(open('audio-config.json'))
AYS = [7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6]
SRC = 'https://cdn.jsdelivr.net/gh/spa5k/tafsir_api@main/tafsir/'
os.makedirs('out', exist_ok=True)
def one(s):
    import time
    urls = [f'https://raw.githubusercontent.com/spa5k/tafsir_api/main/tafsir/{k}/{s}.json', f'{SRC}{k}/{s}.json']
    for a in range(8):
        try:
            rq = urllib.request.Request(urls[a % 2], headers={'User-Agent': 'Mozilla/5.0 (musaed-almumin mirror)'})
            j = json.load(urllib.request.urlopen(rq, timeout=90)); break
        except Exception as ex:
            err = ex; time.sleep(2 + 3 * a)
    else: raise SystemExit(f'fetch failed {k} {s}: {err!r}')
    items = j if isinstance(j, list) else j.get('ayahs', [])
    arr = [''] * AYS[s - 1]
    for i, x in enumerate(items):
        try: n = int(x.get('ayah'))
        except Exception: n = i + 1
        if 1 <= n <= len(arr): arr[n - 1] = re.sub(r'\[\[.*?\]\]', '', (x.get('text') or '')).strip()
    raw = json.dumps(arr, ensure_ascii=False, separators=(',', ':')).encode()
    z = zg.compress(raw, numiterations=10)
    open(f'out/{s}.gz', 'wb').write(z)
    return len(raw), len(z), sum(1 for t in arr if t)
with cf.ThreadPoolExecutor(3) as ex: res = list(ex.map(one, range(1, 115)))
info = {'k': k, 'files': 114, 'raw': sum(r[0] for r in res), 'bytes': sum(r[1] for r in res), 'ayahs': sum(r[2] for r in res)}
ep = ['--endpoint-url', cfg['endpoint']]
dst = f"s3://{cfg['bucket']}/d/taf/{k}/"
subprocess.run(['aws', 's3', 'cp', 'out/', dst, '--recursive', '--acl', 'public-read', '--content-type', 'application/gzip',
                '--cache-control', 'public, max-age=604800', '--only-show-errors'] + ep, check=True)
open('info.json', 'w').write(json.dumps(info))
subprocess.run(['aws', 's3', 'cp', 'info.json', dst + 'info.json', '--acl', 'public-read', '--content-type', 'application/json',
                '--cache-control', 'no-cache', '--only-show-errors'] + ep, check=True)
print(info)
