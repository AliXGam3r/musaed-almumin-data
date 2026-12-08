import json,gzip,re,collections,glob,os
O='/home/claude/musaed-almumin-data/had/v2/'
def nrm(s):
    s=re.sub('[ً-ْٰـ]','',s);s=re.sub('[أإآٱ]','ا',s).replace('ى','ي').replace('ة','ه');return re.sub('[^ء-ي ]',' ',s)
def tk(s):return set(w for w in nrm(s).split() if len(w)>3)
idx=json.load(gzip.open(O+'idx.json.gz'));CH=idx['ch']
docs=[]
for k in ['bukhari','muslim','abudawud','tirmidhi','nasai','ibnmajah','malik']:
    B=idx['books'][k]
    for i in range((B['c']+CH-1)//CH):
        for j,r in enumerate(json.load(gzip.open(O+f'c/{k}/{i}.json.gz'))):docs.append((B['base']+i*CH+j,tk(r[2]),r[10]))
inv=collections.defaultdict(list)
for n,(d,t,g) in enumerate(docs):
    for w in t:inv[w].append(n)
df={w:len(v) for w,v in inv.items()}
B=idx['books']['he'];shg={};shd={};hit=0
for i in range((B['c']+CH-1)//CH):
    for j,r in enumerate(json.load(gzip.open(O+f'c/he/{i}.json.gz'))):
        li=i*CH+j;t=tk(r[2])
        if len(t)<5:continue
        cand=collections.Counter()
        for w in sorted(t,key=lambda w:df.get(w,1e9))[:10]:
            for n in inv.get(w,[])[:300]:cand[n]+=1
        ok=False
        for n,_ in cand.most_common(15):
            ov=len(t&docs[n][1])/len(t)
            if ov>=0.7:
                ok=True;shd[docs[n][0]]=li
                if docs[n][2]:shg.setdefault(docs[n][2],li)
        hit+=ok
z=gzip.compress(json.dumps({'g':shg,'d':shd},separators=(',',':')).encode(),9,mtime=0);open(O+'sh.json.gz','wb').write(z)
# كم حديثاً صار له شرح؟
cov=0
for f in glob.glob(O+'g/*.json.gz'):
    for g,v in json.load(gzip.open(f)).items():
        if int(g) in shg:cov+=len(v[2])
print('he matched',hit,'of',B['c'],'groups',len(shg),'direct docs',len(shd),'docs covered via groups',cov,'gz K',len(z)//1024)
