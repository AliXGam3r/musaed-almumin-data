# عبارات بحث بصياغة الناس اليوم لكل حديث (أو مجموعة روايات)، لتدريب «البحث الذكي» المحلي. لا تُعرض في التطبيق: مادة تدريب فقط.
#   qgen.py <ملف الطلب.json>   الطلب: {"action":"test"|"submit","limit":N,"per":20,"model":"claude-haiku-5-5","wait_minutes":120}
# يعمل داخل GitHub Actions بهوية OIDC (بلا مفتاح مخزَّن). قبله: corpus.py had/ semw/  (يكتب docs.txt و gid.json)
import anthropic, json, os, re, sys, time, urllib.request, collections
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.environ.get('SEMW', 'semw/')
REQ = json.load(open(sys.argv[1], encoding='utf8')); ACTION = REQ.get('action', 'test'); MODEL = REQ.get('model') or 'claude-haiku-5-5'; PER = int(REQ.get('per') or 20)
RES = os.path.join(HERE, 'res'); os.makedirs(RES, exist_ok=True)
SYS = '''أنت تساعد في بناء محرك بحث في الأحاديث النبوية. ستُعطى أحاديث مرقّمة. اكتب لكل حديث ست عبارات بحث قصيرة قد يكتبها مسلم عادي اليوم حين يبحث عن هذا الحديث وهو لا يحفظ لفظه:
- العبارتان 1 و2: سؤالان طبيعيان بالعربية الفصحى المعاصرة (مثل: ما حكم كذا؟ ماذا أفعل إذا كذا؟ هل يجوز كذا؟ ما فضل كذا؟ كيف أتعامل مع كذا؟).
- العبارتان 3 و4: موضوعان من كلمتين إلى أربع كلمات، كعنوان يُكتب في محرك بحث.
- العبارة 5: وصف لمعنى الحديث بمرادفات وألفاظ معاصرة لا ترد في نصه.
- العبارة 6: سؤال بعامية مبسطة قريبة من الفصحى.
القواعد: لا تنسخ جملة من الحديث، واستعمل كلمات الناس اليوم. لا تذكر أسماء الرواة. كل عبارة بين كلمتين وتسع كلمات. بلا تشكيل. إن كان النص سنداً بلا متن أو غير مفهوم فاكتب بعد رقمه كلمة: تخطي
الإخراج: سطر واحد لكل حديث بهذا الشكل تماماً وبلا أي كلام آخر:
رقم | عبارة | عبارة | عبارة | عبارة | عبارة | عبارة'''

# المجموعة الثانية (الطلب فيه "sys":2): ثماني عبارات بأساليب أخرى، تُضاف إلى الأولى في التدريب (v4)
SYS2 = '''أنت تساعد في بناء محرك بحث في الأحاديث النبوية. ستُعطى أحاديث مرقّمة. اكتب لكل حديث ثماني عبارات بحث قصيرة قد يكتبها مسلم عادي اليوم حين يبحث عن معنى هذا الحديث، بهذا الترتيب:
- العبارتان 1 و2: كلمات مفتاحية من كلمتين إلى ثلاث تبدأ بمثل: حكم، فضل، ثواب، عقوبة، دعاء، آداب، كيفية، وقت، حديث عن (اختر ما يناسب الحديث).
- العبارتان 3 و4: سؤال شخص عن حالته هو بصيغة المتكلم (مثل: نسيت كذا فماذا أفعل، هل عليّ إثم إذا كذا، أريد أن أعرف كذا).
- العبارة 5: سؤال يذكر صاحب الحالة أو المناسبة (المسافر، المريض، الصائم، الجار، الزوجة، التاجر، يوم الجمعة، عند النوم... بحسب الحديث).
- العبارة 6: سؤال بعامية أهل الخليج (مثل: وش، ليش، يصير، أبغى).
- العبارة 7: سؤال بعامية أهل الشام أو مصر (مثل: شو، ليش، بدي، إزاي، عايز، ينفع).
- العبارة 8: ما يكتبه من يتذكر فحوى الحديث ويريد نصه (مثل: الحديث الذي فيه كذا، حديث الرجل الذي كذا).
القواعد: لا تنسخ جملة من الحديث، واستعمل كلمات الناس اليوم ومرادفات لا ترد في نصه ما أمكن. لا تذكر أسماء الرواة. كل عبارة بين كلمتين وتسع كلمات. بلا تشكيل. لا تكرر عبارة. إن كان النص سنداً بلا متن أو غير مفهوم فاكتب: رقم | تخطي
الإخراج: سطر واحد لكل حديث بهذا الشكل تماماً وبلا أي كلام آخر:
رقم | عبارة | عبارة | عبارة | عبارة | عبارة | عبارة | عبارة | عبارة'''
if int(REQ.get('sys') or 1) == 2: SYS = SYS2
NQ = 8 if int(REQ.get('sys') or 1) == 2 else 6

