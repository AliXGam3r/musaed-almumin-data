# وسم مقاطع «الأصوات العادية» (Common Voice العربية CC0: آيات يقرؤها ناس عاديون بميكروفوناتهم، بلا تجويد).
# الفكرة: الحروف القوية تؤخذ من النص (فيتعلّم النموذج سماعها في الأصوات العادية)، وما يختلف فيه القارئ العادي عن المجوِّد
# يُقرأ من السمع نفسه بمحاذاة مقيّدة (CTC): طول المدّ والغنّة، النون المُظهَرة بدل الإدغام/الإخفاء، حركة آخر الكلمة والتنوين عند الوقف،
# همزة الوصل أول المقطع، همزة القطع المسهَّلة بعد ساكن، التاء المربوطة هاءً. والحركات: من النص إن كانت الجملة عُرضت على القارئ مشكولة،
# وإلا فمن السمع (رمز «حركة ما») حتى لا يتعلّم النموذج أن «يصحّح» الحركة من حفظه للنص.
import re,numpy as np
VSET=set('َُِ');LSET=set('اۦۥ');MSET=set('ڇ');NAS=set('نںم۾');NEG=-1e9
TANW=re.compile('[\u064b\u064c\u064d]');DIA=re.compile('[\u064b-\u065f\u0670\u06d6-\u06ed\u0640]')
def attrs(sw):
    # خصائص كلمة المصحف من رسمها الإملائي المشكول (قد تقابلها كلمتان إملائيتان مثل «يا أيها»)
    first,last=sw[0],sw[-1];bare=DIA.sub('',last);fb=DIA.sub('',first)
    tan=bool(TANW.search(last[-3:]));fath=('\u064b' in last[-3:])
    ns=(not tan) and bare.endswith('ن') and (last.endswith('\u0652') or last.endswith('ن'))
    return {'tan':tan,'fath':fath,'ns':ns,'tam':bare.endswith('ة'),'hw':fb.startswith('ا')}
def tok(c,w,SYM,opt=False,n=1,**kw):
    k='V' if c in VSET else ('L' if c in LSET else ('M' if c in MSET else 'C'))
    d={'c':c,'s':SYM[c],'w':w,'k':k,'opt':opt or k=='M','rep':k!='V','n':n,'n1':n,'alts':None};d.update(kw);return d
