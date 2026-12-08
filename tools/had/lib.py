import sqlite3,json,gzip,collections,os
c=sqlite3.connect('file:/home/claude/big/kg/hadith-kg.db?mode=ro',uri=True);D='/home/claude/musaed-almumin-data/had/'
os.makedirs(D+'lib',exist_ok=True)
LV={0:'s',1:'h',2:'d',3:'v',4:'v',5:'m'};TY={'قدسي':'q','مرفوع':'m','موقوف':'w','مقطوع':'t'}
SKIP={1,2,3,4,5,6,8}
books=c.execute("select id,name,author_name,author_death_year,tasnif_no,tasnif,hadith_qty from books where tasnif_no<=7 order by tasnif_no,hadith_qty desc").fetchall()
used=set();lib=collections.OrderedDict();meta={};tot=0;totz=0
# السلاسل: أول إسناد لكل حديث
for bid,name,auth,dy,tn,ts,qty in books:
    if bid in SKIP:continue
    first={}
    for hid,sid in c.execute("select s.hadith_id,min(s.id) from sanads s join hadiths h on h.id=s.hadith_id where h.book_id=? group by s.hadith_id",(bid,)):first[hid]=sid
    chains=collections.defaultdict(list)
    sids=list(first.values())
    for i in range(0,len(sids),900):
        q=','.join(map(str,sids[i:i+900]))
        for sid,pos,rid in c.execute(f"select sanad_id,pos,rawi_id from sanad_rawis where sanad_id in ({q}) and pos>0 order by sanad_id,pos"):chains[sid].append(rid)
    H=[];lv=collections.Counter()
    for hid,no,ty,mn,ml,nass,ms in c.execute("select id,no_inbook,type,matn_no,matn,nass,matn_start from hadiths where book_id=? order by no_inbook,id",(bid,)):
        if not nass or not nass.strip():continue
        L=LV.get(mn,'u');ch=chains.get(first.get(hid),[]);used.update(ch);lv[L]+=1
        H.append([no,-1,nass,[],L,TY.get(ty,''),ch,ms if isinstance(ms,int) and 0<ms<len(nass) else 0,ml if mn not in (6,7) else ''])
    if not H:continue
    k='kg%d'%bid
    pack={'k':k,'n':name.strip(),'a':auth.strip()+(f' (ت {dy}هـ)' if dy else ''),'v':1,'sec':[],'G':[],'gs':[],'h':H,'lib':1}
    z=gzip.compress(json.dumps(pack,ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);open(D+f'lib/{k}.v1.json.gz','wb').write(z)
    meta[k]={'n':pack['n'],'a':pack['a'],'c':len(H),'z':len(z),'f':f'had/lib/{k}.v1.json.gz','lv':dict(lv)};lib.setdefault(ts,[]).append(k);tot+=len(H);totz+=len(z)
print('books',len(meta),'hadith',tot,'gz MB',round(totz/1048576,1))
# الرواة (القديم + الجديد)
old=json.load(gzip.open(D+'rawis.v1.json.gz'))
ids=sorted(used|set(int(x) for x in old['r']))
cols=['id','name','nickname','rank','tabaka','is_bukhari','is_muslim','has_ikhtilat','has_tadlis','riwaya_qty','birth_year_raw','death_year_raw','profession','nasab','iqama','death_place','rank_no']
R={}
for i in range(0,len(ids),900):
    q=','.join(map(str,ids[i:i+900]))
    for row in c.execute(f"select {','.join(cols)} from rawis where id in ({q})"):R[row[0]]=[x if x is not None else '' for x in row[1:]]
z=gzip.compress(json.dumps({'v':2,'f':cols[1:],'r':R},ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);open(D+'rawis.v2.json.gz','wb').write(z);print('rawis',len(R),'gz K',len(z)//1024)
AQ=collections.defaultdict(list)
for i in range(0,len(ids),900):
    q=','.join(map(str,ids[i:i+900]))
    for rid,sh,dy,qawl in c.execute(f"select q.rawi_id,a.shuhra,a.death_year,q.qawl from aqwal q join alems a on a.id=q.alem_id where q.rawi_id in ({q}) order by a.death_year"):AQ[rid].append([sh,dy or 0,qawl])
NB=48;t=0
for b in range(NB):
    z=gzip.compress(json.dumps({str(k):v for k,v in AQ.items() if k%NB==b},ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);open(D+f'aqwal.{b}.v2.json.gz','wb').write(z);t+=len(z)
print('aqwal',sum(len(v) for v in AQ.values()),'gz K',t//1024)
idx=json.load(open(D+'index.v1.json'));idx['books'].update(meta);idx['lib']=[{'g':g,'b':b} for g,b in lib.items()];idx['rw']='had/rawis.v2.json.gz';idx['aq']='had/aqwal.{b}.v2.json.gz';idx['aqn']=NB
json.dump(idx,open(D+'index.v1.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
print([(x['g'],len(x['b'])) for x in idx['lib']])