def gh_oidc():
    rq = urllib.request.Request(os.environ['ACTIONS_ID_TOKEN_REQUEST_URL'] + '&audience=https://api.anthropic.com', headers={'Authorization': 'Bearer ' + os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN'], 'User-Agent': 'musaed-sem'})
    return json.load(urllib.request.urlopen(rq, timeout=30))['value']
def make_client():
    from anthropic import WorkloadIdentityCredentials
    return anthropic.Anthropic(credentials=WorkloadIdentityCredentials(identity_token_provider=gh_oidc, federation_rule_id=os.environ['TDB_FEDERATION_RULE_ID'], organization_id=os.environ['TDB_ORGANIZATION_ID'],
        service_account_id=os.environ.get('TDB_SERVICE_ACCOUNT_ID') or None, workspace_id=os.environ.get('TDB_WORKSPACE_ID') or None))

def units():
    docs = open(W + 'docs.txt', encoding='utf8').read().split('\n'); gid = json.load(open(W + 'gid.json'))
    G = collections.OrderedDict()
    for d, g in enumerate(gid): G.setdefault('g%d' % g if g else 'd%d' % d, []).append(d)
    U = []
    for u, ds in G.items():
        c = [d for d in ds if 40 <= len(docs[d]) <= 700] or [d for d in ds if len(docs[d]) >= 25]
        if not c: continue
        rep = min(c, key=lambda d: abs(len(docs[d]) - 220)); U.append((u, rep, docs[rep][:600]))
    return U
def params(chunk):
    body = '\n'.join(f'[{i + 1}] {t}' for i, (_, _, t) in enumerate(chunk))
    p = {'model': MODEL, 'max_tokens': int(REQ.get('max_tokens') or 20000), 'system': SYS, 'messages': [{'role': 'user', 'content': body}]}
    if REQ.get('effort'): p['output_config'] = {'effort': REQ['effort']}
    return p
def parse(text, chunk):
    out = {}
    for ln in text.split('\n'):
        m = re.match(r'^\s*\[?(\d+)\]?\s*\|(.+)$', ln.strip())
        if not m: continue
        i = int(m.group(1)) - 1; qs = [re.sub(r'\s+', ' ', x).strip(' .؟?!"«»') for x in m.group(2).split('|')]
        qs = [q for q in qs if 2 <= len(q.split()) <= 12 and q != 'تخطي']
        if 0 <= i < len(chunk) and qs: out[chunk[i][0]] = qs[:NQ]
    return out
if __name__ == '__main__':
    U = units(); lim = int(REQ.get('limit') or 0)
    if lim: U = U[::max(1, len(U) // lim)][:lim]
    chunks = [U[i:i + PER] for i in range(0, len(U), PER)]; print('units', len(U), 'requests', len(chunks), 'model', MODEL)
    c = make_client()
    if ACTION == 'test':
        try: m = c.messages.create(**params(chunks[0]))
        except anthropic.BadRequestError as e:
            print('bad request with these params:', str(e)[:300]); REQ.pop('effort', None); m = c.messages.create(**params(chunks[0])); print('ok without output_config')
        text = ''.join(x.text for x in m.content if x.type == 'text'); P = parse(text, chunks[0])
        print('usage in/out', m.usage.input_tokens, m.usage.output_tokens, 'stop', m.stop_reason, 'parsed', len(P), 'of', len(chunks[0]))
        json.dump({'raw': text, 'parsed': P, 'src': {u: t for u, _, t in chunks[0]}}, open(f'{RES}/test.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1); sys.exit(0)
    if int(os.environ.get('GITHUB_RUN_ATTEMPT') or 1) > 1: raise SystemExit('refusing to re-submit on a re-run')
    ids = []
    for b0 in range(0, len(chunks), 300):
        part = chunks[b0:b0 + 300]; b = c.messages.batches.create(requests=[{'custom_id': 'q%05d' % (b0 + i), 'params': params(ch)} for i, ch in enumerate(part)]); ids.append(b.id); print('submitted', b.id, len(part), flush=True)
    end = time.time() + float(REQ.get('wait_minutes') or 120) * 60; last = ''
    while time.time() < end:
        st = [c.messages.batches.retrieve(i) for i in ids]; line = ' '.join(f'{b.request_counts.succeeded}+{b.request_counts.errored}/{b.request_counts.processing + b.request_counts.succeeded + b.request_counts.errored}' for b in st)
        if line != last: print('waiting |', line, flush=True); last = line
        if all(b.processing_status == 'ended' for b in st): break
        time.sleep(40)
    tin = tout = ok = bad = 0
    with open(f'{RES}/qgen.jsonl', 'w', encoding='utf8') as f:
        for bid in ids:
            for r in c.messages.batches.results(bid):
                if r.result.type != 'succeeded': bad += 1; continue
                m = r.result.message; tin += m.usage.input_tokens; tout += m.usage.output_tokens; ch = chunks[int(r.custom_id[1:])]
                P = parse(''.join(x.text for x in m.content if x.type == 'text'), ch); ok += 1
                for u, rep, _ in ch:
                    if u in P: f.write(json.dumps({'u': u, 'r': rep, 'q': P[u]}, ensure_ascii=False, separators=(',', ':')) + '\n')
    json.dump({'batches': ids, 'ok': ok, 'bad': bad, 'in': tin, 'out': tout, 'model': MODEL}, open(f'{RES}/usage.json', 'w')); print('requests ok', ok, 'bad', bad, 'tokens in/out', tin, tout)
