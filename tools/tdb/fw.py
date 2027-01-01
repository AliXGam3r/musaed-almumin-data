# «فائدة لكل آية» لقسم التدبّر عبر Claude API (دفعات). يعمل داخل GitHub Actions فقط.
#   fw.py <ملف الطلب.json> [--src مجلد محلي للتجربة]
#   الطلب: {"action":"fawaid","pages":[أرقام] أو "all":1,"model","effort","max_tokens","chunk","submit_only","batches":[…],"dry"}
# المدخل لكل صفحة مصحف: نص آياتها + شرحها من «الميسّر» و«المختصر» و«السعدي» (من خادمنا) + فوائد الصفحة من كتاب «المختصر» (fw_book.json.gz).
# المخرج: res/fw/<صفحة>.json = {"س:آ": ["نص أو *رقم فائدة الكتاب", …]} + res/fw_notes/ + res/fw_raw/ (ما فشل تحليله). لا يُطبع أي رمز دخول ولا أي نص.
import json, os, re, sys, time, gzip
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
REQF = sys.argv[1]
import batch as B, build_inputs as BI, prep_lib as P
REQ = json.load(open(REQF, encoding='utf8'))
MODEL = REQ.get('model') or 'claude-fable-5-2'; EFFORT = REQ.get('effort') or 'high'; MAXTOK = int(REQ.get('max_tokens') or 32000); CHUNK = int(REQ.get('chunk') or 310)
RES = os.path.join(HERE, 'res'); os.makedirs(RES, exist_ok=True)
SYS = open(os.path.join(HERE, 'FAWAID.md'), encoding='utf8').read()
PAGES = {int(k): v for k, v in json.load(gzip.open(os.path.join(HERE, 'pages.json.gz'), 'rt', encoding='utf8')).items()}
BOOK = json.load(gzip.open(os.path.join(HERE, 'fw_book.json.gz'), 'rt', encoding='utf8'))['p']
SRC = [('التفسير الميسّر', 'ar-tafsir-muyassar', 2600), ('المختصر في التفسير', 'ar-tafsir-al-mukhtasar', 2000), ('تفسير السعدي', 'ar-tafseer-al-saddi', int(REQ.get('saadi_cap') or 1800))]
P.TAF.update({'my': 'ar-tafsir-muyassar', 'mk': 'ar-tafsir-al-mukhtasar'})
SEP = '=== ملاحظات ==='
def clean(t): return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', re.sub(r'\[\[.*?\]\]', ' ', t))).strip()
def cut(t, cap): return t if len(t) <= cap else t[:int(cap * .72)].rsplit(' ', 1)[0] + ' … ' + t[-int(cap * .25):].split(' ', 1)[-1]
def page_text(p):
    ay = PAGES[p]; out = [f'### الصفحة {p}', '--- الآيات ---'] + [f'[{s}:{a}] {P.AYT[f"{s}:{a}"]}' for s, a in ay]
    for name, slug, cap in SRC:
        key = {v: k for k, v in P.TAF.items()}[slug]; out.append(f'--- {name} ---'); i = 0
        while i < len(ay):
            s, a = ay[i]; t = BI.surah(key, s)[a - 1]; j = i
            while j + 1 < len(ay) and ay[j + 1][0] == s and BI.surah(key, s)[ay[j + 1][1] - 1] == t: j += 1
            c = clean(t)
            if c: out.append((f'[{s}:{a}]' if j == i else f'[{s}:{a}-{ay[j][1]}]') + ' ' + cut(c, cap))
            i = j + 1
    bk = BOOK.get(str(p)) or []
    out.append('--- فوائد الصفحة من كتاب المختصر ---'); out += [f'ف{n + 1}: {x}' for n, x in enumerate(bk)] or ['(لا توجد)']
    return '\n'.join(out)
def parse(p, text):
    t = text.replace('\r', '').strip()
    if SEP not in t: raise ValueError('no notes separator')
    body, notes = t.split(SEP, 1); exp = [f'{s}:{a}' for s, a in PAGES[p]]; nb = len(BOOK.get(str(p)) or []); A = {}; used = {}
    for ln in body.split('\n'):
        ln = ln.strip()
        if not ln: continue
        m = re.match(r'^\[(\d+:\d+)\]\s*(.*)$', ln)
        if not m: raise ValueError('stray line')
        k, v = m.group(1), m.group(2).strip(); items = []
        if k in A: raise ValueError('duplicate ' + k)
        for part in [x.strip() for x in v.split('||')]:
            if not part or part == '-': continue
            mb = re.match(r'^\*\s*ف\s*(\d+)\s*$', part)
            if mb:
                n = int(mb.group(1))
                if not 1 <= n <= nb: raise ValueError(f'bad book ref {k} ف{n}')
                if n in used: raise ValueError(f'book item ف{n} used twice ({used[n]}, {k})')
                used[n] = k; items.append(f'*{n}')
            elif part.startswith('*'): raise ValueError('bad star item ' + k)
            else: items.append(part)
        A[k] = items
    if list(A) != exp: raise ValueError(f'keys differ: missing={[k for k in exp if k not in A][:6]} extra={[k for k in A if k not in set(exp)][:6]}')
    return A, notes.strip(), [n for n in range(1, nb + 1) if n not in used]
