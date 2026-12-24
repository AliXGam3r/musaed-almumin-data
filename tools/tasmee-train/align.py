# المحاذاة المقيَّدة (CTC): نحاذي النص المطلوب مع احتمالات النموذج لنعرف متى قيلت كل كلمة
import numpy as np
from modeling import PHONEMES
SYM={c:i+1 for i,c in enumerate(PHONEMES)}
VSET=set('َُؙِ۪');LSET=set('اۦۥـ');MSET=set('ڇۜ');NEG=-1e9
WILD={'c':'*','s':-1,'w':-1,'k':'*','opt':True,'rep':True,'n':1}
NAS=set('نںم۾')
def build(words,meta,lead=True,optfin=True,vol=None):
    toks=[dict(WILD)] if lead else []
    for wi,w in enumerate(words):
        n0=len(toks)
        for ch in w:
            k='V' if ch in VSET else ('L' if ch in LSET else ('M' if ch in MSET else 'C'))
            if toks and toks[-1]['c']==ch and k!='V':
                toks[-1]['n']+=1;continue
            toks.append({'c':ch,'s':SYM[ch],'w':wi,'k':k,'opt':k=='M','rep':k!='V','n':1})
        if optfin and len(toks)>n0 and toks[-1]['k']=='V' and toks[-1]['w']==wi:toks[-1]['opt']=True;toks[-1]['fin']=1
        if vol is not None and vol[wi] and len(toks)>n0:
            # كلمة منوّنة: التنوين (وحركته) يسقط عند الوقف، فنجعله اختيارياً حتى لا يُوضَع قسراً داخل السكتة
            k=len(toks)-1
            while k>=n0 and toks[k]['c'] in NAS:toks[k]['opt']=True;k-=1
            if k>=n0 and toks[k]['k']=='V':toks[k]['opt']=True
        if meta[wi]:
            t=dict(WILD);t['w']=wi;toks.append(t)
    if toks[-1]['s']>=0:
        t=dict(WILD);t['w']=len(words)-1;toks.append(t)
    return toks
def viterbi(LP,toks,wpen=1.2):
    T=len(LP);N=len(toks);S=2*N+1
    sid=np.array([t['s'] for t in toks]);opt=[t['opt'] for t in toks]
    K=10;PRED=np.full((S,K),S,np.int32)
    def add(dst,src):
        row=PRED[dst]
        for k in range(K):
            if row[k]==src:return
            if row[k]==S:row[k]=src;return
    for i in range(N):
        t=2*i+1;b=2*i
        add(t,t);add(t,b);add(b,b)
        if i>0:
            add(b,2*i-1)
            if sid[i-1]!=sid[i] or sid[i]<0:add(t,2*i-1)
        if toks[i]['rep']:add(t,2*i+2)
        k=i-1
        while k>=0 and opt[k]:
            add(t,2*k);add(b,2*k)
            if k>0:
                add(b,2*k-1)
                if sid[k-1]!=sid[i] or sid[i]<0:add(t,2*k-1)
            k-=1
    b=2*N;add(b,b);add(b,2*N-1);k=N-1
    while k>=0 and opt[k]:
        add(b,2*k)
        if k>0:add(b,2*k-1)
        k-=1
    wild=sid<0;sidx=np.where(wild,1,sid)
    prev=np.full(S+1,NEG,np.float32)
    BP=np.zeros((T,S),np.int8);tokpos=np.arange(1,S,2);blkpos=np.arange(0,S,2);ar=np.arange(S)
    mx=LP[:,1:].max(1)-wpen
    for f in range(T):
        lp=LP[f]
        if f==0:
            best=np.full(S,NEG,np.float32);best[0]=0.0;best[1]=0.0;arg=np.zeros(S,np.int64)
        else:
            cand=prev[PRED];arg=cand.argmax(1);best=cand[ar,arg]
        em=np.empty(S,np.float32);em[blkpos]=lp[0];e=lp[sidx]
        if wild.any():e=np.where(wild,mx[f],e)
        em[tokpos]=e
        prev[:S]=best+em;BP[f]=arg
    ends=[2*N,2*N-1];k=N-1
    while k>=0 and opt[k]:
        ends.append(2*k)
        if k>0:ends.append(2*k-1)
        k-=1
    s=max(ends,key=lambda z:prev[z]);score=float(prev[s]);path=np.zeros(T,np.int32)
    for f in range(T-1,-1,-1):
        path[f]=s;s=PRED[s,BP[f,s]]
    return path,score
def word_spans(toks,path,nw):
    # أول وآخر إطار لكل كلمة (من رموزها غير الاختيارية والاختيارية معاً، دون رموز «أي صوت»)
    f0=np.full(nw,-1,np.int64);f1=np.full(nw,-1,np.int64)
    for f,s in enumerate(path):
        if s%2==1:
            t=toks[s//2]
            if t['s']<0:continue
            w=t['w']
            if f0[w]<0:f0[w]=f
            f1[w]=f
    return f0,f1

def tok_scores(LP,toks,path):
    # لكل رمز: متوسط احتمال صوته في الإطارات التي نُسبت إليه (nan إن لم يُنطق)، وعدد إطارات «أي صوت» في الأول والآخر
    N=len(toks);sm=np.zeros(N);ct=np.zeros(N,np.int64);fr0=np.full(N,-1,np.int64);fr1=np.full(N,-1,np.int64)
    for f,s in enumerate(path):
        if s%2==1:
            k=s//2;sid=toks[k]['s']
            if sid>=0:sm[k]+=LP[f,sid]
            ct[k]+=1
            if fr0[k]<0:fr0[k]=f
            fr1[k]=f
    sc=np.where(ct>0,sm/np.maximum(ct,1),np.nan)
    return sc,ct,fr0,fr1
