#!/usr/bin/env python3
"""بناء بيانات قسم التقويم.
  build.py local  : يبني fixed.json.gz و hod.json.gz (حديث اليوم) من ملفاتنا، بلا إنترنت.
  build.py fetch  : يجلب «حدث في مثل هذا اليوم» من ويكيبيديا العربية (ميلادي وهجري) ويبني otd/ و hij/.
المصدر: ويكيبيديا العربية، رخصة CC BY-SA 4.0 (يُذكر المصدر داخل التطبيق).
"""
import gzip, json, os, re, sys, time, urllib.request, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'cal', 'v1')
UA = 'MusaedAlMumin-Calendar/1.0 (https://github.com/AliXGam3r/musaed-almumin-data; vexillesllc@gmail.com)'


def wgz(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    with open(path, 'wb') as f:
        with gzip.GzipFile(fileobj=f, mode='wb', compresslevel=9, mtime=0) as g:
            g.write(raw)
    return len(raw)


# ---------- local ----------
def local():
    fx = json.load(open(os.path.join(HERE, 'fixed.json'), encoding='utf-8'))
    HT = [('عيد الفطر', 'fitr'), ('عيد الأضحى', 'adha'), ('عرفة', 'arafa'), ('عاشوراء', 'ashura'), ('تاسوعاء', 'tasua'), ('العشر الأواخر', 'last10'),
          ('رمضان', 'ramadan'), ('التروية', 'dh10'), ('عشر ذي الحجة', 'dh10'), ('التشريق', 'tashriq'), ('السنة الهجرية', 'hijra')]
    GT = [('الأم', 'parents'), ('الأب', 'parents'), ('المعلم', 'ilm'), ('اللغة العربية', 'quran'), ('العمال', 'work'), ('الصحة', 'health'),
          ('البيئة', 'plant'), ('للطفل', 'child'), ('للمرأة', 'khuluq'), ('الحب', 'love')]
    for a in fx['hij']:
        while len(a) < 5:
            a.append(0)
        a.append('sabr' if a[3] == 'his' else next((k for t, k in HT if t in a[2]), ''))
    for a in fx['greg']:
        th = next((k for t, k in GT if t in a[2]), '')
        if not th and a[5] == 'nat':
            th = 'shukr' if re.search('تحرير|استقلال|الجلاء|نصر|ثورة|الوحدة', a[2]) else 'amn'
        a.append(th)
    wgz(os.path.join(OUT, 'fixed.json.gz'), fx)
    TH = json.load(open(os.path.join(HERE, 'themes.json'), encoding='utf-8'))['th']
    # حديث اليوم: من الأحاديث المشروحة (HadeethEnc) الموجودة عندنا، النص كما هو بلا تعديل
    hd = os.path.join(ROOT, 'had', 'v2', 'c', 'he')
    rows = []
    n = len([f for f in os.listdir(hd) if f.endswith('.json.gz')])
    for i in range(n):
        for k, r in enumerate(json.load(gzip.open(os.path.join(hd, '%d.json.gz' % i)))):
            x = r[9] or {}
            g = (x.get('g') or '').strip()
            if not g.startswith('صحيح') or not x.get('e'):
                continue
            t = r[2].strip()
            if not (60 <= len(t) <= 240) or len(x['e']) > 520:
                continue
            rows.append((i * 50 + k, t, g, (x.get('a') or '').strip(), x['e'].strip()))
    allr = {}
    for i in range(n):
        for k, r in enumerate(json.load(gzip.open(os.path.join(hd, '%d.json.gz' % i)))):
            allr[i * 50 + k] = r
    th = {}
    for key, (idx, link) in TH.items():
        r = allr[idx]
        x = r[9] or {}
        assert x.get('g') and x.get('e'), key
        th[key] = [idx, r[2].strip(), x['g'].strip(), re.sub(r'\s+', ' ', x.get('a') or '').strip(), x['e'].strip(), link]
    # اختيار ثابت لا يتغير بين مرات البناء: توزيع متساوٍ على القائمة
    step = len(rows) / 366.0
    pick = [rows[int(j * step)] for j in range(366)] if len(rows) >= 366 else rows
    wgz(os.path.join(OUT, 'hod.json.gz'), {'src': 'موسوعة الأحاديث النبوية (HadeethEnc.com)', 'l': [list(p) for p in pick], 'th': th})
    print('fixed ok; hod pool', len(rows), 'picked', len(pick))


# ---------- fetch ----------
def get(url, tries=6):
    err = None
    for a in range(tries):
        try:
            rq = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
            with urllib.request.urlopen(rq, timeout=40) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:  # noqa
            err = e
            code = getattr(e, 'code', 0)
            if code == 404:
                return None
            time.sleep(min(90, 6 * (a + 1) * (3 if code == 429 else 1)))
    raise err


CC = [
    ('SA', r'السعودي|المملكة العربية السعودية|آل سعود'), ('AE', r'الإمارات|الإماراتي'), ('KW', r'الكويت'),
    ('QA', r'دولة قطر|القطري|في قطر|قطر و|قطر ت'), ('BH', r'البحرين'), ('OM', r'سلطنة عمان|سلطنة عُمان|العماني|العُماني'),
    ('YE', r'اليمن'), ('IQ', r'العراق'), ('SY', r'سوريا|سورية|السوري'), ('LB', r'لبنان'), ('JO', r'الأردن'),
    ('PS', r'فلسطين|غزة|القدس|الضفة الغربية|المسجد الأقصى'), ('EG', r'مصر|المصري'), ('SD', r'(?<!جنوب )السودان'),
    ('LY', r'ليبيا|الليبي'), ('TN', r'تونس'), ('DZ', r'الجزائر'), ('MA', r'المملكة المغربية|المغربي|في المغرب|استقلال المغرب'),
    ('MR', r'موريتانيا'), ('SO', r'الصومال'), ('DJ', r'جيبوتي'), ('KM', r'جزر القمر'),
    ('TR', r'تركيا|التركي|العثماني'), ('PK', r'باكستان'), ('ID', r'إندونيسيا'), ('MY', r'ماليزيا'),
]
CC = [(c, re.compile(p)) for c, p in CC]
ARAB = {'SA', 'AE', 'KW', 'QA', 'BH', 'OM', 'YE', 'IQ', 'SY', 'LB', 'JO', 'PS', 'EG', 'SD', 'LY', 'TN', 'DZ', 'MA', 'MR', 'SO', 'DJ', 'KM'}
ISL = re.compile(r'مسلم|إسلام|الخلاف|الخليفة|الأموي|العباسي|العثماني|المماليك|الأيوبي|صلاح الدين|الأندلس|فتح |معركة|غزوة|مسجد|الحج|مكة|المدينة المنورة|الصحاب|الفاطمي|السلاجقة|المرابط|الموحد')
BIG = re.compile(r'الحرب العالمية|الأمم المتحدة|استقلال|اختراع|اكتشاف|زلزال|تأسيس|توقيع|معاهدة|انقلاب|ثورة|اغتيال|جامعة الدول العربية|منظمة')
BAD = re.compile(r'فيلم|مسلسل|أغني|ألبوم|مغني|المغني|ممثل|الممثل|عرض أول|يوروفيجن|الأوسكار|ملكة جمال|بابا |البابا|الفاتيكان|كنيس|قديس|كاتدرائ|تنصير|تعميد|الكريسماس|عيد الميلاد|الفصح|هالوين|خمر|نبيذ|البيرة|قمار|كازينو|مثلي|إباحي|بلاي بوي|عارضة|رقص|باليه|أوبرا|راقص|موسيق|مهرجان|سينما|تمثال|تطويب|الصليب|إنجيل|توراة|راهب|أسقف|بطريرك|شيعة|الشيعي|سبايا|الإمام الحسين|الإمام الحسن|الإمام علي|الأئمة|عليه السلام|عليها السلام|المهدي المنتظر|الإمام (?:محمد )?(?:الباقر|الصادق|الكاظم|الرضا|الجواد|الهادي|العسكري|زين العابدين)|مرجع ديني|المرجع|آية الله|صوفي|ملحد|إلحاد')
MINOR = re.compile(r'استجواب|يعين |يعيّن |تعيين |يستقيل|استقالة|يعقد مؤتمر|مجلس الأمة|مجلس النواب|مجلس الشعب|يصدر قرار|يصدر مرسوم|المخرج|لاعب|مباراة|بطولة|كأس |دوري |منتخب|يزور |زيارة رسمية|يلتقي|يستقبل |صدور العدد|افتتاح مطار|تدشين')
HBAD = re.compile(r'قديس|مسيحي|كاثوليك|أرثوذكس|الكنيسة|كنيس|عيد الميلاد|الغطاس|الفصح|الصليب|يهود|حانوكا|هندوس|ديوالي|بوذ|هالوين|روماني|فالنتاين|العشاق|نوروز|النيروز|وثني|السنة الجديدة|رأس السنة|عيد جميع|تقويم|البهائي|الأحمدي|المولد|عاشوراء|الغدير|الإسراء|شعبان|الثامن من آذار|البعث|الحركة التصحيحية|تشرين التحرير')


def cc_of(t):
    for c, p in CC:
        if p.search(t):
            return c
    return ''


def clean(t):
    t = re.sub(r'\.mw-parser-output[^{}]*\{[^{}]*\}', '', t or '')
    t = re.sub(r'\([^()]*في الصورة[^()]*\)', '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    t = re.sub(r'((?:النبي|الرسول|نبي الإسلام|رسول الله) محمد(?: بن عبد الله)?|رسول الله|النبي(?= ))(?! ?(?:ﷺ|صلى|محمد))', r'\1 ﷺ', t, count=1)
    return t.rstrip('.،') if len(t) <= 260 else ''


def dedup(ev):
    # ev: [[year, text, cc]] — يحذف المكرر (نفس السنة وبداية النص نفسها) ويبقي الأقصر
    out = []
    for e in sorted(ev, key=lambda x: (x[0], len(x[1]))):
        if any(o[0] == e[0] and o[1][:30] == e[1][:30] for o in out):
            continue
        out.append(e)
    return out


_FX = None


def fx_titles(m, d):
    global _FX
    if _FX is None:
        _FX = {}
        for a in json.load(open(os.path.join(HERE, 'fixed.json'), encoding='utf-8'))['greg']:
            _FX.setdefault((a[0], a[1]), []).append(re.sub(r'^ال', '', a[2].split(' (')[0]))
    return _FX.get((m, d), [])


def hol_ok(t, c, m=0, d=0):
    if HBAD.search(t) or '{' in t or any(x in t for x in fx_titles(m, d)):
        return False
    return c in ARAB or c in ('TR', 'PK', 'ID', 'MY') or re.search(r'العالمي|الدولي|العربي', t)


def post():
    # تنظيف الملفات الموجودة بالقواعد الحالية دون جلب جديد
    n = 0
    for sub in ('otd', 'hij'):
        for m in range(1, 13):
            p = os.path.join(OUT, sub, '%02d.json.gz' % m)
            if not os.path.exists(p):
                continue
            mon = json.load(gzip.open(p))
            for d in list(mon):
                r = mon[d]
                ev = [[e[0], clean(e[1]), e[2]] for e in r.get('e', [])]
                ev = dedup([e for e in ev if e[1] and '{' not in e[1] and not BAD.search(e[1]) and not MINOR.search(e[1])])[:8 if sub == 'otd' else 10]
                hol = [h for h in r.get('h', []) if hol_ok(h[0], h[1], m if sub == 'otd' else 0, int(d))]
                r = {}
                if ev:
                    r['e'] = ev
                if hol:
                    r['h'] = hol
                if r:
                    mon[d] = r
                else:
                    del mon[d]
                n += len(ev)
            wgz(p, mon)
    print('post ok', n)


def holiday(t):
    t = clean(t)
    if not t or HBAD.search(t) or BAD.search(t):
        return None
    if not re.search(r'الفطر|الأضحى', t):
        t = re.sub(r'(^|\s)العيد الوطني', r'\1اليوم الوطني', t)
        t = re.sub(r'(^|\s)عيد ', r'\1يوم ', t)
        t = re.sub(r'(^|\s)العيد ', r'\1اليوم ', t)
    return t


def fetch():
    fx = json.load(open(os.path.join(HERE, 'fixed.json'), encoding='utf-8'))
    fixed_cc = {}
    for m, d, _t, c, _y, _k in fx['greg']:
        fixed_cc.setdefault((m, d), set()).add(c)
    rep = {'days': 0, 'kept': 0, 'dropped': [], 'hij_pages': 0, 'hij_kept': 0, 'hij_missing': [], 'err': []}
    mdays = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    for m in range(1, 13):
        mon = {}
        for d in range(1, mdays[m - 1] + 1):
            j = None
            for base in ('https://ar.wikipedia.org/api/rest_v1/feed/onthisday/all/%02d/%02d',
                         'https://api.wikimedia.org/feed/v1/wikipedia/ar/onthisday/all/%02d/%02d'):
                try:
                    j = get(base % (m, d), 3)
                    if j:
                        break
                except Exception as e:  # noqa
                    rep['err'].append('%02d/%02d %s' % (m, d, e))
            time.sleep(0.6)
            if not j:
                continue
            rep['days'] += 1
            sel = set(clean(x.get('text')) for x in j.get('selected', []))
            ev, seen = [], set()
            for x in j.get('selected', []) + j.get('events', []):
                t, y = clean(x.get('text')), x.get('year')
                if not t or y is None or t in seen or '{' in t:
                    continue
                seen.add(t)
                if BAD.search(t) or MINOR.search(t):
                    if len(rep['dropped']) < 400:
                        rep['dropped'].append(t[:90])
                    continue
                c = cc_of(t)
                sc = (3 if c in ARAB else 0) + (2 if ISL.search(t) else 0) + (1 if BIG.search(t) else 0) + (1 if t in sel else 0)
                ev.append((sc, y, t, c))
            top = sorted(ev, key=lambda e: (-e[0], -e[1]))
            keep = [e for e in top if e[0] >= 2][:8]
            for e in top:
                if len(keep) >= 5:
                    break
                if e not in keep and e[0] >= 1:
                    keep.append(e)
            keep = [(0, e[0], e[1], e[2]) for e in dedup([[y, t, c] for _s, y, t, c in keep])]
            hol = []
            for x in j.get('holidays', []):
                t = holiday(x.get('text'))
                if not t:
                    continue
                c = cc_of(t)
                if (c and c in fixed_cc.get((m, d), ())) or not hol_ok(t, c, m, d):
                    continue
                hol.append([t, c])
            rec = {}
            if keep:
                rec['e'] = [[y, t, c] for _s, y, t, c in keep]
            if hol:
                rec['h'] = hol[:6]
            if rec:
                mon[str(d)] = rec
                rep['kept'] += len(keep)
        wgz(os.path.join(OUT, 'otd', '%02d.json.gz' % m), mon)
        print('greg month', m, len(mon), flush=True)

    HM = [['محرم'], ['صفر'], ['ربيع الأول'], ['ربيع الآخر', 'ربيع الثاني'], ['جمادى الأولى'], ['جمادى الآخرة', 'جمادى الثانية'],
          ['رجب'], ['شعبان'], ['رمضان'], ['شوال'], ['ذو القعدة'], ['ذو الحجة']]
    for hm in range(1, 13):
        mon = {}
        for d in range(1, 31):
            txt = None
            for name in HM[hm - 1]:
                u = 'https://ar.wikipedia.org/w/api.php?' + urllib.parse.urlencode(
                    {'action': 'parse', 'page': '%d %s' % (d, name), 'prop': 'wikitext', 'format': 'json', 'redirects': 1, 'formatversion': 2})
                try:
                    j = get(u, 3)
                except Exception as e:  # noqa
                    rep['err'].append('h %d/%d %s' % (hm, d, e))
                    j = None
                time.sleep(0.6)
                if j and j.get('parse', {}).get('wikitext'):
                    txt = j['parse']['wikitext']
                    break
            if not txt:
                rep['hij_missing'].append('%d/%d' % (hm, d))
                continue
            rep['hij_pages'] += 1
            ev = hij_events(txt, rep)
            if ev:
                mon[str(d)] = {'e': ev}
                rep['hij_kept'] += len(ev)
        wgz(os.path.join(OUT, 'hij', '%02d.json.gz' % hm), mon)
        print('hijri month', hm, len(mon), flush=True)
    rep['built'] = time.strftime('%Y-%m-%d')
    with open(os.path.join(OUT, 'report.json'), 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    wgz(os.path.join(OUT, 'info.json.gz'), {'built': rep['built'], 'src': 'ويكيبيديا العربية', 'lic': 'CC BY-SA 4.0'})
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in rep.items()}, ensure_ascii=False))
    if rep['days'] < 300:
        sys.exit('too few days fetched: %d' % rep['days'])


