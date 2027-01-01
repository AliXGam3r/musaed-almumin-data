# خلاصات التدبّر عبر Claude API على دفعات (Message Batches: نصف السعر). يعمل داخل GitHub Actions فقط.
#   batch.py <ملف الطلب.json>      الطلب: {"action":"ping|submit|collect", ...}
# الدخول بهوية GitHub (OIDC) عبر قاعدة الاتحاد في Claude Console: لا يوجد مفتاح مخزَّن. لا يُطبع أي رمز دخول ولا أي نص تفسير.
import anthropic, json, os, re, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
REQ = json.load(open(sys.argv[1], encoding='utf8'))
ACTION = REQ.get('action', 'collect')
MODEL = REQ.get('model') or 'claude-fable-5-2'
EFFORT = REQ.get('effort') or 'high'
MAXTOK = int(REQ.get('max_tokens') or 96000)
CHUNK = int(REQ.get('chunk') or 40)
NAMES = {'ik': 'تفسير ابن كثير', 'tb': 'تفسير الطبري (جامع البيان)', 'qr': 'تفسير القرطبي (الجامع لأحكام القرآن)',
         'bg': 'تفسير البغوي (معالم التنزيل)', 'ws': 'التفسير الوسيط (محمد سيد طنطاوي)', 'sd': 'تفسير السعدي (تيسير الكريم الرحمن)'}
RES = os.path.join(HERE, 'res'); os.makedirs(RES, exist_ok=True)
import gzip
JOBS = json.load(gzip.open(os.path.join(HERE, 'jobs.json.gz'), 'rt', encoding='utf8'))
SEP = '=== ملاحظات ==='

def gh_oidc():
    url = os.environ['ACTIONS_ID_TOKEN_REQUEST_URL']; tok = os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN']
    rq = urllib.request.Request(url + '&audience=https://api.anthropic.com', headers={'Authorization': 'Bearer ' + tok, 'User-Agent': 'musaed-tdb'})
    return json.load(urllib.request.urlopen(rq, timeout=30))['value']

def make_client():
    for k in [k for k, v in os.environ.items() if k.startswith('ANTHROPIC_') and not v.strip()]: os.environ.pop(k)
    if os.environ.get('ANTHROPIC_API_KEY'): return anthropic.Anthropic()
    from anthropic import WorkloadIdentityCredentials
    return anthropic.Anthropic(credentials=WorkloadIdentityCredentials(
        identity_token_provider=gh_oidc,
        federation_rule_id=os.environ['TDB_FEDERATION_RULE_ID'], organization_id=os.environ['TDB_ORGANIZATION_ID'],
        service_account_id=os.environ.get('TDB_SERVICE_ACCOUNT_ID') or None, workspace_id=os.environ.get('TDB_WORKSPACE_ID') or None))

def ayat_of(txt): return re.findall(r'^\[(\d+:\d+)\]', txt, flags=re.M)

def params(taf, txt):
    return {'model': MODEL, 'max_tokens': MAXTOK, 'output_config': {'effort': EFFORT},
            'system': open(os.path.join(HERE, 'PROMPT.md'), encoding='utf8').read(),
            'messages': [{'role': 'user', 'content': f'اسم التفسير: {NAMES[taf]}\n\n{txt}'}]}

def parse(text, exp):
    """نص الإخراج → (خلاصات، ملاحظات). يرفع خطأ عند أي خلل في الشكل."""
    t = text.replace('\r', '').strip()
    if SEP not in t: raise ValueError('no notes separator')
    body, notes = t.split(SEP, 1)
    A = {}; stray = 0
    for ln in body.split('\n'):
        ln = ln.strip()
        if not ln: continue
        m = re.match(r'^\[(\d+:\d+)\]\s*(.*)$', ln)
        if not m: stray += 1; continue
        if m.group(1) in A: raise ValueError('duplicate ' + m.group(1))
        A[m.group(1)] = m.group(2).strip()
    if stray: raise ValueError(f'{stray} stray lines')
    if list(A) != exp:
        miss = [k for k in exp if k not in A]; extra = [k for k in A if k not in set(exp)]
        raise ValueError(f'keys differ: missing={miss[:6]} extra={extra[:6]} order={"same set" if not miss and not extra else "-"}')
    N = []
    for ln in notes.split('\n'):
        ln = ln.strip()
        m = re.match(r'^(\d+:\d+)\s*\|\s*(.+)$', ln)
        if m: N.append((m.group(1), m.group(2).strip()))
    return A, N

def ping(client):
    m = client.messages.create(model=MODEL, max_tokens=2000, output_config={'effort': 'low'}, messages=[{'role': 'user', 'content': 'أجب بكلمة واحدة فقط: جاهز'}])
    txt = ''.join(x.text for x in m.content if x.type == 'text').strip()
    print('ping ok | model', m.model, '| stop', m.stop_reason, '| in/out tokens', m.usage.input_tokens, m.usage.output_tokens, '| reply chars', len(txt))
    json.dump({'ok': True, 'model': m.model, 'in': m.usage.input_tokens, 'out': m.usage.output_tokens}, open(f'{RES}/ping.json', 'w'))