def build(pw,at,SYM,WILD,dia=True):
    VC=[SYM['َ'],SYM['ُ'],SYM['ِ']]
    T=[dict(WILD,alts=None)]
    for wi,w in enumerate(pw):
        a=at[wi];n0=len(T);lastw=wi==len(pw)-1
        if wi==0 and a['hw']:
            T.append(tok('ء',wi,SYM,opt=True,pre=1));T.append(tok('َ',wi,SYM,opt=True,pre=1,alts=VC))
        cons=[i for i,ch in enumerate(w) if ch not in VSET and ch not in LSET and ch not in MSET]
        asm=-1
        if (a['tan'] or a['ns']) and not lastw and cons and w[cons[-1]] not in NAS and cons[-1]==len(w)-1:
            nx=pw[wi+1]
            if nx and nx[0]==w[-1]:
                asm=cons[-1]
                while asm>0 and w[asm-1]==w[asm]:asm-=1
        for ci,ch in enumerate(w):
            if ci==asm:T.append(tok('ن',wi,SYM,opt=True,izh=1))
            k='V' if ch in VSET else ('L' if ch in LSET else ('M' if ch in MSET else 'C'))
            p=T[-1]
            if p['s']>=0 and p['c']==ch and k!='V' and not p.get('pre') and not p.get('izh'):
                p['n']+=1
                if p['w']==wi:p['n1']+=1
                continue
            t=tok(ch,wi,SYM)
            if asm>=0 and ci>=asm:t['asm']=1
            if ch=='ں':t['alts']=[SYM['ں'],SYM['ن']]
            elif ch=='۾':t['alts']=[SYM['۾'],SYM['م']]
            elif k=='V' and not dia:t['alts']=VC
            # همزة القطع أول كلمة بعد ساكن أو تنوين تُسهَّل في القراءة العادية الموصولة («أَلْفٍ أَوْ» = ألفِنَو)
            if ch=='ء' and ci==0 and wi>0 and p['s']>=0 and p['k']=='C':t['opt']=True;t['hz']=1
            T.append(t)
        own=[k for k in range(n0,len(T)) if T[k]['s']>=0 and T[k]['w']==wi and not T[k].get('pre')]
        if own:
            e=own[-1]
            if a['tan'] and len(own)>=2 and T[e]['k']=='C' and T[e]['c'] in NAS and T[own[-2]]['k']=='V' and T[e]['w']==wi:
                # التنوين منطوق في النص (حركة ثم نون/إخفاء/إقلاب): يسقط عند الوقف مع حركته، وتنوين الفتح يصير ألفاً
                T[e]['opt']=True;T[own[-2]]['opt']=True;T[e]['tn']=1
                if a['fath'] and lastw:T.insert(own[-2]+1,tok('ا',wi,SYM,opt=True,add=1))
            elif T[e]['k']=='V':T[e]['opt']=True;T[e]['fin']=1
            if lastw and a['tam']:
                k=len(own)-1
                while k>=0 and (T[own[k]]['k']=='V' or (T[own[k]]['c'] in NAS and T[own[k]]['opt'])):k-=1
                if k>=0 and T[own[k]]['c']=='ت' and T[own[k]]['n']==1:T[own[k]]['alts']=[SYM['ت'],SYM['ه']]
    T.append(dict(WILD,alts=None));return T
