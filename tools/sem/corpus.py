# مادة تدريب «البحث الذكي» في الأحاديث: نصوص الكتب الأساسية + عبارات تشبه أسئلة الناس مربوطة بأحاديثها.
# corpus.py <had/> <workdir/>   → docs.txt (سطر لكل حديث أساسي بمعرّفه) و phr.jsonl (عبارة + أحاديثها + نوعها + هل هي للاختبار)
import json,gzip,glob,os,re,sys,random,hashlib,collections
D=sys.argv[1] if len(sys.argv)>1 else 'had/';V=D+'v2/';O=sys.argv[2] if len(sys.argv)>2 else 'semw/';os.makedirs(O,exist_ok=True)
random.seed(7)
TSH=re.compile('[\u064b-\u065f\u0670\u06d6-\u06ed\u0640]')
clean=lambda s:re.sub(r'\s+',' ',TSH.sub('',s)).strip()
num=lambda p:int(os.path.basename(p).split('.')[0])
I=json.load(gzip.open(V+'idx.json.gz'));MAIN=I['order'];NM=sum(I['books'][k]['c'] for k in MAIN)
ISN0=re.compile(r'^(و?حدثنا|و?حدثني|و?أخبرنا|و?أخبرني|و?أنبأنا)');CUT=re.compile(r'(قال|يقول|أن|عن|سمعت|سمع|كان) (رسول الله|النبي)');ISN=re.compile(r'(حدثنا|حدثني|أخبرنا|أخبرني|أنبأنا| بن | ابن |، عن )')
def mstart(h):
    if h[7]:return h[7]
    tx=h[2];m=re.search('["«“]',tx);m=m.start() if m else -1
    return m if (m>25 and m<len(tx)-20) else 0
docs=[None]*NM;gid=[0]*NM;hx={}
for k in MAIN:
    B=I['books'][k];li=0
    for p in sorted(glob.glob(f'{V}c/{k}/*.gz'),key=num):
        for h in json.load(gzip.open(p)):
            d=B['base']+li;li+=1;t=clean(h[2][mstart(h):]);t=re.sub(r'^["«“ .]+','',t)
            if ISN0.match(t):      # بقي السند في أول النص: نبدأ من أول ذكر للنبي ﷺ بعد الرواة
                m=CUT.search(t,20)
                if m and m.start()<len(t)*0.8:t=t[m.start():]
            docs[d]=t[:1400];gid[d]=h[10] or 0
            if h[9]:hx[d]=h[9]
assert all(x is not None for x in docs)
open(O+'docs.txt','w',encoding='utf8').write('\n'.join(x.replace('\n',' ') for x in docs))
json.dump(gid,open(O+'gid.json','w'))      # مجموعة كل حديث (الروايات المتشابهة)
G={}
for p in glob.glob(V+'g/*.gz'):G.update(json.load(gzip.open(p)))
gm={int(g):[d for d in v[2] if d<NM] for g,v in G.items()}
TP={}
for p in glob.glob(V+'tp/*.gz'):TP.update(json.load(gzip.open(p)))
P=[]      # (نص، أحاديث، نوع، اختبار)
def add(t,ds,k,h=0):
    t=clean(t);ds=sorted(set(d for d in ds if d<NM))
    if len(t)<3 or not ds:return
    if len(ds)>60:ds=random.sample(ds,60)
    P.append({'t':t[:200],'d':ds,'k':k,'h':h})
# 1) الموضوعات القصيرة ← أحاديث مجموعاتها، والآباء ← أحاديث الأبناء
up=collections.defaultdict(set);root=I['troot']
for tid,v in TP.items():
    gl=([v[2]] if v[2] else [])+(v[3] or []);ds=[d for g in gl for d in gm.get(g,[])]
    if not ds:continue
    nw=len(v[0].split())
    if nw<=8:
        held=1 if (int(hashlib.md5(tid.encode()).hexdigest(),16)%12==0 and len(set(ds))<=40) else 0
        add(v[0],ds,'T',held)
    p=v[1];n=0
    while p and p!=root and str(p) in TP and n<3:
        up[p].update(ds);p=TP[str(p)][1];n+=1
for p,ds in up.items():
    nm=TP[str(p)][0]
    if len(nm.split())<=8:add(nm,list(ds),'U')
# 2) عناوين كتب المصنفات ← أحاديثها
for k in MAIN:
    B=I['books'][k]
    for s in B.get('sec') or []:
        ds=[B['base']+i for r in s[1] for i in range(r[0],r[1]+1)];add(re.sub(r'^كتاب ','',s[0]),ds,'S')
# 3) موسوعة الأحاديث: العنوان والشرح والفوائد والتصنيف بالعربية المعاصرة ← الحديث ورواياته
HC=json.load(gzip.open(V+'hc.json.gz'));cat=HC['cat'];cd=collections.defaultdict(set)
sent=lambda s:[x.strip() for x in re.split(r'[.؛\n!؟]+',clean(s)) if 5<=len(x.split())<=32]
for d,x in hx.items():
    tg=[d]+gm.get(gid[d],[])
    if x.get('t'):add(x['t'],tg,'Ht')
    hh=2 if int(hashlib.md5(str(d).encode()).hexdigest(),16)%14==0 else 0      # أحاديث يُحجز شرحها وفوائدها للاختبار (أسئلة بصياغة معاصرة)
    for s in sent(x.get('e') or '')[:3]:add(s,tg,'He',hh)
    for f in (x.get('f') or [])[:4]:
        for s in sent(f)[:1]:add(s,tg,'Hf',hh)
    for c in x.get('c') or []:
        c=str(c);n=0
        while c in cat and n<4:cd[c].update(tg);c=str(cat[c][1]);n+=1
for c,ds in cd.items():add(cat[c][0],list(ds),'Hc')
# 4) مقاطع من المتن نفسه (٣–٧ كلمات) ← حديثها
for d,t in enumerate(docs):
    w=t.split()
    if len(w)<6:continue
    for _ in range(2):
        n=random.randint(3,7);i=random.randint(0,max(0,len(w)-n));sp=' '.join(w[i:i+n])
        if not ISN.search(' '+sp+' '):add(sp,[d]+gm.get(gid[d],[])[:20],'X')
random.shuffle(P)
with open(O+'phr.jsonl','w',encoding='utf8') as f:
    for x in P:f.write(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n')
c=collections.Counter(x['k'] for x in P);print('docs',NM,'phrases',len(P),dict(c),'heldout T',sum(x['h']==1 for x in P),'heldout paraphrase',sum(x['h']==2 for x in P))
