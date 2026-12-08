import json,gzip,os,collections,sys,re,glob
D='/home/claude/musaed-almumin-data/had/';O=D+'v2/'
sys.path.insert(0,'/home/claude/had')
def W(path,obj):
    z=gzip.compress(json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);os.makedirs(os.path.dirname(O+path),exist_ok=True);open(O+path,'wb').write(z);return len(z)
def norm(s):
    s=re.sub('[ً-ْٰـ]','',s);s=re.sub('[أإآٱ]','ا',s).replace('ى','ي').replace('ة','ه').replace('ؤ','و').replace('ئ','ي')
    return re.sub(r'\s+',' ',re.sub('[^ء-ي0-9 ]',' ',s)).strip()
PRE=['وبال','فبال','وال','فال','بال','كال','ولل','فلل','لل','ال']
def stem(w):
    for p in PRE:
        if w.startswith(p) and len(w)-len(p)>=3:return w[len(p):]
    return w
def fnv(s):
    h=0x811c9dc5
    for b in s.encode('utf8'):h=((h^b)*0x01000193)&0xffffffff
    return h
have=set()
for f in glob.glob(O+'g/*.json.gz'):have|={int(g) for g in json.load(gzip.open(f))}
T=json.load(gzip.open(D+'topics.v1.json.gz'))['t'];kids=collections.defaultdict(list)
for i,v in T.items():kids[v[1]].append(int(i))
sys.setrecursionlimit(20000);under={}
def walk(i):
    v=T[str(i)];gs=[v[2]] if v[2] in have else []
    for c in kids.get(i,[]):gs+=walk(c)
    under[i]=gs;return gs
for r in kids[0]:walk(r)
for d in ['tp','tq','tk']:
    for f in glob.glob(O+d+'/*'):os.remove(f)
NT=128;tb=collections.defaultdict(dict);tk=collections.defaultdict(dict);tqp=collections.defaultdict(list)
for i,v in T.items():
    i=int(i)
    if not under.get(i):continue
    g=v[2] if v[2] in have else 0
    tb[i%NT][str(i)]=[v[0],v[1],g,under[i][:60],len(under[i])]
    tk[v[1]%NT].setdefault(str(v[1]),[]).append([i,v[0],1 if any(under.get(c) for c in kids.get(i,[])) else 0,g,len(under[i])])
    ws=sorted(set(w for w in (re.sub('[اوي]','',stem(x)) for x in norm(v[0]).split() if len(x)>1) if len(w)>1))
    for w in ws:tqp[w].append([i,v[0],len(under[i])])
    if len(ws)<=8:
        for x in range(len(ws)):
            for y in range(x+1,len(ws)):tqp[ws[x]+' '+ws[y]].append([i,v[0],len(under[i])])
NQ=256;qb=collections.defaultdict(dict)
for w,a in tqp.items():
    a.sort(key=lambda x:(len(x[1].split()),-x[2]));qb[fnv(w)%NQ][w]=a[:150]
print('tp K',sum(W(f'tp/{b}.json.gz',o) for b,o in tb.items())//1024,'tk K',sum(W(f'tk/{b}.json.gz',o) for b,o in tk.items())//1024,'tq K',sum(W(f'tq/{b}.json.gz',o) for b,o in qb.items())//1024)
print([x[1] for x in tqp.get('تسبح',[]) if 'صلا' in x[1]][:6])

import gzip,json
I=json.load(gzip.open(O+'idx.json.gz'));I['nq']=NQ
open(O+'idx.json.gz','wb').write(gzip.compress(json.dumps(I,ensure_ascii=False,separators=(',',':')).encode(),9,mtime=0))
print('pair',[x[1] for x in tqp.get('تسبح صله',[])][:6],len(tqp.get('صله',[])))
