# حِزم قسم الأحاديث للتنزيل والعمل بلا إنترنت. تُبنى من had/v2 كما هي (لا تغيير في النصوص)، بضغط zstd لكتل متصلة.
# الصيغة MPK1:  'MPK1' + u32le(طول الفهرس) + فهرس(JSON مضغوط zstd) + كتل zstd متتالية.
# الفهرس: {"v":N,"name":..,"blocks":[[offset,clen,rawlen],…],"files":{"مسار":[كتلة,إزاحة,طول],…}}  (الإزاحات نسبةً لبداية منطقة الكتل)
# الحِزم: core (الكتب التسعة + الموسوعة + الفهارس والرواة)، lib (133 كتاباً مسنداً + فهارسها)، sharh (الشروح).
import json,gzip,os,sys,glob,hashlib,struct,collections,zstandard as zstd
D=sys.argv[1] if len(sys.argv)>1 else 'had/';V=D+'v2/';O=sys.argv[2] if len(sys.argv)>2 else 'hadp/';PV=3
os.makedirs(O,exist_ok=True)
I=json.load(gzip.open(V+'idx.json.gz'));MAIN=I['order'];LIB=[k for g in I['lib'] for k in g['b']]
NMAIN=sum(I['books'][k]['c'] for k in MAIN)          # معرّفات الكتب الأساسية أولاً: 0..NMAIN-1
assert all(I['books'][k]['base']<NMAIN for k in MAIN) and all(I['books'][k]['base']>=NMAIN for k in LIB)
rd=lambda p:gzip.decompress(open(p,'rb').read())
J=lambda o:json.dumps(o,ensure_ascii=False,separators=(',',':')).encode('utf8')
def split_post(path):
    # قوائم الورود (فروق متتالية) تُقسم: الأساسية (< NMAIN) ثم المكتبة، وكل قسم يبدأ فروقه من جديد
    B=json.loads(rd(path));a={};b={}
    for w,dl in B.items():
        x=0;m=[];l=[];pm=0;pl=0
        for d in dl:
            x+=d
            if x<NMAIN:m.append(x-pm);pm=x
            else:l.append(x-pl);pl=x
        if m:a[w]=m
        if l:b[w]=l
    return J(a),J(b)
class Pack:
    def __init__(s,name,bs=1<<20):s.name=name;s.bs=bs;s.files={};s.blocks=[];s.cur=[];s.cl=0;s.body=[];s.off=0;s.c=zstd.ZstdCompressor(level=19);s.raw=0
    def add(s,path,data):
        s.files[path]=[len(s.blocks),s.cl,len(data)];s.cur.append(data);s.cl+=len(data);s.raw+=len(data)
        if s.cl>=s.bs:s.flush()
    def flush(s):
        if not s.cur:return
        z=s.c.compress(b''.join(s.cur));s.blocks.append([s.off,len(z),s.cl]);s.body.append(z);s.off+=len(z);s.cur=[];s.cl=0
    def write(s):
        s.flush();idx=zstd.ZstdCompressor(level=19).compress(J({'v':PV,'name':s.name,'blocks':s.blocks,'files':s.files}))
        fn=f'{O}{s.name}.v{PV}.mpk';h=hashlib.sha256()
        with open(fn,'wb') as f:
            for part in [b'MPK1',struct.pack('<I',len(idx)),idx]+s.body:f.write(part);h.update(part)
        return {'id':s.name,'file':os.path.basename(fn),'bytes':os.path.getsize(fn),'raw':s.raw,'files':len(s.files),'sha256':h.hexdigest(),'v':PV}
core=Pack('core');lib=Pack('lib');sharh=Pack('sharh')
num=lambda p:int(os.path.basename(p).split('.')[0])
# 1) ملفات عامة
for f in ['idx.json.gz','meta.json.gz','hc.json.gz','rn.json.gz','sh.json.gz','shx.json.gz','alb.v1.json.gz']:
    if os.path.exists(V+f):core.add(f,rd(V+f))
# 2) المحتوى: نرتّب الملفات المتجاورة في الكتلة نفسها (كتاب واحد متتابع) ليقل حجمها وتسرع القراءة المتتابعة
for k in MAIN:
    for p in sorted(glob.glob(f'{V}c/{k}/*.gz'),key=num):core.add(f'c/{k}/{os.path.basename(p)}',rd(p))
for k in LIB:
    for p in sorted(glob.glob(f'{V}c/{k}/*.gz'),key=num):lib.add(f'c/{k}/{os.path.basename(p)}',rd(p))
# 3) فهارس الكلمات والعبارات: تُقسم بين الأساسي والمكتبة
for pk in (core,lib):pk.flush();pk.bs=256<<10      # الفهارس تُقرأ عشوائياً: كتل أصغر لتُفك بسرعة
for sub in ('s','b'):
    for p in sorted(glob.glob(f'{V}{sub}/*.gz'),key=num):
        a,b=split_post(p);n=os.path.basename(p);core.add(f'{sub}/{n}',a);lib.add(f'{sub}L/{n}',b)
# 4) فهرس الموضوعات: كلمة -> معرّفات فقط، والأسماء في جدول واحد (كانت الأسماء مكررة في كل قائمة)
TN={}
for p in sorted(glob.glob(f'{V}tq/*.gz'),key=num):
    B=json.loads(rd(p));o={}
    for w,L in B.items():
        o[w]=[x[0] for x in L]
        for x in L:TN[x[0]]=[x[1],x[2]]
    core.add(f'tq/{os.path.basename(p)}',J(o))
core.add('tn.json.gz',J(TN))
for sub in ('tp','tk','g','r','rd'):
    for p in sorted(glob.glob(f'{V}{sub}/*.gz'),key=num):core.add(f'{sub}/{os.path.basename(p)}',rd(p))
# 5) الشروح
for f in sorted(glob.glob(D+'sharh.*.json.gz')):sharh.add('^'+os.path.basename(f),rd(f))
for d in sorted(os.listdir(V+'x')):
    for p in sorted(glob.glob(f'{V}x/{d}/*.gz'),key=num):sharh.add(f'x/{d}/{os.path.basename(p)}',rd(p))
man={'v':PV,'nmain':NMAIN,'n':I['n'],'packs':[p.write() for p in (core,lib,sharh)]}
# حِزم أخرى منشورة (مثل sem: البحث الذكي) تُبنى بأدواتها: نبقي وصفها في الفهرس
try:
    import urllib.request
    live=json.load(urllib.request.urlopen(urllib.request.Request('https://musaed-audio.fra1.digitaloceanspaces.com/d/hadp/manifest.json',headers={'User-Agent':'musaed'}),timeout=40))
    keep=[p for p in live.get('packs',[]) if p['id'] not in ('core','lib','sharh')]
    if keep:man['packs'][1:1]=keep;print('kept from live manifest:',[p['id'] for p in keep])
except Exception as e:print('live manifest not merged:',repr(e)[:120])
open(O+'manifest.json','w').write(json.dumps(man,ensure_ascii=False))
for p in man['packs']:print(p['id'],'files',p['files'],'raw %.1fMB'%(p['raw']/1e6),'pack %.2fMB'%(p['bytes']/1e6),p['sha256'][:12])
