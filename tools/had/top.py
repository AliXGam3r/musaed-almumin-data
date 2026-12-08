import sqlite3,json,gzip,collections,os
c=sqlite3.connect('file:/home/claude/big/kg/hadith-kg.db?mode=ro',uri=True);D='/home/claude/musaed-almumin-data/had/'
os.makedirs(D+'grp',exist_ok=True)
CORE={1:'bukhari',2:'muslim',3:'tirmidhi',4:'abudawud',5:'nasai',6:'ibnmajah',8:'malik'}
bk={r[0]:r[1] for r in c.execute("select id,name from books where tasnif_no<=7")}
occ=collections.defaultdict(list);per=collections.defaultdict(dict)
for bid,no,gid in c.execute("select book_id,no_inbook,group_id from hadiths where group_id is not null order by book_id,no_inbook"):
    if bid not in bk:continue
    occ[gid].append([bid,no])
    if bid not in CORE:per[bid][no]=gid
G={}
for gid,nass,ml,mn in c.execute("select g.id,t.nass,t.matn,t.matn_no from meaning_groups g join tarafs t on t.id=g.taraf_id"):
    if gid in occ:G[gid]=[nass,{0:'s',1:'h',2:'d',3:'v',4:'v',5:'m'}.get(mn,'u'),occ[gid]]
NB=64;tz=0
for b in range(NB):
    z=gzip.compress(json.dumps({str(k):v for k,v in G.items() if k%NB==b},ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);open(D+f'grp/g{b}.v1.json.gz','wb').write(z);tz+=len(z)
print('groups',len(G),'occ',sum(len(v[2]) for v in G.values()),'gz K',tz//1024)
pz=0
for bid,m in per.items():
    z=gzip.compress(json.dumps(m,separators=(',',':')).encode(),9,mtime=0);open(D+f'lib/kg{bid}.g.v1.json.gz','wb').write(z);pz+=len(z)
print('per-book maps gz K',pz//1024)
# شجرة الموضوعات: [name,parent,group]
T={}
for i,n,p,g in c.execute("select id,name,parent_id,group_id from topics"):T[i]=[n,p or 0,g if g in G else 0]
# احذف الأوراق التي لا تقود لشيء عندنا، ثم الفروع الفارغة
kids=collections.defaultdict(list)
for i,v in T.items():kids[v[1]].append(i)
keep=set()
def walk(i):
    ok=bool(T[i][2])
    for k in kids.get(i,[]):
        if walk(k):ok=True
    if ok:keep.add(i)
    return ok
import sys;sys.setrecursionlimit(10000)
for r in kids[0]:walk(r)
T2={i:T[i] for i in keep}
z=gzip.compress(json.dumps({'v':1,'t':T2,'bk':{**{str(k):v for k,v in bk.items()}},'core':CORE},ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);open(D+'topics.v1.json.gz','wb').write(z)
print('topics kept',len(T2),'of',len(T),'gz K',len(z)//1024,'roots',[T[r][0] for r in kids[0]][:30])
idx=json.load(open(D+'index.v1.json'));idx['top']={'f':'had/topics.v1.json.gz','z':len(z),'n':len(T2),'gn':NB,'g':'had/grp/g{b}.v1.json.gz'}
json.dump(idx,open(D+'index.v1.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
