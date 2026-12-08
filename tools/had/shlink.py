# يحوّل صفحات الشروح المجلوبة إلى مقاطع (شرح كل حديث)، ويربطها بأحاديثنا، ويكتبها مضغوطة في had/v2/x/ مع خريطة shx.json.gz
# النص يُنقل كما هو (كلام المؤلف فقط؛ الحواشي حُذفت عند الجلب). لا يُكتب أي نص من عندنا.
import json,gzip,re,os,sys,collections,glob,math
V='/home/claude/musaed-almumin-data/had/v2/';SH='/home/claude/had/sh/'
BOOKS=[('fath','1673','فتح الباري شرح صحيح البخاري','ابن حجر العسقلاني (ت 852هـ)'),
       ('nawawim','1711','المنهاج شرح صحيح مسلم بن الحجاج','النووي (ت 676هـ)'),
       ('subul','21590','سبل السلام شرح بلوغ المرام','الصنعاني (ت 1182هـ)')]
def norm(s):
    s=re.sub('[ً-ْٰـ]','',s);s=re.sub('[أإآٱ]','ا',s).replace('ى','ي').replace('ة','ه').replace('ؤ','و').replace('ئ','ي')
    return re.sub(r'\s+',' ',re.sub('[^ء-ي0-9 ]',' ',s)).strip()
PRE=['وبال','فبال','وال','فال','بال','كال','ولل','فلل','لل','ال']
def stem(w):
    for p in PRE:
        if w.startswith(p) and len(w)-len(p)>=3:return w[len(p):]
    return w
def toks(s):return [stem(w) for w in norm(re.sub('[ؤئء]','',s)).split() if len(w)>1]
import difflib
AD=str.maketrans('٠١٢٣٤٥٦٧٨٩','0123456789')
def W(path,obj):
    os.makedirs(os.path.dirname(V+path),exist_ok=True);b=gzip.compress(json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode(),9,mtime=0);open(V+path,'wb').write(b);return len(b)