def viterbi(LP,toks,wpen=1.2):
    # محاذاة CTC مع رموز اختيارية، ورموز تتكرر بلا حدّ (المدّ والغنّة)، ورموز «أيّ من البدائل» (alts)
    T=len(LP);N=len(toks);S=2*N+1
    sid=np.array([t['s'] for t in toks]);opt=[t['opt'] for t in toks]
    K=12;PRED=np.full((S,K),S,np.int32)
    def add(dst,src):
        row=PRED[dst]
        for k in range(K):
            if row[k]==src:return
            if row[k]==S:row[k]=src;return
    def differ(i,j):
        if sid[i]<0 or sid[j]<0:return True
        a=set(toks[i]['alts'] or [sid[i]]);b=set(toks[j]['alts'] or [sid[j]]);return not(a&b) or len(a|b)>1 and (len(a)>1 or len(b)>1) or sid[i]!=sid[j]
    for i in range(N):
        t=2*i+1;b=2*i
        add(t,t);add(t,b);add(b,b)
        if i>0:
            add(b,2*i-1)
            if differ(i-1,i):add(t,2*i-1)
        if toks[i]['rep']:add(t,2*i+2)
        k=i-1
        while k>=0 and opt[k]:
            add(t,2*k);add(b,2*k)
            if k>0:
                add(b,2*k-1)
                if differ(k-1,i):add(t,2*k-1)
            k-=1
    b=2*N;add(b,b);add(b,2*N-1);k=N-1
    while k>=0 and opt[k]:
        add(b,2*k)
        if k>0:add(b,2*k-1)
        k-=1
    wild=sid<0;A=np.zeros((N,3),np.int64)
    for i,t in enumerate(toks):
        al=(t['alts'] or [max(1,sid[i])])+[max(1,sid[i])]*3;A[i]=al[:3] if t['alts'] else [max(1,sid[i])]*3
    prev=np.full(S+1,NEG,np.float32)
    BP=np.zeros((T,S),np.int8);tokpos=np.arange(1,S,2);blkpos=np.arange(0,S,2);ar=np.arange(S)
    mx=LP[:,1:].max(1)-wpen
    for f in range(T):
        lp=LP[f]
        if f==0:
            best=np.full(S,NEG,np.float32);best[0]=0.0;best[1]=0.0;arg=np.zeros(S,np.int64)
        else:
            cand=prev[PRED];arg=cand.argmax(1);best=cand[ar,arg]
        em=np.empty(S,np.float32);em[blkpos]=lp[0];e=np.maximum(np.maximum(lp[A[:,0]],lp[A[:,1]]),lp[A[:,2]])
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
def label(T,path,LP,PHON):
    # من المسار: ما نُطق من الرموز الاختيارية، أيّ البدائل سُمع، وكم مرة نُطق كل رمز يتكرر. يعيد نطق كل كلمة وحدودها بالإطارات.
    N=len(T);em=np.zeros(N,np.int64);sm=np.zeros((N,3));cnt=np.zeros(N,np.int64);f0=np.full(N,-1,np.int64);f1=np.full(N,-1,np.int64);prev=-1
    for f,s in enumerate(path):
        if s%2==1:
            k=s//2
            if s!=prev:em[k]+=1
            if T[k]['s']>=0:
                al=T[k]['alts'] or [T[k]['s']]
                for q,a in enumerate(al):sm[k,q]+=LP[f,a]
                cnt[k]+=1
                if f0[k]<0:f0[k]=f
                f1[k]=f
        prev=s
    izh=set(t['w'] for k,t in enumerate(T) if t['s']>=0 and em[k]>0 and t.get('izh'))
    pieces={};wb={};sc=[];info={'izh':0,'izh_n':0,'fin_drop':0,'fin_n':0,'hz_drop':0,'alt':0}
    for k,t in enumerate(T):
        if t['s']<0:continue
        if t.get('izh'):info['izh_n']+=1;info['izh']+=int(em[k]>0)
        if t.get('fin'):info['fin_n']+=1;info['fin_drop']+=int(em[k]==0)
        if t.get('hz') and em[k]==0:info['hz_drop']+=1
        if em[k]==0:continue
        c=t['c'];n=t['n'];e=int(em[k]);w=t['w'];q=0
        if t['alts']:
            q=int(np.argmax(sm[k,:len(t['alts'])]));c=PHON[t['alts'][q]-1]
            if t['k']=='V' and not t.get('pre'):
                info['v_n']=info.get('v_n',0)+1
                if c!=t['c']:info['v_diff']=info.get('v_diff',0)+1;info.setdefault('v_ex',[]).append(t['c']+'>'+c+('$' if t.get('fin') else ''))
            elif q>0:info['alt']+=1
        sc.append(sm[k,q]/max(1,cnt[k]))
        b=wb.setdefault(w,[int(f0[k]),int(f1[k])]);b[1]=int(f1[k])
        if t['k'] in 'VM':parts=[(w,1)]
        elif t['k']=='L':parts=[(w,max(1,min(e,max(n,2))))]
        elif t['c'] in 'ں۾':parts=[(w,1 if q>0 else max(1,min(e,n)))]
        elif n==1:parts=[(w,1)]
        else:
            n1=t['n1'];cross=n1<n
            if t.get('asm') and cross and w in izh:parts=[(w+1,max(1,min(e,n-n1)))]
            elif c in 'نم' and n>=3:
                m=max(2,min(e,n));a=min(n1,m-1) if cross else m;parts=[(w,a)]+([(w+1,m-a)] if cross else [])
            else:
                m=n if not cross else max(2,min(max(e,2),n));a=min(n1,m-1) if cross else m;parts=[(w,a)]+([(w+1,m-a)] if cross else [])
        for w2,r in parts:
            if r>0:pieces.setdefault(w2,[]).append(c*r)
    nw=max([t['w'] for t in T if t['s']>=0])+1
    pw=[''.join(pieces.get(w,[])) for w in range(nw)]
    info['sc']=float(np.mean(sc)) if sc else -99.0;info['min']=float(np.min(sc)) if sc else -99.0
    return pw,[wb.get(w,[-1,-1]) for w in range(nw)],info
