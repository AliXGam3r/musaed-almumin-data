# تدقيق مستقل لخلاصات التدبّر عبر Claude API (دفعات). يعمل داخل GitHub Actions فقط.
#   verify.py <ملف الطلب.json> [--src مجلد محلي للتجربة]
#   الطلب: {"action":"verify","model","effort","max_tokens","wait_minutes","max_bytes","dry",
#           "groups":[…] أو "payload":"vrun/اسم.json.gz" (فيه {"groups":[…]})، "batches":[معرّفات] لجمع نتائج دفعات أُرسلت من قبل}
#   التحكيم: الطلب نفسه مع "prompt":"ADJ.md" ووحدات فيها "obj":{آية:اعتراض المدقق}؛ المخرج «صحيح» أو «تعديل | النص النهائي»
#   المجموعة: {"taf","units":[{"cid","i","sum":{آية:خلاصة}} أو {"taf","u":[سورة,من,إلى,[الآيات المطلوبة]],"sum":{…}}]}
# لا يُطبع أي رمز دخول ولا أي نص تفسير.
import json, os, re, sys, time, hashlib, gzip
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
REQF = sys.argv[1]
import batch as B, build_inputs as BI, prep_lib as P
REQ = json.load(open(REQF, encoding='utf8'))
MODEL = REQ.get('model') or 'claude-fable-5-2'; EFFORT = REQ.get('effort') or 'high'; MAXTOK = int(REQ.get('max_tokens') or 60000)
CHUNK = int(REQ.get('chunk') or 400)
RES = os.path.join(HERE, 'res'); os.makedirs(RES, exist_ok=True)
SYS = open(os.path.join(HERE, REQ.get('prompt') or 'VERIFY.md'), encoding='utf8').read()
GROUPS = REQ.get('groups') or json.load(gzip.open(os.path.join(HERE, REQ['payload']), 'rt', encoding='utf8'))['groups']
_F = {}
def blocks(cid):
    if cid not in _F:
        b = BI.build(cid)
        if hashlib.sha256(b).hexdigest() != BI.JOBS[cid]['sha']: raise SystemExit('input mismatch ' + cid)
        _F[cid] = [x for x in re.split(r'(?m)^(?=### )', b.decode('utf8')) if x.strip()]
        if len(_F) > 6: _F.pop(next(iter(_F)))
    return _F[cid]
def block_of(taf, u):
    want = set(u['sum'])
    if 'cid' in u:
        blk = blocks(u['cid'])[u['i']]
        blk = re.sub(r'(?m)^\[(\d+:\d+)\] ', lambda m: m.group(0) if m.group(1) in want else f'({m.group(1)}) ', blk)
    else:
        s, a1, a2, req = u['u']; arr = BI.surah(taf, s); t = arr[a1 - 1]
        hd = f'### سورة {P.SN[s-1]} ({s}) | الآيات {a1}' + (f'-{a2}' if a2 > a1 else '')
        ay = '\n'.join((f'[{s}:{a}] ' if f'{s}:{a}' in want else f'({s}:{a}) ') + P.AYT[f'{s}:{a}'] for a in range(a1, a2 + 1))
        blk = hd + '\n' + ay + '\n--- نص التفسير (كامل) ---\n' + '\n'.join(P.plain(x) for x in P.paras(t)) + '\n'
    have = set(re.findall(r'(?m)^\[(\d+:\d+)\] ', blk))
    if have != want: raise SystemExit(f'unit keys differ {u.get("cid") or u.get("u")}')
    if u.get('obj'):      # تحكيم: الخلاصة الحالية واعتراض المدقق عليها
        return blk.rstrip() + '\n=== خلاصات واعتراضات ===\n' + '\n'.join(f'[{k}] {v.strip() or "(فارغة)"}\nاعتراض المدقق: {u["obj"][k]}' for k, v in u['sum'].items())
    return blk.rstrip() + '\n=== خلاصات للتدقيق ===\n' + '\n'.join(f'[{k}] {v.strip() or "(فارغة)"}' for k, v in u['sum'].items())
