# تدقيق مستقل لعيّنة من خلاصات التدبّر عبر Claude API (دفعات). يعمل داخل GitHub Actions فقط.
#   verify.py <ملف الطلب.json>   الطلب: {"action":"verify","groups":[{"taf","units":[{"cid","i","sum":{آية:خلاصة}}]}], ...}
# لا يُطبع أي رمز دخول ولا أي نص تفسير.
import json, os, re, sys, time, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
REQF = sys.argv[1]
import batch as B, build_inputs as BI
REQ = json.load(open(REQF, encoding='utf8'))
MODEL = REQ.get('model') or 'claude-fable-5-2'; EFFORT = REQ.get('effort') or 'high'; MAXTOK = int(REQ.get('max_tokens') or 60000)
RES = os.path.join(HERE, 'res'); os.makedirs(RES, exist_ok=True)
SYS = open(os.path.join(HERE, 'VERIFY.md'), encoding='utf8').read()
_F = {}
def blocks(cid):
    if cid not in _F:
        b = BI.build(cid)
        if hashlib.sha256(b).hexdigest() != BI.JOBS[cid]['sha']: raise SystemExit('input mismatch ' + cid)
        _F[cid] = [x for x in re.split(r'(?m)^(?=### )', b.decode('utf8')) if x.strip()]
    return _F[cid]
def build():
    reqs = []; exp = {}; tot = 0
    for gi, g in enumerate(REQ['groups']):
        parts = []; keys = []
        for u in g['units']:
            blk = blocks(u['cid'])[u['i']]
            have = re.findall(r'(?m)^\[(\d+:\d+)\]', blk)
            if have != list(u['sum']): raise SystemExit(f'unit keys differ {u["cid"]}#{u["i"]}')
            parts.append(blk.rstrip() + '\n=== خلاصات للتدقيق ===\n' + '\n'.join(f'[{k}] {v.strip() or "(فارغة)"}' for k, v in u['sum'].items()))
            keys += list(u['sum'])
        txt = f'اسم التفسير: {B.NAMES[g["taf"]]}\n\n' + '\n\n'.join(parts); tot += len(txt.encode('utf8'))
        cid = f'v{gi:03d}-{g["taf"]}'; exp[cid] = keys
        reqs.append({'custom_id': cid, 'params': {'model': MODEL, 'max_tokens': MAXTOK, 'output_config': {'effort': EFFORT}, 'system': SYS, 'messages': [{'role': 'user', 'content': txt}]}})
    return reqs, exp, tot
def main():
    if int(os.environ.get('GITHUB_RUN_ATTEMPT') or 1) > 1: raise SystemExit('refusing to re-submit on a re-run: push a new request file instead')
    reqs, exp, tot = build(); cap = int(REQ.get('max_bytes') or 1_500_000)
    print('requests', len(reqs), 'input bytes', tot)
    if tot > cap: raise SystemExit('input exceeds max_bytes: nothing sent')
    if REQ.get('dry'): return
    c = B.make_client(); b = c.messages.batches.create(requests=reqs); print('submitted', b.id)
    end = time.time() + float(REQ.get('wait_minutes') or 240) * 60; last = ''
    while time.time() < end:
        st = c.messages.batches.retrieve(b.id); k = st.request_counts; line = f'{k.succeeded}+{k.errored}/{len(reqs)}'
        if line != last: print('waiting |', line, flush=True); last = line
        if st.processing_status == 'ended': break
        time.sleep(40)
    else: raise SystemExit('timed out: batch ' + b.id)
    n = bad = err = 0; tin = tout = 0
    with open(f'{RES}/verify.jsonl', 'w', encoding='utf8') as W:
        for r in c.messages.batches.results(b.id):
            cid = r.custom_id
            if r.result.type != 'succeeded': bad += 1; W.write(json.dumps({'cid': cid, 'fail': r.result.type}) + '\n'); continue
            m = r.result.message; tin += m.usage.input_tokens; tout += m.usage.output_tokens
            text = ''.join(x.text for x in m.content if x.type == 'text'); got = {}
            for ln in text.replace('\r', '').split('\n'):
                mm = re.match(r'^\[(\d+:\d+)\]\s*(.*)$', ln.strip())
                if mm: got[mm.group(1)] = mm.group(2).strip()
            for k in exp[cid]:
                v = got.get(k)
                if v is None: bad += 1; W.write(json.dumps({'cid': cid, 'k': k, 'fail': 'missing'}) + '\n'); continue
                ok = v.startswith('صحيح'); n += 1; err += (not ok)
                W.write(json.dumps({'cid': cid, 'k': k, 'ok': ok, 'v': '' if ok else v}, ensure_ascii=False) + '\n')
    json.dump({'batch': b.id, 'model': MODEL, 'checked': n, 'errors': err, 'bad': bad, 'in': tin, 'out': tout}, open(f'{RES}/verify.json', 'w'))
    print('checked', n, 'flagged', err, 'bad', bad, '| tokens in/out', tin, tout)
if __name__ == '__main__': main()
