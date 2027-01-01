# تدقيق مستقل لفوائد الآيات (المكتوبة آلياً + إلحاق فوائد كتاب المختصر) عبر Claude API (دفعات). يعمل داخل GitHub Actions فقط.
#   fwv.py <ملف الطلب.json> [--src مجلد محلي للتجربة]
#   الطلب: {"action":"fwverify","payload":"fvrun/اسم.json.gz","all":1 أو "pages":[…],"model","effort","max_tokens","chunk","max_bytes",
#           "wait_minutes","submit_only","batches":[…],"dry","prompt":"FWV.md"}
#   التحكيم: "prompt":"FWADJ.md" و "obj":"fvrun/اسم.json.gz" = {"صفحة": {"س:آ#n": اعتراض المدقق}} ← تُرسل البنود المعترَض عليها فقط ومعها الاعتراض
#   الحمولة: {"p": {"صفحة": {"س:آ": ["نص فائدة" أو "*رقم فائدة الكتاب", …]}}}
#   المخرج: res/fwv.jsonl سطر لكل بند {p,k,n,ok,v} + res/fwv.json. لا يُطبع أي رمز دخول ولا أي نص.
import json, os, re, sys, time, gzip
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fw as F, batch as B
REQ = json.load(open(sys.argv[1], encoding='utf8'))
MODEL = REQ.get('model') or 'claude-sonnet-5-6'; EFFORT = REQ.get('effort') or 'high'; MAXTOK = int(REQ.get('max_tokens') or 32000); CHUNK = int(REQ.get('chunk') or 310)
RES = os.path.join(HERE, 'res'); os.makedirs(RES, exist_ok=True)
SYS = open(os.path.join(HERE, REQ.get('prompt') or 'FWV.md'), encoding='utf8').read()
FW = json.load(gzip.open(os.path.join(HERE, REQ['payload']), 'rt', encoding='utf8'))['p']
OBJ = json.load(gzip.open(os.path.join(HERE, REQ['obj']), 'rt', encoding='utf8')) if REQ.get('obj') else None
def items(p):
    """بنود الصفحة بالترتيب: [(مفتاح الآية، رقم البند، النص المعروض)]"""
    out = []; d = FW[str(p)]
    for s, a in F.PAGES[p]:
        k = f'{s}:{a}'
        for n, x in enumerate(d.get(k) or [], 1):
            if OBJ is not None and f'{k}#{n}' not in (OBJ.get(str(p)) or {}): continue
            out.append((k, n, '*ف' + x[1:] if x.startswith('*') else x))
    return out
def compact(p, keys):
    """نص الصفحة مختصراً للتحكيم: كل الآيات، ومن كل مصدر الأسطر التي تشرح الآيات المعنيّة فقط، وفوائد الكتاب كلها."""
    out = []; keep = True
    for ln in F.page_text(p).split('\n'):
        if ln.startswith('--- '): sec = ln; keep = True; out.append(ln); continue
        if ln.startswith('### ') or sec.startswith('--- الآيات') or sec.startswith('--- فوائد الصفحة'): out.append(ln); continue
        m = re.match(r'^\[(\d+):(\d+)(?:-(\d+))?\] ', ln)
        if m:
            s_, a1, a2 = int(m.group(1)), int(m.group(2)), int(m.group(3) or m.group(2))
            keep = any(f'{s_}:{a}' in keys for a in range(a1, a2 + 1))
        if keep: out.append(ln)
    return '\n'.join(out)
def text(p, its):
    if OBJ is None: return F.page_text(p) + '\n=== فوائد للتدقيق ===\n' + '\n'.join(f'[{k}]#{n} {x}' for k, n, x in its)
    tail = '=== فوائد واعتراضات ===\n' + '\n'.join(f'[{k}]#{n} {x}\nاعتراض المدقق: {OBJ[str(p)][f"{k}#{n}"]}' for k, n, x in its)
    full = not REQ.get('compact') or any(x.startswith('*') for _, _, x in its)      # نقل فائدة الكتاب يحتاج شرح آيات الصفحة كلها
    return (F.page_text(p) if full else compact(p, {k for k, _, _ in its})) + '\n' + tail