def main():
    pages = sorted(PAGES) if REQ.get('all') else [int(x) for x in REQ['pages']]
    c = None; ids = REQ.get('batches')
    if not ids:
        reqs = []; tot = 0
        for p in pages:
            txt = page_text(p); tot += len(txt.encode('utf8'))
            reqs.append({'custom_id': f'fw{p:03d}', 'params': {'model': MODEL, 'max_tokens': MAXTOK, 'output_config': {'effort': EFFORT}, 'system': SYS, 'messages': [{'role': 'user', 'content': txt}]}})
        print('requests', len(reqs), 'input bytes', tot)
        if REQ.get('dry'):
            if REQ.get('dump'): open(REQ['dump'], 'w', encoding='utf8').write(reqs[0]['params']['messages'][0]['content'])
            return
        if int(os.environ.get('GITHUB_RUN_ATTEMPT') or 1) > 1: raise SystemExit('refusing to re-submit on a re-run: push a new request file instead')
        if tot > int(REQ.get('max_bytes') or 2_000_000): raise SystemExit('input exceeds max_bytes: nothing sent')
        c = B.make_client(); ids = []
        for i in range(0, len(reqs), CHUNK):
            b = c.messages.batches.create(requests=reqs[i:i + CHUNK]); ids.append(b.id); print('submitted', b.id, '| requests', len(reqs[i:i + CHUNK]), flush=True)
        json.dump(ids, open(f'{RES}/fwbatches.json', 'w'))
        if REQ.get('submit_only'): print('submit only: collect later with "batches":', json.dumps(ids)); return
    c = c or B.make_client(); end = time.time() + float(REQ.get('wait_minutes') or 240) * 60; last = ''
    while time.time() < end:
        st = [c.messages.batches.retrieve(i) for i in ids]
        line = ' '.join(f'{b.request_counts.succeeded}+{b.request_counts.errored}/{b.request_counts.processing + b.request_counts.succeeded + b.request_counts.errored + b.request_counts.expired + b.request_counts.canceled}' for b in st)
        if line != last: print('waiting |', line, flush=True); last = line
        if all(b.processing_status == 'ended' for b in st): break
        time.sleep(40)
    else: raise SystemExit('timed out; collect later with "batches": ' + json.dumps(ids))
    os.makedirs(f'{RES}/fw', exist_ok=True); os.makedirs(f'{RES}/fw_notes', exist_ok=True); ok = bad = 0; tin = tout = 0; unused = {}
    for bid in ids:
        for r in c.messages.batches.results(bid):
            m0 = re.match(r'^fw(\d{3})$', r.custom_id)
            if not m0: continue
            p = int(m0.group(1))
            if r.result.type != 'succeeded': bad += 1; open(f'{RES}/fw_fail.txt', 'a').write(f'{p}\t{r.result.type}\n'); continue
            m = r.result.message; tin += m.usage.input_tokens; tout += m.usage.output_tokens
            text = ''.join(x.text for x in m.content if x.type == 'text')
            try:
                if m.stop_reason != 'end_turn': raise ValueError('stop=' + str(m.stop_reason))
                A, notes, un = parse(p, text)
                json.dump(A, open(f'{RES}/fw/{p}.json', 'w', encoding='utf8'), ensure_ascii=False)
                if notes and notes != 'لا شيء': open(f'{RES}/fw_notes/{p}.txt', 'w', encoding='utf8').write(notes)
                if un: unused[p] = un
                ok += 1
            except Exception as e:
                bad += 1; os.makedirs(f'{RES}/fw_raw', exist_ok=True); open(f'{RES}/fw_raw/{p}.txt', 'w', encoding='utf8').write(text)
                open(f'{RES}/fw_fail.txt', 'a').write(f'{p}\tparse\t{str(e)[:200]}\n')
    json.dump({'batches': ids, 'model': MODEL, 'effort': EFFORT, 'ok': ok, 'bad': bad, 'in': tin, 'out': tout, 'unused_book': unused}, open(f'{RES}/fw.json', 'w'))
    print('pages ok', ok, 'bad', bad, '| tokens in/out', tin, tout, '| pages with unused book items', len(unused))
if __name__ == '__main__': main()
