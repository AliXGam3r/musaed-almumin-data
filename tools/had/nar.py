import sqlite3,json,gzip,re,collections,os
c=sqlite3.connect('file:/home/claude/big/kg/hadith-kg.db?mode=ro',uri=True)
D='/home/claude/musaed-almumin-data/had/'
print(c.execute("select id,name,hadith_qty from books where id<=12").fetchall())
def nrm(s):
    s=re.sub('[ً-ْٰـ]','',s);s=re.sub('[أإآٱ]','ا',s).replace('ى','ي').replace('ة','ه');return re.sub('[^ء-ي ]',' ',s)
def toks(s):return set(w for w in nrm(s).split() if len(w)>3)
BK={'bukhari':1,'muslim':2,'tirmidhi':3,'abudawud':4,'nasai':5,'ibnmajah':6,'malik':8}
r=c.execute("select id from books where name like '%النسائي%' and (name like '%الصغرى%' or name like '%المجتبى%' or name like 'سنن النسائي%') order by hadith_qty desc").fetchall();print('nasai cand',r)
pass
used=collections.Counter();stats={}
for k,bid in BK.items():
    if not bid:continue
    P=json.load(gzip.open(D+k+'.v1.json.gz'))
    K=[(i,n,toks(t)) for i,n,t in c.execute("select id,no_inbook,nass from hadiths where book_id=?",(bid,))]
    byno=collections.defaultdict(list);inv=collections.defaultdict(list)
    for j,(i,n,t) in enumerate(K):
        byno[n].append(j)
        for w in t:inv[w].append(j)
    df={w:len(v) for w,v in inv.items()}
    out={};hit=0;fz=0
    for h in P['h']:
        t=toks(h[2]);best=(0,None)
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
                if ov>best[0]:best=(ov,j);
            if best[0]>=0.8:fz+=1
        if best[0]>=0.75:
            hid=K[best[1]][0]
            sid=c.execute("select id from sanads where hadith_id=? order by id limit 1",(hid,)).fetchone()
            if not sid:continue
            ch=[x[0] for x in c.execute("select rawi_id from sanad_rawis where sanad_id=? and pos>0 order by pos",(sid[0],))]
            if ch:out[str(h[0])]=ch;hit+=1;used.update(ch)
    z=gzip.compress(json.dumps({'k':k,'v':1,'c':out},separators=(',',':')).encode(),9,mtime=0);open(D+k+'.nar.v1.json.gz','wb').write(z)
    stats[k]=[len(P['h']),hit,fz,len(z)];print(k,'ours',len(P['h']),'linked',hit,'fuzzy',fz,'gz',len(z)//1024,'K')
ids=sorted(used);print('rawis used',len(ids))
cols=['id','name','nickname','rank','tabaka','is_bukhari','is_muslim','has_ikhtilat','has_tadlis','riwaya_qty','birth_year_raw','death_year_raw','profession','nasab','iqama','death_place','rank_no']
R={}
for i in range(0,len(ids),900):
    q=','.join(map(str,ids[i:i+900]))
    for row in c.execute(f"select {','.join(cols)} from rawis where id in ({q})"):
        R[row[0]]=[x if x is not None else '' for x in row[1:]]
AQ=collections.defaultdict(list)
for i in range(0,len(ids),900):
    q=','.join(map(str,ids[i:i+900]))
    for rid,sh,dy,qawl in c.execute(f"select q.rawi_id,a.shuhra,a.death_year,q.qawl from aqwal q join alems a on a.id=q.alem_id where q.rawi_id in ({q}) order by a.death_year"):
        AQ[rid].append([sh,dy or 0,qawl])
z=gzip.compress(json.dumps({'v':1,'f':cols[1:],'r':R,'src':'hadith-kg «الجامع» (CC BY 4.0) · emadjumaah'},ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);open(D+'rawis.v1.json.gz','wb').write(z);print('rawis gz',len(z)//1024,'K',len(R))
NB=16;tot=0
for b in range(NB):
    o={str(k):v for k,v in AQ.items() if k%NB==b}
    z=gzip.compress(json.dumps(o,ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);open(D+f'aqwal.{b}.v1.json.gz','wb').write(z);tot+=len(z)
print('aqwal total gz',tot//1024,'K statements',sum(len(v) for v in AQ.values()))
idx=json.load(open(D+'index.v1.json'));idx['nar']={k:{'f':f'had/{k}.nar.v1.json.gz','z':v[3],'n':v[1]} for k,v in stats.items()};idx['aqn']=NB
json.dump(idx,open(D+'index.v1.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