def collect(c, ids, exp):
    n = bad = err = 0; tin = tout = 0
    with open(f'{RES}/fwv.jsonl', 'w', encoding='utf8') as W:
        for bid in ids:
            for r in c.messages.batches.results(bid):
                m0 = re.match(r'^fv(\d{3})$', r.custom_id)
                if not m0 or int(m0.group(1)) not in exp: continue
                p = int(m0.group(1))
                if r.result.type != 'succeeded': bad += 1; W.write(json.dumps({'p': p, 'fail': r.result.type}) + '\n'); continue
                m = r.result.message; tin += m.usage.input_tokens; tout += m.usage.output_tokens
                txt = ''.join(x.text for x in m.content if x.type == 'text'); got = {}
                for ln in txt.replace('\r', '').split('\n'):
                    mm = re.match(r'^\[(\d+:\d+)\]\s*#\s*(\d+)\s*(.*)$', ln.strip().strip('`').lstrip('-•* ').strip().strip('`').strip())
                    if mm and (mm.group(1), int(mm.group(2))) not in got: got[(mm.group(1), int(mm.group(2)))] = mm.group(3).strip()
                if m.stop_reason != 'end_turn': bad += 1; W.write(json.dumps({'p': p, 'fail': 'stop=' + str(m.stop_reason)}) + '\n')
                if any((k, i) not in got for k, i in exp[p]):      # شكل غير متوقع: يُحفظ النص الخام للفحص (أحكام المدقق لا نص التفسير)
                    os.makedirs(f'{RES}/fwv_raw', exist_ok=True); open(f'{RES}/fwv_raw/{p}.txt', 'w', encoding='utf8').write(txt)
                for k, i in exp[p]:
                    v = got.get((k, i))
                    if v is None: bad += 1; W.write(json.dumps({'p': p, 'k': k, 'n': i, 'fail': 'missing'}) + '\n'); continue
                    ok = v.startswith('صحيح'); n += 1; err += (not ok)
                    W.write(json.dumps({'p': p, 'k': k, 'n': i, 'ok': ok, 'v': '' if ok else v}, ensure_ascii=False) + '\n')
    json.dump({'batches': ids, 'model': MODEL, 'effort': EFFORT, 'checked': n, 'errors': err, 'bad': bad, 'in': tin, 'out': tout}, open(f'{RES}/fwv.json', 'w'))
    print('checked', n, 'flagged', err, 'bad', bad, '| tokens in/out', tin, tout)
def main():
    pages = sorted(F.PAGES) if REQ.get('all') else [int(x) for x in REQ['pages']]
    if OBJ is not None: pages = [p for p in pages if OBJ.get(str(p))]
    reqs = []; exp = {}; tot = 0
    for p in pages:
        its = items(p)
        if not its: continue
        t = text(p, its); tot += len(t.encode('utf8')); exp[p] = [(k, n) for k, n, _ in its]
        reqs.append({'custom_id': f'fv{p:03d}', 'params': {'model': MODEL, 'max_tokens': MAXTOK, 'output_config': {'effort': EFFORT}, 'system': SYS, 'messages': [{'role': 'user', 'content': t}]}})
    print('requests', len(reqs), 'items', sum(len(v) for v in exp.values()), 'input bytes', tot)
    if REQ.get('dry'):
        if REQ.get('dump'): open(REQ['dump'], 'w', encoding='utf8').write(reqs[0]['params']['messages'][0]['content'])
        return
    c = B.make_client(); ids = REQ.get('batches')
    if not ids:
        if int(os.environ.get('GITHUB_RUN_ATTEMPT') or 1) > 1: raise SystemExit('refusing to re-submit on a re-run: push a new request file instead')
        if tot > int(REQ.get('max_bytes') or 2_000_000): raise SystemExit('input exceeds max_bytes: nothing sent')
        ids = []
        for i in range(0, len(reqs), CHUNK):
            b = c.messages.batches.create(requests=reqs[i:i + CHUNK]); ids.append(b.id); print('submitted', b.id, '| requests', len(reqs[i:i + CHUNK]), flush=True)
        json.dump(ids, open(f'{RES}/fvbatches.json', 'w'))
    del reqs
    if REQ.get('submit_only'): print('submit only: collect later with "batches":', json.dumps(ids)); return
    end = time.time() + float(REQ.get('wait_minutes') or 240) * 60; last = ''
    while time.time() < end:
        st = [c.messages.batches.retrieve(i) for i in ids]
        line = ' '.join(f'{b.request_counts.succeeded}+{b.request_counts.errored}/{b.request_counts.processing + b.request_counts.succeeded + b.request_counts.errored + b.request_counts.expired + b.request_counts.canceled}' for b in st)
        if line != last: print('waiting |', line, flush=True); last = line
        if all(b.processing_status == 'ended' for b in st): break
        time.sleep(40)
    else: raise SystemExit('timed out; collect later with "batches": ' + json.dumps(ids))
    collect(c, ids, exp)
if __name__ == '__main__': main()
