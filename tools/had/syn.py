import json,gzip,re,collections,numpy as np,scipy.sparse as sp
from scipy.sparse.linalg import svds
D='/home/claude/musaed-almumin-data/had/'
def norm(s):
    s=re.sub('[ً-ْٰـ]','',s);s=re.sub('[أإآٱ]','ا',s).replace('ى','ي').replace('ة','ه').replace('ؤ','و').replace('ئ','ي')
    return re.sub(r'\s+',' ',re.sub('[^ء-ي0-9 ]',' ',s)).strip()
PRE=['وبال','فبال','وال','فال','بال','كال','ولل','فلل','لل','ال']
def stem(w):
    for p in PRE:
        if w.startswith(p) and len(w)-len(p)>=3:return w[len(p):]
    if len(w)>=5 and w[0] in 'وف':return stem(w[1:]) if w[1:3]=='ال' else w
    return w
docs=[]
for k in ['bukhari','muslim','abudawud','tirmidhi','nasai','ibnmajah','malik','nawawi']:
    for h in json.load(gzip.open(D+k+'.v1.json.gz'))['h']:docs.append([stem(w) for w in norm(h[2]).split()])
cnt=collections.Counter(w for d in docs for w in d);df=collections.Counter(w for d in docs for w in set(d))
N=len(docs);vocab=[w for w,c in cnt.items() if c>=8 and len(w)>=3 and df[w]<N*0.12]
ix={w:i for i,w in enumerate(vocab)};V=len(vocab);print('docs',N,'vocab',V)
rows=[];cols=[];W=5
for d in docs:
    ids=[ix.get(w,-1) for w in d]
    for i,a in enumerate(ids):
        if a<0:continue
        for j in range(max(0,i-W),min(len(ids),i+W+1)):
            b=ids[j]
            if b>=0 and j!=i:rows.append(a);cols.append(b)
C=sp.coo_matrix((np.ones(len(rows),dtype=np.float32),(rows,cols)),shape=(V,V)).tocsr()
tot=C.sum();rs=np.asarray(C.sum(1)).ravel();cs=np.asarray(C.sum(0)).ravel()**0.75;cs=cs/cs.sum()
C=C.tocoo();pmi=np.log((C.data/tot)/((rs[C.row]/tot)*cs[C.col]));pmi[pmi<0]=0
M=sp.coo_matrix((pmi,(C.row,C.col)),shape=(V,V)).tocsr()
U,S,_=svds(M,k=150);E=U*np.sqrt(S);E/=np.linalg.norm(E,axis=1,keepdims=True)+1e-9
out={}
for a in range(0,V,2000):
    sim=E[a:a+2000]@E.T
    for r in range(sim.shape[0]):
        i=a+r;s=sim[r];s[i]=-1;top=np.argpartition(-s,10)[:10];top=top[np.argsort(-s[top])]
        nb=[[vocab[j],int(round(float(s[j])*100))] for j in top if s[j]>=0.42 and vocab[j] not in vocab[i] and vocab[i] not in vocab[j]][:7]
        if nb:out[vocab[i]]=nb
z=gzip.compress(json.dumps({'v':1,'pre':PRE,'s':out},ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);open(D+'syn.v1.json.gz','wb').write(z)
print('words with nbrs',len(out),'gz',len(z)//1024,'K')
for w in ['طعام','صلاه','صدقه','غضب','جار','صيام','والد','تجاره','خمر','مريض','وضوء','زكاه','يتيم','كذب','نكاح']:print(w,cnt.get(w),out.get(w))