def submit(client):
    if int(os.environ.get('GITHUB_RUN_ATTEMPT') or 1) > 1: raise SystemExit('refusing to re-submit on a re-run: push a new request file instead')
    ids = REQ['files']; cap = int(REQ.get('max_bytes') or 3_000_000)
    reqs = []; tot = 0
    for cid in ids:
        taf, name = cid.split('-', 1); txt = open(f'{HERE}/in/{taf}/{name}.txt', encoding='utf8').read()
        tot += len(txt.encode('utf8')); reqs.append({'custom_id': cid, 'params': params(taf, txt)})
    if tot > cap: raise SystemExit(f'input {tot} bytes exceeds max_bytes {cap}: nothing sent')
    out = []
    for i in range(0, len(reqs), CHUNK):
        part = reqs[i:i + CHUNK]; b = client.messages.batches.create(requests=part)
        out.append({'id': b.id, 'ids': [r['custom_id'] for r in part], 'model': MODEL, 'effort': EFFORT, 't': int(time.time())})
        print('submitted', b.id, '| requests', len(part), '| status', b.processing_status, '|', ' '.join(r['custom_id'] for r in part))
    json.dump(out, open(f'{RES}/submitted.json', 'w')); print('total requests', len(reqs), 'input bytes', tot)
    return [o['id'] for o in out]

def wait(client, ids, minutes):
    end = time.time() + minutes * 60; last = ''
    while time.time() < end:
        st = [client.messages.batches.retrieve(i) for i in ids]
        line = ' '.join(f'{b.request_counts.succeeded}+{b.request_counts.errored}/{b.request_counts.processing + b.request_counts.succeeded + b.request_counts.errored + b.request_counts.expired + b.request_counts.canceled}' for b in st)
        if line != last: print('waiting |', line, flush=True); last = line
        if all(b.processing_status == 'ended' for b in st): return True
        time.sleep(45)
    print('wait timed out: collect later with a new request'); return False

def collect(client):
    want = set(REQ.get('batches') or []); n_ok = n_bad = 0; B = []
    for b in client.messages.batches.list(limit=100):
        c = b.request_counts
        B.append({'id': b.id, 'status': b.processing_status, 'ok': c.succeeded, 'processing': c.processing, 'errored': c.errored, 'expired': c.expired, 'canceled': c.canceled, 'created': str(b.created_at)})
        print('batch', b.id, b.processing_status, '| ok', c.succeeded, 'processing', c.processing, 'errored', c.errored, 'expired', c.expired, 'canceled', c.canceled)
        if b.processing_status != 'ended' or (want and b.id not in want): continue
        for r in client.messages.batches.results(b.id):
            cid = r.custom_id; res = r.result
            if not re.match(r'^[a-z]{2}-[a-z]\d{3}$', cid): continue
            taf, name = cid.split('-', 1)
            if res.type != 'succeeded':
                n_bad += 1; open(f'{RES}/fail.txt', 'a').write(f'{cid}\t{b.id}\t{res.type}\t{str(getattr(res, "error", ""))[:300]}\n'); continue
            m = res.message; u = m.usage
            text = ''.join(x.text for x in m.content if x.type == 'text')
            rec = {'id': cid, 'batch': b.id, 'model': m.model, 'stop': m.stop_reason, 'in': u.input_tokens, 'out': u.output_tokens,
                   'cw': getattr(u, 'cache_creation_input_tokens', 0) or 0, 'cr': getattr(u, 'cache_read_input_tokens', 0) or 0, 'chars': len(text)}
            open(f'{RES}/usage.jsonl', 'a').write(json.dumps(rec) + '\n')
            try:
                if m.stop_reason != 'end_turn': raise ValueError('stop=' + str(m.stop_reason))
                exp = [f'{u[0]}:{a}' for u in JOBS[cid]['u'] for a in (u[3] if JOBS[cid].get('m') == 'full' else range(u[1], u[2] + 1))]
                A, N = parse(text, exp)
                os.makedirs(f'{RES}/out/{taf}', exist_ok=True); os.makedirs(f'{RES}/notes', exist_ok=True)
                json.dump(A, open(f'{RES}/out/{taf}/{name}.json', 'w', encoding='utf8'), ensure_ascii=False, indent=0)
                open(f'{RES}/notes/{taf}-{name}.txt', 'w', encoding='utf8').write('\n'.join(f'{a} | {s}' for a, s in N) if N else 'لا شيء')
                n_ok += 1
            except Exception as e:
                n_bad += 1; os.makedirs(f'{RES}/raw', exist_ok=True); open(f'{RES}/raw/{cid}.txt', 'w', encoding='utf8').write(text)
                open(f'{RES}/fail.txt', 'a').write(f'{cid}\t{b.id}\tparse\t{str(e)[:300]}\n')
    json.dump(B, open(f'{RES}/batches.json', 'w'), indent=0); print('collected ok', n_ok, 'bad', n_bad)

if __name__ == '__main__':
    if ACTION == 'selftest': sys.exit(0)
    c = make_client()
    if ACTION == 'submit':
        ids = submit(c)
        if REQ.get('wait_minutes') and wait(c, ids, float(REQ['wait_minutes'])):
            REQ['batches'] = ids; collect(c)
    else: {'ping': ping, 'collect': collect}[ACTION](c)
