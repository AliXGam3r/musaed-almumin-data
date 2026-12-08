import sqlite3,json,gzip,collections,ast
c=sqlite3.connect('/home/claude/had/he/x/ar.sqlite');D='/home/claude/musaed-almumin-data/had/'
print(c.execute("select grade,count(*) from hadeeths group by 1 order by 2 desc").fetchall())
print(c.execute("select attribution,count(*) from hadeeths group by 1 order by 2 desc limit 12").fetchall())
print(c.execute("select version,current,count(*) from hadeeths group by 1,2").fetchall())
print(c.execute("select words_meanings from hadeeths where words_meanings not in ('None','[]','') limit 1").fetchall())
def L(g,a):
    g=(g or '').strip();a=a or ''
    if 'موضوع' in g:return 'm'
    if 'ضعيف' in g and ('صحيح' in g or 'حسن' in g):return 'x'
    if 'ضعيف جد' in g:return 'v'
    if 'ضعيف' in g:return 'd'
    if 'متفق عليه' in a:return 'a'
    if g.startswith('حسن') :return 'h'
    if 'صحيح' in g:return 's'
    return 'u'
def lst(s):
    if not s or s in ('None','[]'):return []
    try:v=json.loads(s)
    except Exception:
        try:v=ast.literal_eval(s)
        except Exception:return [s]
    return v if isinstance(v,list) else [v]
cats={i:[t,p] for i,t,n,p in c.execute("select id,title,num,parent_id from categories")}
hc=collections.defaultdict(list)
for ci,hi in c.execute("select category_id,hadeeth_id from category_hadeeth"):hc[hi].append(ci)
H=[];X={};ver=collections.Counter()
for i,t,h,e,hi,w,g,a,r,v in c.execute("select id,title,hadeeth,explanation,hints,words_meanings,grade,attribution,reference,version from hadeeths where current=1 or 1 order by tarteeb,id"):
    if not h:continue
    H.append([i,-1,h.strip(),[],L(g,a)]);ver[v]+=1
    wm=[]
    for x in lst(w):
        if isinstance(x,dict):wm.append([str(x.get('word','')),str(x.get('meaning',''))])
        else:wm.append([str(x),''])
    X[i]={'t':t or '','g':g or '','a':a or '','e':e or '','f':[str(x) for x in lst(hi)],'w':wm,'r':r or '','c':hc.get(i,[]),'v':v}
pack={'k':'he','n':'أحاديث مشروحة بالموضوع','a':'شرح وفوائد وتصنيف موضوعي','v':1,'sec':[],'G':[],'gs':[],'h':H,'x':X,'cat':cats}
z=gzip.compress(json.dumps(pack,ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);open(D+'he.v1.json.gz','wb').write(z)
idx=json.load(open(D+'index.v1.json'));idx['books']['he']={'n':pack['n'],'a':pack['a'],'c':len(H),'z':len(z),'f':'had/he.v1.json.gz'}
if 'he' not in idx['order']:idx['order'].insert(0,'he')
idx['hev']=dict(ver);json.dump(idx,open(D+'index.v1.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
print(len(H),'gz',len(z)//1024,'K',collections.Counter(x[4] for x in H),'versions',dict(ver),'roots',[(i,v[0]) for i,v in cats.items() if v[1]==0])
