import json,gzip,re,os,collections,sqlite3,array,sys
D='/home/claude/musaed-almumin-data/had/';O=D+'v2/'
for d in ['c','s','b','r','rd','g','tp','tq']:os.makedirs(O+d,exist_ok=True)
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
CH=50
idx=json.load(open(D+'index.v1.json'))
order=idx['order']+[k for g in idx['lib'] for k in g['b']]
kg=sqlite3.connect('file:/home/claude/big/kg/hadith-kg.db?mode=ro',uri=True)
CORE={'bukhari':1,'muslim':2,'tirmidhi':3,'abudawud':4,'nasai':5,'ibnmajah':6,'malik':8}
def toks4(s):return set(w for w in norm(s).split() if len(w)>3)
def core_gid(k,P):
    bid=CORE[k];K=[(i,n,toks4(t),g) for i,n,t,g in kg.execute("select id,no_inbook,nass,group_id from hadiths where book_id=?",(bid,))]
    byno=collections.defaultdict(list);inv=collections.defaultdict(list)
    for j,x in enumerate(K):
        byno[x[1]].append(j)
        for w in x[2]:inv[w].append(j)
    df={w:len(v) for w,v in inv.items()};out={}
    for li,h in enumerate(P['h']):
        t=toks4(h[2]);best=(0,None)
        if not t:continue
        for j in byno.get(h[0],[]):
            ov=len(t&K[j][2])/max(1,min(len(t),len(K[j][2])))
            if ov>best[0]:best=(ov,j)
        if best[0]<0.75:
            cand=collections.Counter()
            for w in sorted(t,key=lambda w:df.get(w,1e9))[:8]:
                for j in inv.get(w,[])[:400]:cand[j]+=1
            for j,_ in cand.most_common(12):
                ov=len(t&K[j][2])/max(1,min(len(t),len(K[j][2])))
                if ov>best[0]:best=(ov,j)
        if best[0]>=0.75 and K[best[1]][3]:out[li]=K[best[1]][3]
    return out
uni=collections.defaultdict(lambda:array.array('I'));bi=collections.defaultdict(lambda:array.array('I'))
levels=[];types=[];books={};base=0;rawidocs=collections.defaultdict(lambda:array.array('I'));grpdocs=collections.defaultdict(list);tf=collections.Counter()
doc_tokens_tmp=[]
for k in order:
    B=idx['books'][k];P=json.load(gzip.open(D+B['f'][4:]));lib=bool(P.get('lib'))
    NR=json.load(gzip.open(D+k+'.nar.v1.json.gz'))['c'] if k in CORE else {}
    GM=json.load(gzip.open(D+f'lib/{k}.g.v1.json.gz')) if lib and os.path.exists(D+f'lib/{k}.g.v1.json.gz') else {}
    CG=core_gid(k,P) if k in CORE else {}
    X=P.get('x') or {};cat=P.get('cat')
    rows=[]
    for li,h in enumerate(P['h']):
        gr=[[P['G'][a],P['gs'][b]] for a,b in h[3]] if h[3] else []
        ty=h[5] if len(h)>5 else '';ch=(h[6] if len(h)>6 else None) or NR.get(str(h[0])) or []
        ms=h[7] if len(h)>7 else 0;sh=h[8] if len(h)>8 else ''
        x=X.get(str(h[0])) if X else None
        gid=(GM.get(str(h[0])) if lib else CG.get(li)) or 0
        rows.append([h[0],h[1],h[2],gr,h[4],ty,ch,ms,sh,x,gid])
        d=base+li;levels.append(h[4]);types.append(ty or '-')
        for r in ch:rawidocs[r].append(d)
        if gid:grpdocs[gid].append(d)
        txt=h[2][ms:] if ms else h[2]
        if x:txt=x.get('t','')+' '+' '.join(cat[str(c)][0] for c in x.get('c',[]) if str(c) in cat)+' '+txt
        elif not lib and h[1]>=0 and h[1]<len(P['sec']):txt=P['sec'][h[1]]+' . '+txt
        st=[stem(w) for w in norm(txt).split() if len(w)>1]
        seen=set()
        for w in st:
            if w not in seen:seen.add(w);uni[w].append(d)
        tf.update(seen)
        sb=set()
        for a,b2 in zip(st,st[1:]):
            if len(a)>2 and len(b2)>2:sb.add(a+' '+b2)
        doc_tokens_tmp.append(sb)
    for i in range(0,len(rows),CH):W(f'c/{k}/{i//CH}.json.gz',rows[i:i+CH])
    m={'n':B['n'],'a':B['a'],'c':len(rows),'base':base}
    if lib:m['lib']=1
    if P['sec'] and len(P['sec'])>1:
        sec=[]
        for si,name in enumerate(P['sec']):
            rg=[];start=None;prev=None
            for li,h in enumerate(P['h']):
                if h[1]==si:
                    if start is None:start=li
                    prev=li
                elif start is not None:rg.append([start,prev]);start=None
            if start is not None:rg.append([start,prev])
            sec.append([name,rg])
        m['sec']=sec
    if cat:
        cd=collections.defaultdict(list)
        for li,h in enumerate(P['h']):
            for c in (X.get(str(h[0])) or {}).get('c',[]):cd[c].append(li)
        W('hc.json.gz',{'cat':cat,'docs':cd});m['cat']=1
    if P.get('note'):m['note']=P['note']
    books[k]=m;base+=len(rows);print(k,len(rows),flush=True)
