# Compress one verse-by-verse reciter (everyayah folder) to Opus 32k mono and upload it to the audio bucket.
import json, os, subprocess, sys, urllib.request, zipfile, concurrent.futures as cf
k = sys.argv[1]
sk = k.replace('/', '_')
cfg = json.load(open('audio-config.json'))
AYS = [7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6]
AYS_WARSH = [7,285,200,175,122,167,206,76,130,109,121,111,44,54,99,128,110,105,99,134,111,76,119,62,77,226,95,88,69,59,33,30,73,54,46,82,182,86,72,84,53,50,89,56,36,34,39,29,18,45,60,47,61,55,77,99,28,21,24,13,14,11,11,18,12,12,31,52,52,44,30,28,18,55,39,31,50,40,45,42,29,19,36,25,22,17,19,26,32,20,15,21,11,8,8,20,5,8,9,11,10,8,3,9,5,5,6,3,6,3,5,4,5,6]
if k.startswith('warsh/'): AYS = AYS_WARSH
names = [f'{s:03d}{v:03d}' for s in range(1, 115) for v in range(1, AYS[s - 1] + 1)]
os.makedirs('src', exist_ok=True); os.makedirs('out', exist_ok=True)
base = f'https://everyayah.com/data/{k}/'
try:
    subprocess.run(['curl', '-sfL', '--retry', '3', '-o', 'all.zip', base + '000_versebyverse.zip'], check=True)
    with zipfile.ZipFile('all.zip') as z:
        for n in z.namelist():
            b = os.path.basename(n)
            if b.endswith('.mp3') and b[:6].isdigit(): open('src/' + b, 'wb').write(z.read(n))
    os.remove('all.zip')
except Exception as ex:
    print('zip not used:', repr(ex)[:120])
def get(n):
    p = f'src/{n}.mp3'
    if os.path.exists(p) and os.path.getsize(p) > 200: return
    for a in range(4):
        r = subprocess.run(['curl', '-sfL', '--retry', '3', '-o', p, base + n + '.mp3'])
        if r.returncode == 0 and os.path.getsize(p) > 200: return
    if k.startswith('warsh/'):
        # this source numbers a few surahs differently; keep the files that exist
        if os.path.exists(p): os.remove(p)
        return
    raise SystemExit(f'download failed {k} {n}')
with cf.ThreadPoolExecutor(8) as ex: list(ex.map(get, names))
names = [n for n in names if os.path.exists(f'src/{n}.mp3') and os.path.getsize(f'src/{n}.mp3') > 200]
if len(names) < 6000: raise SystemExit(f'too few files for {k}: {len(names)}')
def enc(n):
    o = f'out/{n}.ogg'
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'src/{n}.mp3', '-vn', '-ac', '1', '-c:a', 'libopus', '-b:a', '32k',
                        '-vbr', 'on', '-application', 'audio', '-map_metadata', '-1', o], capture_output=True, text=True)
    if r.returncode != 0 or os.path.getsize(o) < 200: raise SystemExit(f'encode failed {k} {n}: {r.stderr[-200:]}')
    return os.path.getsize(o)
with cf.ThreadPoolExecutor(4) as ex: total = sum(ex.map(enc, names))
ep = ['--endpoint-url', cfg['endpoint']]
dst = f"s3://{cfg['bucket']}/{cfg.get('prefix', 'a')}/ay/{sk}/"
subprocess.run(['aws', 's3', 'cp', 'out/', dst, '--recursive', '--acl', 'public-read', '--content-type', 'audio/ogg',
                '--cache-control', 'public, max-age=31536000, immutable', '--only-show-errors'] + ep, check=True)
info = {'k': k, 'files': len(names), 'bytes': total}
open('info.json', 'w').write(json.dumps(info))
subprocess.run(['aws', 's3', 'cp', 'info.json', dst + 'info.json', '--acl', 'public-read', '--content-type', 'application/json',
                '--cache-control', 'no-cache', '--only-show-errors'] + ep, check=True)
print(info)