AD = '٠١٢٣٤٥٦٧٨٩'


def unwiki(s):
    s = re.sub(r'<ref[^>]*/>', '', s)
    s = re.sub(r'<ref[^>]*>.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'<[^>]+>', '', s)
    for _ in range(3):
        s = re.sub(r'\{\{[^{}]*\}\}', '', s)
    s = re.sub(r'\[\[(?:ملف|File|صورة|تصنيف)[^\]]*\]\]', '', s)
    s = re.sub(r'\[\[[^\]|]*\|([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'\[\[([^\]]*)\]\]', r'\1', s)
    s = re.sub(r'\[https?://\S+\s*([^\]]*)\]', r'\1', s)
    s = s.replace("'''", '').replace("''", '')
    return ''.join(str(AD.index(ch)) if ch in AD else ch for ch in s)


def hij_events(txt, rep):
    m = re.search(r'^==\s*(?:أحداث|الأحداث|حوادث)[^=]*==\s*$(.*?)(?=^==[^=])', txt + '\n== x ==', flags=re.S | re.M)
    if not m:
        return []
    out = []
    for ln in m.group(1).split('\n'):
        if not ln.startswith('*'):
            continue
        s = clean(unwiki(ln.lstrip('* ')))
        k = re.match(r'^(?:سنة |عام )?(\d{1,4})\s*(?:هـ|ه)?\s*[-–—:]+\s*(.+)$', s)
        if not k:
            continue
        y, t = int(k.group(1)), k.group(2).strip()
        if len(t) < 8 or y > 1500:
            continue
        if BAD.search(t) or MINOR.search(t):
            if len(rep['dropped']) < 400:
                rep['dropped'].append('هـ ' + t[:90])
            continue
        out.append([y, t, cc_of(t)])
    return dedup(out)[:10]


if __name__ == '__main__':
    {'local': local, 'fetch': fetch, 'post': post}[sys.argv[1] if len(sys.argv) > 1 else 'local']()
