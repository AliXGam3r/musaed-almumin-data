# «البحث الذكي» المحلي في الأحاديث — نموذجنا الخاص، صغير ويعمل على الجوال بلا إنترنت.
# الفكرة: نموذج لغوي كبير (المعلّم) يحوّل كل حديث إلى متّجه معنى مرة واحدة هنا، ثم ندرّب جدول كلمات صغيراً (الطالب)
# يحوّل سؤال المستخدم إلى متّجه في الفضاء نفسه بجمع متجهات كلماته. على الجوال: جمع + ضرب نقطي فقط (لا شبكة عصبية).
# train.py <workdir/>   (بعد corpus.py و qgen.py)   المتغيرات: SEM_MODEL, SEM_DIM (128), SEM_VOCAB (30000), SEM_EPOCHS (20), SEM_OUT, SEM_V, SEM_LIMIT (للتجربة)
# النموذج المنشور v3 (tools/sem/model/v3): 30 ألف كلمة × 128، 20 دورة. القياس على أسئلة لم يرها: الإصابة ضمن أول 10 = 0.334 (البحث اللفظي وحده 0.154)، والموضوعات 0.945.
import json,sys,os,re,math,random,hashlib,struct,collections,time,numpy as np,torch
W=sys.argv[1] if len(sys.argv)>1 else 'semw/';MODEL=os.environ.get('SEM_MODEL','intfloat/multilingual-e5-small');D=int(os.environ.get('SEM_DIM','128'))
LIMIT=int(os.environ.get('SEM_LIMIT','0'));EPOCHS=int(os.environ.get('SEM_EPOCHS','20'));VMAX=int(os.environ.get('SEM_VOCAB','30000'))
random.seed(11);np.random.seed(11);torch.manual_seed(11);torch.set_num_threads(int(os.environ.get('SEM_THREADS') or os.cpu_count() or 2))
OUTD=os.environ.get('SEM_OUT','out');T0=time.time();log=lambda *a:print('[%5.0fs]'%(time.time()-T0),*a,flush=True)
# ---- التطبيع والتجذيع: مطابقان تماماً لما في التطبيق (had.js) ----
_tsh=re.compile('[\u064b-\u0652\u0670\u0640]');_non=re.compile('[^\u0621-\u064a0-9 ]')
def norm(s):
    s=_tsh.sub('',s);s=re.sub('[أإآٱ]','ا',s).replace('ى','ي').replace('ة','ه').replace('ؤ','و').replace('ئ','ي')
    return re.sub(r'\s+',' ',_non.sub(' ',s)).strip()
PRE=['وبال','فبال','وال','فال','بال','كال','ولل','فلل','لل','ال']
def stem(w):
    for p in PRE:
        if w.startswith(p) and len(w)-len(p)>=3:return w[len(p):]
    return w
toks=lambda s:[stem(w) for w in norm(s).split() if len(w)>1]
FUNC=set('من في علي الي عن ما لا ان او هل كيف ماذا متي اين لماذا هو هي ذلك هذا هذه التي الذي مع كل قد ثم لم لن اذا حتي بعد قبل عند كان يكون انا انت نحن هم ايش وش شو اللي لما عشان علشان ليه ليش كم اي يا به له فيه منه عليه هناك ايضا فقط يعني لو لكن بل اما لي لك لنا هنا ذي دي ده هاذا ايه لازم ممكن يجوز حكم'.split())-{'حكم','يجوز'}
SUF=['هما','كما','كم','هم','هن','نا','ها','ون','ين','ات','ان','ته','تي','ه','ي','ك','ا','ت'];PR1=['و','ف','ب','ل','ك','ي','ت','ن','ا']
def back(w,wid):
    # كلمة ليست في الجدول: نجرّب حذف لاحقة ثم سابقة بحرف ثم كليهما
    if w in wid:return w
    for sx in SUF:
        if w.endswith(sx) and len(w)-len(sx)>=3 and w[:-len(sx)] in wid:return w[:-len(sx)]
    for px in PR1:
        if w.startswith(px) and len(w)>=4:
            r=w[1:]
            if r in wid:return r
            for sx in SUF:
                if r.endswith(sx) and len(r)-len(sx)>=3 and r[:-len(sx)] in wid:return r[:-len(sx)]
    return None
