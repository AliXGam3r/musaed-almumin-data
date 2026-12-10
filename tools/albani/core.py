# فهرس متون كتبنا الأساسية للمطابقة (نفس تطبيع shlink.py)
import json,gzip,re,os,collections,math
V='/home/claude/musaed-almumin-data/had/v2/'
def norm(s):
    s=re.sub('[ً-ْٰـ]','',s);s=re.sub('[أإآٱ]','ا',s).replace('ى','ي').replace('ة','ه').replace('ؤ','و').replace('ئ','ي')
    return re.sub(r'\s+',' ',re.sub('[^ء-ي0-9 ]',' ',s)).strip()
PRE=['وبال','فبال','وال','فال','بال','كال','ولل','فلل','لل','ال']
def stem(w):
    for p in PRE:
        if w.startswith(p) and len(w)-len(p)>=3:return w[len(p):]
    return w
def toks(s):return [stem(w) for w in norm(re.sub('[ؤئء]','',s)).split() if len(w)>1]
I=json.load(gzip.open(V+'idx.json.gz'))
def rows(k):
    B=I['books'][k];out=[]
    for ci in range((B['c']+I['ch']-1)//I['ch']):out+=json.load(gzip.open(f'{V}c/{k}/{ci}.json.gz'))
    return out
CORE=I['order'];D=[];DK=[];RW={}
for k in CORE:
    RW[k]=rows(k);base=I['books'][k]['base']
    for li,r in enumerate(RW[k]):
        full=toks(r[2]);ms=r[7] or 0
        matn=toks(r[2][ms:]) if ms else full
        D.append((base+li,r[10] or 0,matn,frozenset(full),len(matn) if ms else None,r));DK.append(k)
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
def cands(q,top=60):
    c=collections.Counter()
    for t in set(q):
        if t in INV:
            w=math.log(len(D)/df[t])
            for i in INV[t]:c[i]+=w
    return [i for i,_ in c.most_common(top)]
def cov(q,i):
    qg=list(zip(q,q[1:],q[2:]))
    if not qg:return 0.0
    g=g3(i);return sum(1 for x in qg if x in g)/len(qg)
