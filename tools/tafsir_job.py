# Mirror one tafsir into the bucket: one gzip file per surah holding a JSON array of the ayah texts (text unchanged).
import json, os, re, subprocess, sys, urllib.request, concurrent.futures as cf
import zopfli.gzip as zg
k = sys.argv[1]
cfg = json.load(open('audio-config.json'))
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
    arr = [re.sub(r'\[\[.*?\]\]', '', (x.get('text') or '')).strip() for x in (j if isinstance(j, list) else j.get('ayahs', []))]
    raw = json.dumps(arr, ensure_ascii=False, separators=(',', ':')).encode()
    z = zg.compress(raw, numiterations=10)
    open(f'out/{s}.gz', 'wb').write(z)
    return len(raw), len(z), len(arr)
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