N=base;print('docs',N,'stems',len(uni))
stopU={w for w,c in tf.items() if c>N*0.06};top200={w for w,_ in tf.most_common(220)}
for d,sb in enumerate(doc_tokens_tmp):
    for t in sb:
        a,b2=t.split(' ')
        if a in top200 or b2 in top200:continue
        bi[t].append(d)
del doc_tokens_tmp
def dump(post,sub,NB,minlen=1):
    bk=collections.defaultdict(dict);tot=0
    for w,a in post.items():
        if len(a)<minlen:continue
        dl=[];p=0
        for x in a:dl.append(x-p);p=x
        bk[fnv(w)%NB][w]=dl
    for b,o in bk.items():tot+=W(f'{sub}/{b}.json.gz',o)
    return tot
for w in stopU:uni.pop(w,None)
NS=4096;NBI=4096
print('uni MB',round(dump(uni,'s',NS)/1048576,1),'stop',len(stopU));print('bigrams',len(bi),'MB',round(dump(bi,'b',NBI,2)/1048576,1))
W('meta.json.gz',{'l':''.join(levels),'t':''.join(types)})
# الرواة
R=json.load(gzip.open(D+'rawis.v2.json.gz'))['r'];AQ={}
for b in range(idx['aqn']):AQ.update(json.load(gzip.open(D+idx['aq'].replace('had/','').replace('{b}',str(b)))))
NR_=256;rb=collections.defaultdict(dict);rdb=collections.defaultdict(dict);names=[]
for i,r in R.items():
    rb[int(i)%NR_][i]=[r,AQ.get(i,[])];names.append([int(i),r[0],r[1],r[15],len(rawidocs.get(int(i),[])),r[2],r[10]])
for i,a in rawidocs.items():rdb[i%NR_][str(i)]=list(a)
print('rawis K',sum(W(f'r/{b}.json.gz',o) for b,o in rb.items())//1024,'rawidocs K',sum(W(f'rd/{b}.json.gz',o) for b,o in rdb.items())//1024,'names K',W('rn.json.gz',names)//1024)
# المجموعات والموضوعات
NG=128;gb=collections.defaultdict(dict);G={}
for b in range(idx['top']['gn']):G.update(json.load(gzip.open(D+f'grp/g{b}.v1.json.gz')))
for g,v in G.items():
    dl=grpdocs.get(int(g))
    if dl:gb[int(g)%NG][g]=[v[0],v[1],dl]
print('groups',sum(len(o) for o in gb.values()),'K',sum(W(f'g/{b}.json.gz',o) for b,o in gb.items())//1024)
have={int(g) for o in gb.values() for g in o}
T=json.load(gzip.open(D+'topics.v1.json.gz'))['t'];kids=collections.defaultdict(list)
for i,v in T.items():kids[v[1]].append(int(i))
sys.setrecursionlimit(20000);under={}
def walk(i):
    v=T[str(i)];gs=[v[2]] if v[2] in have else []
    for c in kids.get(i,[]):gs+=walk(c)
    under[i]=gs;return gs
roots=kids[0]
for r in roots:walk(r)
NT=128;tb=collections.defaultdict(dict);tqp=collections.defaultdict(list)
for i,v in T.items():
    i=int(i)
    if not under.get(i):continue
    tb[i%NT][str(i)]=[v[0],v[1],v[2] if v[2] in have else 0,[c for c in kids.get(i,[]) if under.get(c)],under[i][:60],len(under[i])]
    for w in set(stem(x) for x in norm(v[0]).split() if len(x)>1):tqp[w].append(i)
NQ=64;qb=collections.defaultdict(dict)
for w,a in tqp.items():qb[fnv(w)%NQ][w]=a
print('topics K',sum(W(f'tp/{b}.json.gz',o) for b,o in tb.items())//1024,'tq K',sum(W(f'tq/{b}.json.gz',o) for b,o in qb.items())//1024)
root=roots[0] if len(roots)==1 else 0
W('idx.json.gz',{'v':2,'n':N,'ch':CH,'books':books,'order':idx['order'],'lib':idx['lib'],'ns':NS,'nb':NBI,'nr':NR_,'ng':NG,'nt':NT,'nq':NQ,'troot':root,'tn':len(tb) and sum(len(o) for o in tb.values()),'pre':PRE,'hev':idx.get('hev'),'sharh':idx.get('sharh'),'stop':sorted(stopU)})
print('done')