I=json.load(gzip.open(V+'idx.json.gz'))
def rows(k):
    B=I['books'][k];out=[]
    for ci in range((B['c']+I['ch']-1)//I['ch']):out+=json.load(gzip.open(f'{V}c/{k}/{ci}.json.gz'))
    return out
# ---------- المتن الذي نطابق عليه: الكتب الأساسية ----------
CORE=I['order'];D=[];DK=[]   # D[i]=(docId,gid,tokens)
RW={}
for k in CORE:
    RW[k]=rows(k);base=I['books'][k]['base']
    for li,r in enumerate(RW[k]):D.append((base+li,r[10] or 0,toks(r[2][(r[7] or 0):] if k not in('bukhari','muslim') else r[2])));DK.append(k)
df=collections.Counter()
for d in D:df.update(set(d[2]))
INV=collections.defaultdict(list)
for i,d in enumerate(D):
    for t in set(d[2]):
        if df[t]<3000:INV[t].append(i)
G3=[None]*len(D)
def g3(i):
    if G3[i] is None:
        t=D[i][2];G3[i]=set(zip(t,t[1:],t[2:]))
    return G3[i]
def match(q,only=None,lo=None,hi=None,top=40,lcs=False):
    """يعيد [(score,i)] مرتبة؛ score = نسبة ثلاثيات الكلمات من الاقتباس الموجودة في الحديث"""
    q=q[:80]
    if len(q)<3:return []
    c=collections.Counter()
    for t in set(q):
        if t in INV:
            w=math.log(len(D)/df[t])
            for i in INV[t]:
                if only and DK[i]!=only:continue
                if lo is not None and not(lo<=i<=hi):continue
                c[i]+=w
    qg=list(zip(q,q[1:],q[2:]));out=[]
    for r,(i,_) in enumerate(c.most_common(top)):
        s=sum(1 for x in qg if x in g3(i))/len(qg)
        if lcs and s<0.9 and r<10 and len(q)>=5:
            l=sum(b.size for b in difflib.SequenceMatcher(None,q,D[i][2],autojunk=False).get_matching_blocks() if b.size>=2)/len(q)
            s=max(s,l*0.92)
        out.append((s,i))
    out.sort(key=lambda x:-x[0]);return out
# ---------- قراءة الصفحات ----------
def pages(bid):
    P={}
    for f in [f'{SH}raw_{bid}.jsonl']+sorted(glob.glob(f'{SH}raw_{bid}_*.jsonl')):
        for l in open(f,encoding='utf8'):
            try:r=json.loads(l)
            except Exception:continue
            P[r['id']]=r
    return [P[i] for i in sorted(P)]
MK=re.compile(r'^\[?\(?(باب|كتاب|بَاب|كِتَاب|قَوْلُهُ|قوله|\[[٠-٩]+\]|[٠-٩]+ - )')
def stream(bid):
    """فقرات متتالية [(pageId,text)]؛ تُوصل الفقرة المقطوعة بين صفحتين"""
    out=[]
    for pg in pages(bid):
        ps=[p.replace('\x01','').strip() for p in pg['p']];ps=[p for p in ps if p]
        for j,p in enumerate(ps):
            if j==0 and out and out[-1][0]!=pg['id'] and not MK.match(p) and not re.search(r'[.!؟:»)\]]\s*$',out[-1][1]) and pg['id']-out[-1][0]==1:
                out[-1]=(out[-1][0],out[-1][1]+' '+p)
            else:out.append((pg['id'],p))
    return out
def chain(c):
    """c=[(pos,n)] → المقبول منها بتسلسل صاعد مع السماح بقفزة تؤكدها العلامات التالية"""
    ok=[];last=0
    for x,(pos,n) in enumerate(c):
        if n<=last:continue
        if n<=last+40 or any(n<m<=n+6 for _,m in c[x+1:x+4]):ok.append((pos,n));last=n
    return ok
def cut_heads(seg):
    """عناوين الأبواب في ذيل المقطع تخص الحديث التالي"""
    h=[]
    while seg and len(seg[-1])<220 and re.match(r'^\(?(باب|كتاب|بَاب|كِتَاب)',seg[-1]):h.insert(0,seg.pop())
    return h
OUT={}  # key → [(title,paras,docIdxs)]
def segs_numbered(S,rx,drop=None):
    c=[]
    for pos,(pg,t) in enumerate(S):
        m=rx.match(t)
        if m:c.append((pos,int(m.group(1).translate(AD))))
    ok=chain(c);res=[];carry=[]
    for x,(pos,n) in enumerate(ok):
        end=ok[x+1][0] if x+1<len(ok) else len(S)
        ps=[t for _,t in S[pos:end] if not(drop and drop.match(t))];nxt=cut_heads(ps) if x+1<len(ok) else []
        res.append((n,carry+ps));carry=nxt
    return res,len(c)
# ---------- فتح الباري ----------
def do_fath():
    S=stream('1673');res,nc=segs_numbered(S,re.compile(r'^([٠-٩]{1,4}) - '),re.compile(r'^\[الحديث'))
    R=RW['bukhari'];byno=collections.defaultdict(list)
    for li,r in enumerate(R):byno[int(r[0])].append(li)
    off=next(i for i,k in enumerate(DK) if k=='bukhari');out=[];hit=0
    for n,ps in res:
        q=toks(re.sub(r'^[٠-٩]+ - ','',ps[0]))[:60];best=None
        cand=list(byno.get(n,[]))
        sc=[(sum(1 for x in zip(q,q[1:],q[2:]) if x in g3(off+li))/max(1,len(q)-2),li) for li in cand]
        if sc and max(sc)[0]>=0.35:best=max(sc)[1]
        elif len(q)>=6:
            lo=off+max(0,(cand[0] if cand else n)-60);m=match(q,'bukhari',lo,lo+120)
            if m and m[0][0]>=0.5:best=m[0][1]-off
        if best is not None:hit+=1
        out.append((f'حديث رقم {n}',ps,[off+best] if best is not None else []))
    print('fath: stream',len(S),'markers',nc,'segs',len(res),'linked',hit,'last no',res[-1][0] if res else 0);return out
# ---------- شرح النووي على مسلم ----------
def do_nawawi():
    S=stream('1711');res,nc=segs_numbered(S,re.compile(r'^\[([٠-٩]{1,4})\]'))
    off=next(i for i,k in enumerate(DK) if k=='muslim');nm=len(RW['muslim']);out=[];hit=0;last=0;lastn=0;miss=0;fb=0;JT=[None]*nm
    for n,ps in res:
        qs=[]
        for p in ps[:5]:
            for m in re.findall(r'\(([^()]{12,400})\)',p[:3000]):
                t=toks(m)
                if len(t)>=4:qs.append(t)
        h0=toks(re.sub(r'^\[[٠-٩]+\]\s*((و?قَوْلُهُ|و?قوله|قَالَ|قال)\s*)?(صَلَّى اللَّهُ عَلَيْهِ وَسَلَّمَ|صلى الله عليه وسلم)?','',next((p for p in ps if re.match(r'^\[[٠-٩]+\]',p)),ps[0]))[:400])[:22]
        if len(h0)>=8:qs.append(h0)
        wide=miss>=12;exp=last+int((n-lastn)*2.6)
        lo=off+max(0,last-30);hi=off+(nm-1 if wide else min(nm-1,exp+140));best=None;bk=(0,0)
        for q in qs[:7]:
            need=0.99 if len(q)<5 else (0.85 if (wide or q is h0) else 0.7)
            if wide and len(q)<8:continue
            for sc,i in match(q,'muslim',lo,hi,lcs=True)[:5]:
                if sc<need:break
                key=(round(sc,1),-abs(i-off-exp))
                if key>bk:bk=key;best=i-off
        if best is None and not wide:
            # احتياط: اقتباسات قصيرة (أسماء رواة وألفاظ) متتابعة داخل نافذة ضيقة حول الموضع المتوقع
            sq=[]
            for p in ps[:8]:
                for m in re.findall(r'\(([^()]{5,400})\)',p[:4000]):
                    t=toks(m)
                    if 2<=len(t)<=30:sq.append(' '+' '.join(t)+' ')
            sq=list(dict.fromkeys(sq))[:14];bc=(0,0,0)
            for li in range(max(0,last-5),min(nm,exp+80)):
                if JT[li] is None:JT[li]=' '+' '.join(D[off+li][2])+' '
                hs=[q for q in sq if q in JT[li]];tk=sum(q.count(' ')-1 for q in hs)
                key=(len(hs),tk,-abs(li-exp))
                if key>bc:bc=key;cand=li
            if bc[0]>=2 and bc[1]>=6:best=cand;fb+=1
        if best is not None:hit+=1;miss=0;last=max(last,best);lastn=n
        else:miss+=1
        out.append((f'حديث رقم {n}',ps,[off+best] if best is not None else []))
    print('fallback',fb);print('nawawi: stream',len(S),'markers',nc,'segs',len(res),'linked',hit,'last no',res[-1][0] if res else 0,'last li',last,'of',nm);return out
# ---------- سبل السلام ----------
def do_subul():
    S=stream('21590');rx=re.compile(r'^([٠-٩]{1,4}) - ');c=[]
    for pos,(pg,t) in enumerate(S):
        m=rx.match(t)
        if m:c.append((pos,int(m.group(1).translate(AD))))
    ok=chain(c);mpos={pos for pos,_ in ok}
    C=[(pg,t) for pos,(pg,t) in enumerate(S) if pos not in mpos]   # مجرى الشرح
    M=[(S[pos][0],n,rx.sub('',S[pos][1])) for pos,n in ok]         # المتون
    starts=[];cur=0
    for pg,n,t in M:
        mt=toks(t)[:2];found=None
        if mt:
            for j in range(cur,len(C)):
                if C[j][0]<pg:continue
                if C[j][0]>pg+5:break
                ct=toks(re.sub(r'^[\[\("« ]+','',C[j][1])[:120])[:len(mt)]
                if ct==mt:found=j;break
        starts.append(found)
        if found is not None:cur=found+1
    out=[];hit=0;segof={}
    idxs=[x for x in range(len(M)) if starts[x] is not None]
    for a,x in enumerate(idxs):
        end=starts[idxs[a+1]] if a+1<len(idxs) else len(C)
        ps=[t for _,t in C[starts[x]:end]];segof[x]=len(out);out.append([f'حديث رقم {M[x][1]}',[M[x][2]]+ps,[]])
    lastseg=None
    for x,(pg,n,t) in enumerate(M):
        if x in segof:lastseg=segof[x]
        elif lastseg is not None:out[lastseg][1].insert(1,t) if False else None
        si=segof.get(x,lastseg)
        if si is None:continue
        q=toks(' '.join(re.findall('«([^»]+)»',t)) or t)
        m=match(q) if len(q)>=4 else []
        if m and m[0][0]>=(0.7 if len(q)>=7 else 0.99):
            hit+=1
            for s,i in m:
                if s>=max(0.7,m[0][0]-0.1) and i not in out[si][2]:out[si][2].append(i)
    print('subul: stream',len(S),'matn',len(M),'located',len(idxs),'matched',hit,'last no',M[-1][1] if M else 0);return [tuple(o) for o in out]
# ---------- الكتابة ----------
import shutil
if os.path.isdir(V+'x'):shutil.rmtree(V+'x')
which=sys.argv[1:] or ['fath','nawawim','subul'];FN={'fath':do_fath,'nawawim':do_nawawi,'subul':do_subul}
MD=collections.defaultdict(list);MG={};meta=[];tot=0
for bi,(key,bid,name,author) in enumerate(BOOKS):
    if key not in which:meta.append({'k':key,'n':name,'a':author,'c':0});continue
    segs=FN[key]();files=[];cur=[];sz=0;ref={}
    for si,(title,ps,docs) in enumerate(segs):
        ref[si]=(len(files),len(cur));cur.append([title,ps]);sz+=sum(len(p) for p in ps)
        if sz>=45000:files.append(cur);cur=[];sz=0
    if cur:files.append(cur)
    for fi,f in enumerate(files):tot+=W(f'x/{key}/{fi}.json.gz',f)
    for si,(title,ps,docs) in enumerate(segs):
        L=sum(len(p) for p in ps);r=[bi,ref[si][0],ref[si][1]]
        for i in docs:
            d,g,_=D[i]
            if r not in MD[d]:MD[d].append(r)
            if g and (( g,bi) not in MG or MG[(g,bi)][0]<L):MG[(g,bi)]=(L,r)
    meta.append({'k':key,'n':name,'a':author,'c':len(segs)})
    print(key,'files',len(files),'segs',len(segs))
Gm=collections.defaultdict(list)
for (g,bi),(L,r) in sorted(MG.items()):Gm[str(g)].append(r)
print('shx K',W('shx.json.gz',{'b':meta,'d':{str(k):v for k,v in MD.items()},'g':Gm})//1024,'docs',len(MD),'groups',len(Gm),'text K',tot//1024)
# تغطية: كم رواية من الكل لها شرح من هذه الكتب عبر مجموعتها
gz=json.load(gzip.open(V+'sh.json.gz'));cov=set(int(k) for k in MD);n=0
for b in range(I['ng']):
    for g,x in json.load(gzip.open(f'{V}g/{b}.json.gz')).items():
        if g in Gm:cov.update(x[2])
print('covered docs (direct+group)',len(cov))