def qtoks(s,wid):
    t=[w for w in toks(s)];u=[w for w in t if w not in FUNC] or t;o=[]
    for w in u:
        b=back(w,wid)
        if b is not None and b not in o:o.append(b)
    return o
# ---- المادة ----
docs=open(W+'docs.txt',encoding='utf8').read().split('\n');N=len(docs)
P=[json.loads(l) for l in open(W+'phr.jsonl',encoding='utf8')]
NQ=0
if os.path.exists(W+'qgen.jsonl'):
    gid=json.load(open(W+'gid.json'));GD={}
    for d,g in enumerate(gid):GD.setdefault('g%d'%g if g else 'd%d'%d,[]).append(d)
    # (v4) مجموعتا العبارات؛ ومن كل حديث غير محجوز تُحجز عبارة واحدة من المجموعة الأولى للقياس «حديث معروف بصياغة جديدة» (h=4)
    QF=['qgen.jsonl']+(['qgen2.jsonl'] if os.path.exists(W+'qgen2.jsonl') and os.environ.get('SEM_Q2','1')=='1' else [])
    for si,fn in enumerate(QF):
        for l in open(W+fn,encoding='utf8'):
            x=json.loads(l);ds=GD.get(x['u'])
            if not ds:continue
            if len(ds)>60:ds=random.sample(ds,60)
            hx=int(hashlib.md5(x['u'].encode()).hexdigest(),16);held=3 if hx%15==0 else 0
            for qi,q in enumerate(x['q']):
                q=re.sub(r'\s+',' ',q).strip()
                if len(q)>=4:P.append({'t':q[:200],'d':sorted(ds),'k':'Q','h':held or (4 if si==0 and qi==(hx//15)%len(x['q']) else 0)});NQ+=1
FINAL=os.environ.get('SEM_FINAL')=='1'
if FINAL:      # النموذج المنشور: يتدرّب على كل شيء بلا حجز
    for x in P:x['h']=0
if LIMIT:
    keep=set(range(0,N,max(1,N//LIMIT)));P=[dict(x,d=[d for d in x['d'] if d in keep]) for x in P];P=[x for x in P if x['d']]
    ids=sorted(keep);remap={d:i for i,d in enumerate(ids)};docs=[docs[d] for d in ids];N=len(docs)
    for x in P:x['d']=[remap[d] for d in x['d']]
    P=P[:LIMIT*6]
log('docs',N,'phrases',len(P),'generated Q',NQ,'model',MODEL,'D',D)
# ---- المعلّم ----
def encode(texts,prefix,maxlen,bs,tag):
    fn=f'{W}emb_{tag}_{hashlib.md5((MODEL+prefix+str(maxlen)+str(len(texts))+texts[0]+texts[-1]).encode()).hexdigest()[:10]}.npy'
    if os.path.exists(fn):log('cached',tag);return np.load(fn).astype(np.float32)
    from transformers import AutoTokenizer,AutoModel
    tok=AutoTokenizer.from_pretrained(MODEL);mod=AutoModel.from_pretrained(MODEL,use_safetensors=True);mod.eval()
    order=sorted(range(len(texts)),key=lambda i:len(texts[i]));out=np.zeros((len(texts),mod.config.hidden_size),dtype=np.float32);t1=time.time()
    with torch.inference_mode():
        for b in range(0,len(order),bs):
            idx=order[b:b+bs];enc=tok([prefix+texts[i] for i in idx],padding=True,truncation=True,max_length=maxlen,return_tensors='pt')
            h=mod(**enc).last_hidden_state;m=enc['attention_mask'].unsqueeze(-1).to(h.dtype);v=(h*m).sum(1)/m.sum(1).clamp(min=1e-6)
            out[idx]=torch.nn.functional.normalize(v,dim=-1).numpy()
            if (b//bs)%50==0:log(tag,b,'/',len(order),'%.1f/s'%((b+bs)/(time.time()-t1+1e-6)))
    np.save(fn,out.astype(np.float16));return out
QP,DP=('query: ','passage: ') if 'e5' in MODEL else ('','')
Ed=encode(docs,DP,256,32,'docs')
PO=[x for x in P if x['k']!='Q'];PQ=[x for x in P if x['k']=='Q'];P=PO+PQ
Eq=encode([x['t'] for x in PO],QP,48,128,'phr')
if PQ:Eq=np.concatenate([Eq,(encode([x['t'] for x in PQ],QP,48,128,'phrq') if float(os.environ.get('SEM_DISTILL','0')) else np.zeros((len(PQ),Eq.shape[1]),np.float32))],0)   # (v4) متجهات المعلّم للعبارات المولَّدة لا تلزم إلا مع SEM_DISTILL
# ---- المفردات ----
cnt=collections.Counter();cq=collections.Counter()
for x in P:
    t=toks(x['t']);x['w']=t
    if x['k']!='X':cq.update(set(t))
    cnt.update(set(t))
for d in docs:cnt.update(set(toks(d)))
vocab=[w for w,c in cnt.most_common() if (c>=2 or cq[w]>=1) and w not in FUNC][:VMAX];V=len(vocab);wid={w:i for i,w in enumerate(vocab)}
for x in P:x['w']=qtoks(x['t'],wid)
log('vocab',V,'(of',len(cnt),')')
Ew=encode(vocab,QP,8,256,'vocab')
# ---- الإسقاط إلى D أبعاد (PCA على متجهات الأحاديث) ----
mu=Ed.mean(0);C=np.cov((Ed-mu).T);ev,U=np.linalg.eigh(C);U=U[:,np.argsort(-ev)[:D]].astype(np.float32)
proj=lambda X:(X-mu)@U
l2=lambda X:X/np.maximum(1e-9,np.linalg.norm(X,axis=1,keepdims=True))
Dd=l2(proj(Ed)).astype(np.float32);Dq=l2(proj(Eq)).astype(np.float32);W0=proj(Ew).astype(np.float32)
log('pca var kept %.3f'%(np.sort(ev)[::-1][:D].sum()/ev.sum()))
# ---- تدريب الطالب (v3): برجان من «جمع متجهات الكلمات»؛ متجه الحديث = كلمات متنه (جدول مُتعلَّم) ممزوجاً بمتجه المعلّم ----
DdT=Dd.copy();tT=torch.from_numpy(DdT)
dtok=[];df=collections.Counter()
for d in docs:
    o=[]
    for w in toks(d):
        if w in FUNC:continue
        b_=w if w in wid else back(w,wid)
        if b_ is not None:o.append(wid[b_])
    o=list(dict.fromkeys(o))[:int(os.environ.get('SEM_DOCTOK','160'))] or [0];dtok.append(np.array(o,dtype=np.int64));df.update(o)
idf=np.array([math.log(1+N/(1+df.get(i,0))) for i in range(V)],dtype=np.float32);idf/=idf.mean()
log('doc tokens avg %.1f'%(sum(len(x) for x in dtok)/N))
TR=[i for i,x in enumerate(P) if not x['h'] and any(w in wid for w in x['w'])]
# (v4) وحدة كل حديث (مجموعة الروايات المتطابقة) — لمتجه «تصحيح» مُتعلَّم لكل وحدة وللسلبيات الصعبة
_um={};uidl=[_um.setdefault('g%d'%g if g else 'd%d'%d,len(_um)) for d,g in enumerate(gid)];NU=len(_um);tU=torch.tensor(uidl)
RESW=os.environ.get('SEM_RES','1')=='1';RDROP=float(os.environ.get('SEM_RDROP','0.3'));RL2=float(os.environ.get('SEM_RL2','0.02'))
HNON=os.environ.get('SEM_HN','1')=='1';HNS=int(os.environ.get('SEM_HN_START','8'));HNE=int(os.environ.get('SEM_HN_EVERY','4'));HN={}
res=torch.nn.Embedding(NU,D,sparse=True)
with torch.no_grad():res.weight.zero_()
U0=W0/np.maximum(1e-6,np.linalg.norm(W0,axis=1,keepdims=True))*idf[:,None]
emb=torch.nn.EmbeddingBag(V,D,mode='sum',sparse=True);embD=torch.nn.EmbeddingBag(V,D,mode='sum',sparse=True)
with torch.no_grad():emb.weight.copy_(torch.from_numpy(U0));embD.weight.copy_(torch.from_numpy(U0))
mix=torch.nn.Parameter(torch.tensor(float(os.environ.get('SEM_MIX0','0.0'))))
LR=float(os.environ.get('SEM_LR','0.004'))
opt=torch.optim.SparseAdam(list(emb.parameters())+list(embD.parameters())+list(res.parameters()),lr=LR);opt2=torch.optim.Adam([mix],lr=0.02)
tQ=torch.from_numpy(Dq);TAU=float(os.environ.get('SEM_TAU','0.05'));BS=int(os.environ.get('SEM_BS','512'));DISTILL=float(os.environ.get('SEM_DISTILL','0'))
def batch(idx,train):
    ids=[];off=[]
    for i in idx:
        w=[wid[t] for t in P[i]['w'] if t in wid]
        if train and len(w)>3:w=[t for t in w if random.random()>0.12] or w
        off.append(len(ids));ids+=w or [0]
    return torch.tensor(ids),torch.tensor(off)
def qvec(idx,train=False):
    ids,off=batch(idx,train);return torch.nn.functional.normalize(emb(ids,off),dim=-1)
def dvec(ds,train=False):
    arrs=[dtok[d] for d in ds]
    if train:arrs=[a[np.random.rand(len(a))>0.1] if len(a)>6 else a for a in arrs];arrs=[a if len(a) else dtok[d] for a,d in zip(arrs,ds)]
    off=np.zeros(len(arrs),dtype=np.int64);off[1:]=np.cumsum([len(a) for a in arrs])[:-1]
    bag=torch.nn.functional.normalize(embD(torch.from_numpy(np.concatenate(arrs)),torch.from_numpy(off)),dim=-1)
    a=torch.sigmoid(mix);v=a*bag+(1-a)*tT[torch.as_tensor(ds)]
    if RESW:
        r=res(tU[torch.as_tensor(ds)])
        if train:r=r*(torch.rand(len(ds),1)>RDROP).float()
        v=v+r
    return torch.nn.functional.normalize(v,dim=-1)
def mine():     # سلبيات صعبة: لكل عبارة تدريب أحاديث يرتّبها النموذج عالياً وليست من وحدتها (المراتب 5–40 لتفادي ما هو صحيح فعلاً)
    with torch.no_grad():
        Dall=torch.cat([dvec(list(range(i,min(N,i+4000)))) for i in range(0,N,4000)],0)
        for b in range(0,len(TR),2000):
            idx=TR[b:b+2000];top=torch.topk(qvec(idx)@Dall.T,45,dim=1).indices.numpy()
            for i,row in zip(idx,top):
                pu=set(uidl[d] for d in P[i]['d']);HN[i]=[int(d) for d in row[4:] if uidl[int(d)] not in pu][:36]
for ep in range(EPOCHS):
    if HNON and ep>=HNS and (ep-HNS)%HNE==0:mine();log('mined hard negatives',len(HN))
    random.shuffle(TR);tot=0;nb=0
    for b in range(0,len(TR)-BS+1,BS):
        idx=TR[b:b+BS];q=qvec(idx,True);posl=[random.choice(P[i]['d']) for i in idx];pos=torch.tensor(posl);dv=dvec(posl,True)
        pu=tU[pos];logits=q@dv.T/TAU;same=(pu.unsqueeze(0)==pu.unsqueeze(1))&~torch.eye(len(idx),dtype=torch.bool);logits=logits.masked_fill(same,-1e4)
        tgt=torch.arange(len(idx))
        if HN:
            hl=[random.choice(HN[i]) if HN.get(i) else posl[(k+1)%len(posl)] for k,i in enumerate(idx)];hv=dvec(hl,True);lh=(q@hv.T/TAU).masked_fill(pu.unsqueeze(1)==tU[torch.tensor(hl)].unsqueeze(0),-1e4)
            l1=torch.nn.functional.cross_entropy(torch.cat([logits,lh],1),tgt)
        else:l1=torch.nn.functional.cross_entropy(logits,tgt)
        loss=0.5*(l1+torch.nn.functional.cross_entropy(logits.T,tgt))
        if RESW:loss=loss+RL2*(res(pu)**2).sum(-1).mean()
        if DISTILL:loss=loss+DISTILL*(1-(q*tQ[idx]).sum(-1)).mean()
        opt.zero_grad();opt2.zero_grad();loss.backward();opt.step();opt2.step();tot+=loss.item();nb+=1
    log('epoch',ep,'loss %.4f'%(tot/max(1,nb)),'mix %.3f'%float(torch.sigmoid(mix)))
with torch.no_grad():Dd=np.concatenate([dvec(list(range(i,min(N,i+2000)))).numpy() for i in range(0,N,2000)],0).astype(np.float32)
# ---- القياس على ما لم يره التدريب: (١) أسماء موضوعات، (٢) جمل شرح وفوائد بصياغة معاصرة لأحاديث حُجز شرحها ----
def rank_metrics(S,TE):
    h10=r50=mrr=0;top1=[]
    for j,i in enumerate(TE):
        rel=set(P[i]['d']);o=np.argsort(-S[j])[:50];top1.append(float(S[j][o[0]]))
        h10+=any(d in rel for d in o[:10]);r50+=len(rel&set(o.tolist()))/len(rel)
        rk=next((k for k,d in enumerate(o) if d in rel),None);mrr+=1/(rk+1) if rk is not None else 0
    n=max(1,len(TE));return {'hit@10':round(h10/n,3),'recall@50':round(r50/n,3),'mrr@50':round(mrr/n,3)},top1
REP={'model':MODEL,'D':D,'docs':N,'vocab':V,'phrases':len(P)}
from sklearn.feature_extraction.text import TfidfVectorizer
LEX=os.environ.get('SEM_LEX')=='1';TOP1=[]
if LEX:tf=TfidfVectorizer(analyzer=toks,sublinear_tf=True);Xd=tf.fit_transform(docs)
for name,hv in (('topics',1),('paraphrase',2),('questions',3),('qheld',4)):
    TE=[i for i,x in enumerate(P) if x['h']==hv]
    if not TE:continue
    if len(TE)>2500:TE=random.sample(TE,2500)
    with torch.no_grad():Qs=qvec(TE).numpy()
    Ss=Qs@Dd.T;R={'n':len(TE)};R['student'],top1=rank_metrics(Ss,TE);TOP1+=top1;R['teacher'],_=rank_metrics(Dq[TE]@DdT.T,TE)
    if LEX:      # المقارنة بالبحث اللفظي تحتاج ذاكرة كبيرة: عند الطلب فقط (SEM_LEX=1)
        Sl=(tf.transform([P[i]['t'] for i in TE])@Xd.T).toarray();R['lexical'],_=rank_metrics(Sl,TE)
        R['hybrid'],_=rank_metrics(Sl/np.maximum(1e-9,Sl.max(1,keepdims=True))*0.5+Ss*0.5,TE)
    del Ss;REP[name]=R;log(name,json.dumps(R))
if TOP1:      # عتبة «قريب في المعنى»: أسئلة من كلمات عشوائية لا معنى لها ← أعلى تشابه تحصل عليه
    rnd=[]
    for _ in range(300):
        ids=torch.tensor(random.sample(range(V),4));v=torch.nn.functional.normalize(emb(ids,torch.tensor([0])),dim=-1).detach().numpy();rnd.append(float((v@Dd.T).max()))
    REP['top1_real_p20']=round(float(np.percentile(TOP1,20)),3);REP['top1_random_p90']=round(float(np.percentile(rnd,90)),3);REP['thr']=round((REP['top1_real_p20']+REP['top1_random_p90'])/2,3)
    log('thr',REP['thr'],'real p20',REP['top1_real_p20'],'random p90',REP['top1_random_p90'])
# ---- التصدير: أعداد صحيحة صغيرة (int8) ----
Wt=emb.weight.detach().numpy();sw=127/max(1e-9,float(np.quantile(np.abs(Wt),0.9995)))
Wi=np.clip(np.round(Wt*sw),-127,127).astype(np.int8);Di=np.clip(np.round(Dd*127),-127,127).astype(np.int8)
TE=[i for i,x in enumerate(P) if x['h']]
if TE:      # هل بقي الترتيب بعد التحويل إلى أعداد صغيرة؟
    Qi=l2(np.stack([Wi[[wid[t] for t in P[i]['w'] if t in wid] or [0]].astype(np.float32).sum(0) for i in TE]));REP['int8'],_=rank_metrics(Qi@l2(Di.astype(np.float32)).T,TE);log('int8 (all heldout)',REP['int8'])
os.makedirs(W+OUTD,exist_ok=True)
open(W+OUTD+'/vocab.txt','w',encoding='utf8').write('\n'.join(vocab));Wi.tofile(W+OUTD+'/w.i8');Di.tofile(W+OUTD+'/docs.i8')
json.dump(dict(REP,v=int(os.environ.get('SEM_V','4')),n=N,V=V,D=D,tok=2),open(W+OUTD+'/meta.json','w'),ensure_ascii=False)
log('exported',{f:os.path.getsize(W+OUTD+'/'+f) for f in os.listdir(W+'out')})
