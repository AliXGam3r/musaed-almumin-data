# Compress one reciter to Opus 32k mono and upload it to the audio bucket.
import json, os, subprocess, sys, glob, concurrent.futures as cf
rid = sys.argv[1]
cfg = json.load(open('audio-config.json'))
rec = sorted(glob.glob('recitations.v*.json'), key=lambda f: int(f.split('.v')[1].split('.')[0]))[-1]
e = {x['id']: x for x in json.load(open(rec))['list']}[rid]
os.makedirs('out', exist_ok=True)
def url(s): return e['base'] + f'{s:03d}.mp3' if e.get('base') else e['tracks'][s - 1]
def enc(s):
    o = f'out/{s:03d}.ogg'
    for attempt in range(3):
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', url(s), '-vn', '-ac', '1', '-c:a', 'libopus', '-b:a', '32k',
                            '-vbr', 'on', '-application', 'audio', '-map_metadata', '-1', o], capture_output=True, text=True)
        if r.returncode == 0 and os.path.getsize(o) > 1000: return s, os.path.getsize(o)
    raise SystemExit(f'encode failed {rid} {s}: {r.stderr[-300:]}')
with cf.ThreadPoolExecutor(4) as ex: sizes = dict(ex.map(enc, range(1, 115)))
ep = ['--endpoint-url', cfg['endpoint']]
dst = f"s3://{cfg['bucket']}/{cfg.get('prefix', 'a')}/{rid}/"
subprocess.run(['aws', 's3', 'cp', 'out/', dst, '--recursive', '--acl', 'public-read', '--content-type', 'audio/ogg',
                '--cache-control', 'public, max-age=31536000, immutable', '--only-show-errors'] + ep, check=True)
info = {'id': rid, 'files': 114, 'bytes': sum(sizes.values())}
open('info.json', 'w').write(json.dumps(info))
subprocess.run(['aws', 's3', 'cp', 'info.json', dst + 'info.json', '--acl', 'public-read', '--content-type', 'application/json',
                '--cache-control', 'no-cache', '--only-show-errors'] + ep, check=True)
print(info)