def build():
    reqs = []; exp = {}; tot = 0
    for gi, g in enumerate(GROUPS):
        parts = [block_of(g['taf'], u) for u in g['units']]; keys = [k for u in g['units'] for k in u['sum']]
        txt = f'اسم التفسير: {B.NAMES[g["taf"]]}\n\n' + '\n\n'.join(parts); tot += len(txt.encode('utf8'))
        cid = f'v{gi:04d}-{g["taf"]}'; exp[cid] = keys
        reqs.append({'custom_id': cid, 'params': {'model': MODEL, 'max_tokens': MAXTOK, 'output_config': {'effort': EFFORT}, 'system': SYS, 'messages': [{'role': 'user', 'content': txt}]}})
        if gi % 200 == 0: print('built', gi, '/', len(GROUPS), flush=True)
    return reqs, exp, tot
def collect(c, ids, exp):
    n = bad = err = 0; tin = tout = 0
    with open(f'{RES}/verify.jsonl', 'w', encoding='utf8') as W:
        for bid in ids:
            for r in c.messages.batches.results(bid):
                cid = r.custom_id
                if cid not in exp: continue
                if r.result.type != 'succeeded': bad += 1; W.write(json.dumps({'cid': cid, 'fail': r.result.type}) + '\n'); continue
                m = r.result.message; tin += m.usage.input_tokens; tout += m.usage.output_tokens
                text = ''.join(x.text for x in m.content if x.type == 'text'); got = {}
                for ln in text.replace('\r', '').split('\n'):
                    mm = re.match(r'^\[(\d+:\d+)\]\s*(.*)$', ln.strip())
                    if mm and mm.group(1) not in got: got[mm.group(1)] = mm.group(2).strip()
                if m.stop_reason != 'end_turn': bad += 1; W.write(json.dumps({'cid': cid, 'fail': 'stop=' + str(m.stop_reason)}) + '\n')
                for k in exp[cid]:
                    v = got.get(k)
                    if v is None: bad += 1; W.write(json.dumps({'cid': cid, 'k': k, 'fail': 'missing'}) + '\n'); continue
                    ok = v.startswith('صحيح'); n += 1; err += (not ok)
                    W.write(json.dumps({'cid': cid, 'k': k, 'ok': ok, 'v': '' if ok else v}, ensure_ascii=False) + '\n')
    json.dump({'batches': ids, 'model': MODEL, 'effort': EFFORT, 'checked': n, 'errors': err, 'bad': bad, 'in': tin, 'out': tout}, open(f'{RES}/verify.json', 'w'))
    print('checked', n, 'flagged', err, 'bad', bad, '| tokens in/out', tin, tout)
def main():
    reqs, exp, tot = build(); cap = int(REQ.get('max_bytes') or 1_500_000)
    print('requests', len(reqs), 'input bytes', tot)
    if REQ.get('dry'): return
    c = B.make_client(); ids = REQ.get('batches')
    if not ids:
        if int(os.environ.get('GITHUB_RUN_ATTEMPT') or 1) > 1: raise SystemExit('refusing to re-submit on a re-run: push a new request file instead')
        if tot > cap: raise SystemExit('input exceeds max_bytes: nothing sent')
        ids = []
        for i in range(0, len(reqs), CHUNK):
            b = c.messages.batches.create(requests=reqs[i:i + CHUNK]); ids.append(b.id); print('submitted', b.id, '| requests', len(reqs[i:i + CHUNK]), flush=True)
        json.dump(ids, open(f'{RES}/vbatches.json', 'w'))
    del reqs
    if REQ.get('submit_only'): print('submit only: collect later with "batches":', json.dumps(ids)); return
    end = time.time() + float(REQ.get('wait_minutes') or 240) * 60; last = ''
    while time.time() < end:
        st = [c.messages.batches.retrieve(i) for i in ids]
        line = ' '.join(f'{b.request_counts.succeeded}+{b.request_counts.errored}/{b.request_counts.processing + b.request_counts.succeeded + b.request_counts.errored + b.request_counts.expired + b.request_counts.canceled}' for b in st)
        if line != last: print('waiting |', line, flush=True); last = line
        if all(b.processing_status == 'ended' for b in st): break
        time.sleep(45)
    else: raise SystemExit('timed out; collect later with "batches": ' + json.dumps(ids))
    collect(c, ids, exp)
if __name__ == '__main__': main()
