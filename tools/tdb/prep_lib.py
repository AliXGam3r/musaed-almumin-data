# دوال قصّ نص التفسير لكل وحدة (منسوخة من prep.py بلا تغيير في المنطق) — تُستعمل لإعادة بناء ملفات الإدخال كما هي.
import gzip,json,re,sys,os,hashlib
ROOT=os.environ.get('TDB_ROOT','/home/claude/tdb/');TAF={'ik':'ar-tafsir-ibn-kathir','tb':'ar-tafsir-al-tabari','qr':'ar-tafseer-al-qurtubi','bg':'ar-tafsir-al-baghawi','ws':'ar-tafsir-al-wasit','sd':'ar-tafseer-al-saddi'}
_D=json.load(gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'ayat.json.gz'),'rt',encoding='utf8'));AYT=_D['a'];SN=_D['n']
TSH=re.compile('[\u064b-\u065f\u0670\u06d6-\u06ed\u0640\u08d3-\u08ff]')
def plain(s): return TSH.sub('',s)
def norm(s):
    s=plain(s);s=re.sub('[أإآٱ]','ا',s);s=s.replace('ى','ي').replace('ة','ه').replace('ؤ','و').replace('ئ','ي')
    return re.sub(r'[^\u0621-\u064a ]',' ',s)
def nsp(s): return re.sub(r'\s+',' ',s).strip()
ISN=re.compile(r'(حدثنا|حدثني|أخبرنا|أخبرني|أنبأنا|ثنا |ثني )')
def isnad_heavy(p):
    q=plain(p);n=len(ISN.findall(q));w=max(1,len(q.split()))
    an=len(re.findall(r' عن ',q))
    return (n>=1 and (n+an)*100/w>3.2) or (n>=2)
def poetry(p): return (' ... ' in p and len(p)<260) or p.count('*')>3 and len(p)<200
def paras(t):
    t=t.replace('\r','\n');t=re.sub(r'<[^>]+>',' ',t)
    t=re.sub(r'\[\[.*?\]\]','\n',t,flags=re.S).replace('[[',' ').replace(']]',' ')      # حواشي المحقق بين [[ ]] ليست من كلام المفسّر
    ps=[nsp(x) for x in re.split(r'\n+',t)]
    return [p for p in ps if p]
def units(taf):
    U=[]
    for s in range(1,115):
        a=json.load(gzip.open(f'{ROOT}src/{TAF[taf]}/{s}.gz'));i=0
        while i<len(a):
            j=i
            while j+1<len(a) and a[j+1]==a[i]: j+=1
            U.append((s,i+1,j+1,a[i]));i=j+1
    return U
TJ={'tb':r'(أولى (هذه )?(الأقوال|القولين|التأويلين|التأويلات|الأقاويل|القراءتين|القراءات)|الصواب من (القول|التأويل|القراءة)|والصواب عندنا|والصواب في ذلك|وأولى ذلك|وأولى بالصواب|وإنما اخترنا|والذي هو أولى|والذي نراه صوابا|والقول الذي هو أولى|قال أبو جعفر: و(الصواب|أولى|الذي|هذا القول)|لولا (إجماع|الإجماع))',
    'ik':r'(والصحيح|والأظهر|والراجح|وهذا القول هو|والأول أصح|والأول أظهر|وهذا أصح|وهو الأظهر|والصواب|وهذا هو الصحيح|وهذا هو الظاهر)',
    'qr':r'(قلت:|والصحيح|وهو الصحيح|والأول أصح|وهذا أصح|والأظهر|وهو الأظهر|والصواب)',
    'bg':r'(والأول أصح|والصحيح|وهو الأصح|والأصح|وهو الأولى)',
    'ws':r'(والذي نراه|والراجح|ويبدو لنا|والذي نرجحه|وأقرب الأقوال|وهذا الرأي|والذي تطمئن إليه النفس|والذى نراه|والذى تطمئن)'}
QUO=re.compile(r'[﴿{(«"]([^﴾})»"]{3,400})[﴾})»"]')
def extract(taf,s,a1,a2,text):
    # v3: لكل آية نافذة بعد كل مقطع منها يقتبسه المفسّر (الآية الطويلة تُشرح جزءاً جزءاً)، ثم نكمل بأعلى الفقرات درجةً حتى الحد
    k=a2-a1+1
    ps=paras(text);ay=[nsp(norm(AYT[f'{s}:{a}'])) for a in range(a1,a2+1)]
    bud=[max(520,min(3600,520+4*len(t))) for t in ay]      # نصيب كل آية من النص بحسب طولها
    cap=min(9000,600+sum(bud))
    if taf=='sd':      # السعدي موجز ومباشر: يُعطى نصه كاملاً بلا قصّ
        full=[plain(p) for p in ps];return '\n'.join(full),len(ps),sum(len(x) for x in full)
    info=[]
    for idx,p in enumerate(ps):
        pl=plain(p);hits=[]      # (آية، موضع الاقتباس في الفقرة، موضع المقطع في الآية)
        for m in QUO.finditer(pl):
            q=nsp(norm(m.group(1)))
            if not q: continue
            for ai,t in enumerate(ay):
                if (q in t) and (len(q)>=6 or q==t): hits.append((ai,m.start(),t.find(q)))
        score=0
        if hits: score+=3
        if re.search(r'(^|[ :])(أي|يعني|يقول|والمعنى|المعنى|المراد|معناه|يخبر|يأمر|ينهى)[ :،]',pl): score+=2
        if idx==0: score+=4
        if taf=='tb':
            if re.match(r'^(القول في تأويل|يقول تعالى ذكره|يقول جل ثناؤه|يعني تعالى ذكره|يعني جل ثناؤه|وقوله|وأما قوله|قال أبو جعفر)',pl): score+=4
            if 'وأولى' in pl or 'والصواب من القول' in pl or 'أولى الأقوال' in pl: score+=5
            if pl.startswith('⁕') or pl.startswith('ذكر من قال'): score-=9
        if taf=='ik' and re.match(r'^(يقول تعالى|يخبر تعالى|وقوله|ثم قال|يأمر تعالى|يذكر تعالى|هذا |أي:|قال الله تعالى|لما ذكر)',pl): score+=3
        if taf=='ws' and ('أى :' in pl or 'والمعنى' in pl or 'أي :' in pl): score+=3
        if isnad_heavy(p) and not hits: score-=5
        if poetry(p): score-=6
        tj=[m.start() for m in re.finditer(TJ[taf],pl)] if taf in TJ else []
        if tj: score+=4
        info.append({'i':idx,'sc':score,'hits':hits,'pl':pl,'tj':tj})
    seg={}      # فقرة -> [(بداية، نهاية)]
    size=0
    def add(i,a,b):
        nonlocal size
        pl=info[i]['pl'];a=max(0,a);b=min(len(pl),b)
        if a>0:
            sp=pl.rfind(' ',0,a+1);a=sp+1 if sp>=0 and a-sp<40 else a
        L=seg.setdefault(i,[])
        for j,(x,y) in enumerate(L):
            if a<=y+40 and b>=x-40:
                nx,ny=min(a,x),max(b,y);size+=(ny-nx)-(y-x);L[j]=(nx,ny);return
        L.append((a,b));size+=b-a
    # ترجيح المفسّر أولاً: من قبل علامته بقليل إلى آخر الفقرة (حتى حدّ)، حتى لا يُقلب المعنى بقصّ شرطه أو استثنائه
    ntj=0;TW=2400 if taf=='tb' else 1400
    for x in sorted(info,key=lambda x:(-x['sc'],x['i'])):
        for pos in x['tj'][:2]:
            if ntj>=k+2 or size>cap+TW*(k+2): break
            add(x['i'],pos-260,pos+TW);ntj+=1
    for ai in range(k):
        by={}      # خانة في الآية (كل 14 حرفاً) -> أفضل ذكر لها: أعلى الفقرات درجةً ثم أسبقها
        for x in info:
            for (h,pos,off) in x['hits']:
                if h!=ai: continue
                key=off//14
                if key not in by or (x['sc'],-x['i'])>(by[key][0],-by[key][1]): by[key]=(x['sc'],x['i'],pos,off)
        if not by: continue
        segs=sorted(by.values(),key=lambda z:z[3])[:14]
        w=max(240,min(900,bud[ai]//len(segs)))
        for sc,i,pos,off in segs: add(i,pos-40,pos+w)
    for x in sorted(info,key=lambda x:(-x['sc'],x['i'])):
        if size>=cap: break
        if x['sc']<=0 and size>cap*0.5: break
        if x['sc']<-3: continue
        room=min(1000,cap-size+150)
        if x['hits']:
            pos=min(h[1] for h in x['hits']);add(x['i'],pos-60,pos+room)
        else: add(x['i'],0,room)
    out=[]
    for i in sorted(seg):
        pl=info[i]['pl']
        for a,b in sorted(seg[i]):
            t=pl[a:b]
            if b<len(pl): t=t.rsplit(' ',1)[0]+' …'
            if a>0: t='… '+t
            out.append(t)
    return '\n'.join(out),len(ps),sum(len(x['pl']) for x in info)
