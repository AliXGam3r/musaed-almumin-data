# تجهيز بيانات التدريب من تلاوات خادمنا.
# لكل سورة: (١) نحسب ما يسمعه النموذج الحالي في كل لحظة، (٢) نحاذي نص السورة مع الصوت لنعرف متى قيلت كل كلمة،
# (٣) نقسّم التلاوة إلى «أنفاس» بين وقفتين حقيقيتين، (٤) نكتب لكل نفَس نطقه الصحيح بقواعد حفص (وقفاً في آخره)،
# (٥) نتحقق أن الصوت يطابق المكتوب كلمةً كلمة، ثم نحفظ بصمته الصوتية (mel) مع حدود كلماته.
import os,sys,json,gzip,re,subprocess,time,collections,urllib.request,numpy as np,torch,edlib
HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
from common import build as build_model,PHONEMES
from align import build as build_toks,viterbi,word_spans,tok_scores,VSET
from units import uer
from quran_transcript import quran_phonetizer,MoshafAttributes
BASE=os.environ.get('MU_BASE','https://musaed-audio.fra1.digitaloceanspaces.com')
OUT=os.environ.get('MU_OUT',HERE+'/data');os.makedirs(OUT,exist_ok=True)
DEV='cuda' if torch.cuda.is_available() else 'cpu'
PHON=json.load(open(HERE+'/phon.json'));UTH=json.load(open(HERE+'/uthmani_words.json'))
def fetch(u,tries=4):
    for k in range(tries):
        try:return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (musaed-almumin prep)'}),timeout=120).read()
        except Exception as e:
            if k==tries-1:raise
            time.sleep(3*(k+1))
_REC=None
# مراجع إضافية للتدريب والاختبار (لا تُعرض في التطبيق): تُقرأ من مصدرها مباشرة، ولكلٍّ سبب اعتماده في refs.json
try:REFS={r['rid']:r for r in json.load(open(HERE+'/refs.json',encoding='utf8'))}
except Exception:REFS={}
NAYAT={}
for _k in PHON:
    _s=int(_k.split(':')[0]);NAYAT[_s]=NAYAT.get(_s,0)+1
def rec(rid):
    global _REC
    if rid in REFS:return REFS[rid]
    if _REC is None:_REC={r['id']:r for r in json.loads(fetch(BASE+'/d/recitations.v56.json'))['list']}
    return _REC[rid]
_T={}
def timing(rid,s):
    # بدايات الآيات: من ملفاتنا، أو من توقيتات المصدر (mp3quran)، أو None فيُحسب آلياً من الصوت
    r=rec(rid)
    if 'wt' in r:
        if rid not in _T:_T.clear();_T[rid]=json.loads(gzip.decompress(fetch(BASE+'/d/'+r['wt'])))['s']
        return _T[rid][str(s)]['t']
    if r.get('read'):
        try:
            d=json.loads(fetch(f"https://www.mp3quran.net/api/v3/ayat_timing?surah={s}&read={r['read']}"));a=sorted((e for e in d if e['ayah']>=1),key=lambda e:e['ayah'])
            if len(a)==NAYAT[s] and all(a[i]['start_time']<a[i+1]['start_time'] for i in range(len(a)-1)):return [[e['start_time']] for e in a]
        except Exception as e:print('timing api failed',rid,s,repr(e)[:80],flush=True)
    return None
def audio(rid,s):
    r=rec(rid);raw=fetch((r['ob']+'%03d.ogg'%s) if 'ob' in r else (r['base']+'%03d.mp3'%s))
    p=subprocess.run(['ffmpeg','-loglevel','error','-i','pipe:0','-ar','16000','-ac','1','-f','s16le','-'],input=raw,capture_output=True)
    return np.frombuffer(p.stdout,'<i2').astype(np.float32)/32768
def auto_timing(LP,s):
    # بلا ملف توقيت: نطابق ما سمعه النموذج مع نص السورة دفعةً دفعة (مطابقة تقريبية)، ونأخذ لحظة أول كل آية
    ids=LP.argmax(-1);H=[];HF=[];prev=0
    for f,i in enumerate(ids):
        if i!=prev and i!=0:H.append(PHONEMES[i-1]);HF.append(f)
        prev=i
    hs=''.join(H);nay=NAYAT[s];refs=[PHON[f'{s}:{v+1}'].replace('|','') for v in range(nay)];T=[None]*nay;hpos=0;v=0;bad=0;nb=0
    if s not in (1,9):
        pre=PHON['1:1'].replace('|','');r=edlib.align(pre,hs[:len(pre)*3+300],mode='HW',task='locations')
        if r['editDistance']<=0.5*len(pre) and r['locations']:hpos=r['locations'][0][1]+1
    while v<nay:
        b=v;L=0
        while b<nay and L<400:L+=len(refs[b]);b+=1
        blk=''.join(refs[v:b]);w0=max(0,hpos-60);win=hs[w0:hpos+int(L*1.7)+300]
        if len(win)<8:break
        r=edlib.align(blk,win,mode='HW',task='path');nb+=1
        if not r['locations'] or r['editDistance']>0.6*L:bad+=1
        st=r['locations'][0][0] if r['locations'] else 0;hi=w0+st;ri=0;r2h={}
        for n,op in re.findall(r'(\d+)([=XID])',r['cigar'] or ''):
            for _ in range(int(n)):
                if op in '=X':r2h[ri]=hi;hi+=1;ri+=1
                elif op=='I':r2h.setdefault(ri,hi);ri+=1      # حرف في المطلوب لا مقابل له في المسموع
                else:hi+=1
        off=0
        for q in range(v,b):
            h=r2h.get(off,hi);h=min(max(h,0),len(HF)-1);T[q]=[int(HF[h]*20)] if HF else None;off+=len(refs[q])
        hpos=max(hpos+1,hi);v=b
    if any(t is None for t in T) or bad>max(1,0.34*nb):return None
    for q in range(1,nay):
        if T[q][0]<=T[q-1][0]:T[q][0]=T[q-1][0]+40
    return T
from faster_whisper.feature_extractor import FeatureExtractor
FE=FeatureExtractor(feature_size=80);WIN=np.hanning(401)[:-1].astype('float32')
def raw_mel(a):
    # log10 لطاقة الـmel قبل القصّ والتطبيع (نفس حساب التطبيق)؛ [80, إطارات] بمعدل 100 إطار/ث
    st=FE.stft(a.astype(np.float32),FE.n_fft,FE.hop_length,window=WIN,return_complex=True).astype('complex64')
    return np.log10(np.clip(FE.mel_filters@(np.abs(st[...,:-1])**2),1e-10,None)).astype(np.float32)
def norm_mel(r):
    r=np.maximum(r,r.max()-8.0);return (r+4.0)/4.0
MODEL=None
def lp_of(seg):
    global MODEL
    if MODEL is None:MODEL=build_model(os.environ.get('MU_W',HERE+'/base/model.safetensors')).eval().to(DEV)
    L=6400;a=np.concatenate([np.zeros(L,np.float32),seg,np.zeros(L,np.float32)])
    m=norm_mel(raw_mel(a));m=m[:,:min(3000,m.shape[1]//2*2)]
    with torch.no_grad():
        lo=MODEL(torch.from_numpy(m)[None].to(DEV),riwaya=torch.zeros(1,dtype=torch.long,device=DEV))['phonemes'][0].float().log_softmax(-1).cpu().numpy()
    return lo[20:len(lo)-20]
def lp_long(x,win=20.0,hop=15.0):
    SR=16000;n=len(x)/SR;T=int(n*50);out=np.full((T,len(PHONEMES)+1),-30.0,np.float32);out[:,0]=0.0;start=0.0;f_prev=0
    while True:
        end=min(n,start+win);lp=lp_of(x[int(start*SR):int(end*SR)]);last=end>=n-1e-6
        f_end=T if last else int((start+hop+2.5)*50);k0=int(start*50)
        a=max(f_prev,k0);b=min(f_end,T,k0+len(lp))
        if b>a:out[a:b]=lp[a-k0:b-k0]
        if last:break
        f_prev=f_end;start+=hop
    return out
def greedy_str(LP):
    ids=LP.argmax(-1);o=[];prev=0
    for i in ids:
        if i!=prev and i!=0:o.append(PHONEMES[i-1])
        prev=i
    return ''.join(o)
SYMSET=set(PHONEMES)
CANDS=[(mf,ar) for mf in (2,4) for ar in (2,4,6)];_MO={}
def phon_words(text,mf,ar):
    # النطق الصحيح لمقطع (وقفاً في آخره) موزّعاً على كلماته
    if (mf,ar) not in _MO:_MO[(mf,ar)]=MoshafAttributes(rewaya='hafs',madd_monfasel_len=mf,madd_mottasel_len=4,madd_mottasel_waqf=4,madd_aared_len=ar)
    o=quran_phonetizer(text,_MO[(mf,ar)],remove_spaces=True);m=o.mappings;ph=o.phonemes;ws=text.split(' ');b=[0];i=0
    for w in ws:
        e=b[-1]
        for j in range(i,i+len(w)):
            if m[j] is not None and m[j].end>e:e=m[j].end
        b.append(e);i+=len(w)+1
    b[-1]=len(ph)
    # علامات رسم قد تبقى في ناتج المولّد عند الوقف (مثل ميم الإقلاب الصغيرة ۢ): ليست صوتاً، فتُحذف
    pw=[''.join(c for c in ph[b[k]:b[k+1]] if c in SYMSET) for k in range(len(ws))]
    return ''.join(pw),pw
def word_pos(ws,ph):
    # بدايات الكلمات داخل نطق النفَس ph: نحاذي حروف الكلمات المفردة (من phon.json، وتقسيمها صحيح) مع ph ونُسقط الحدود عليه.
    # (حدود الكلمات التي يعطيها المولّد نفسه تنزاح حرفاً فأكثر بعد بعض الأحكام، فلا يُعتمد عليها لقصّ جزء من نفَس.)
    ref=''.join(ws);st=set();a=0
    for w in ws:st.add(a);a+=len(w)
    r=edlib.align(ref,ph,mode='NW',task='path');mp={};ri=0;hi=0
    for n,op in re.findall(r'(\d+)([=XID])',r['cigar'] or ''):
        for _ in range(int(n)):
            if op=='D':hi+=1;continue
            if ri in st and ri not in mp:mp[ri]=hi
            ri+=1
            if op!='I':hi+=1
    pos=[];a=0
    for w in ws:pos.append(mp.get(a,len(ph)));a+=len(w)
    pos.append(len(ph))
    for k in range(len(pos)-2,-1,-1):pos[k]=min(pos[k],pos[k+1])
    return pos
TANW=set('\u064b\u064c\u064d\u08f0\u08f1\u08f2')
def tok_layout(pw):
    # رموز المقطع كما تبنيها المحاذاة (الحرف المكرر رمز واحد بعدد) مع كلمته وموضعه فيها وكم من تكراره داخل كلمته الأولى
    out=[]
    for wi,w in enumerate(pw):
        for ci,ch in enumerate(w):
            if out and out[-1][1]==ch and ch not in VSET:
                out[-1][2]+=1
                if out[-1][0]==wi:out[-1][3]+=1
                continue
            out.append([wi,ch,1,1,ci])
    return out
def process(rid,s,role,cfg):
    x=audio(rid,s);T=timing(rid,s);dur=len(x)/16000;st=collections.Counter()
    if dur<3:return [],{}
    nay=NAYAT[s];words=[];meta=[];ids=[];aoff=[];uw=[]
    if T is not None and len(T)!=nay:T=None
    for v in range(nay):
        ws=PHON[f'{s}:{v+1}'].split('|');aoff.append(len(words));us=UTH[f'{s}:{v+1}']
        for wi,w in enumerate(ws):words.append(w);meta.append(wi==len(ws)-1);ids.append((v,wi));uw.append(us[wi])
    aoff.append(len(words));nw=len(words);vol=[any(ch in TANW for ch in u) for u in uw]
    LP=lp_long(x);NF=len(LP)
    if T is None:
        T=auto_timing(LP,s);st['auto_t']+=1
        if T is None:return [],{'no_timing':1,'dur':dur}
    fr=x[:len(x)//320*320].reshape(-1,320);en=np.sqrt((fr**2).mean(1)+1e-12);db=20*np.log10(en/np.percentile(en,95))
    db=np.concatenate([db,np.full(max(0,NF+2-len(db)),-60.0)]);low=db<-10.0;quiet=db<-14.0
    # (٢) محاذاة السورة مقطعاً مقطعاً
    F0=np.full(nw,-1,np.int64);F1=np.full(nw,-1,np.int64);a=0
    while a<nay:
        b=a
        while b+1<nay and (T[b+1][0]-T[a][0])/1000<45:b+=1
        a0=max(0,a-1);b0=min(nay-1,b+1)
        t0=max(0.0,T[a0][0]/1000-1.0);t1=min(dur,(T[b0+1][0]/1000+1.0) if b0+1<nay else dur)
        fo=int(t0*50);fe=min(NF,int(t1*50));w0=aoff[a0];w1=aoff[b0+1]
        toks=build_toks(words[w0:w1],meta[w0:w1],vol=vol[w0:w1])
        if fe-fo>len(toks)+5 and fe-fo<=9500:
            path,_=viterbi(LP[fo:fe],toks);f0,f1=word_spans(toks,path,w1-w0)
            for g in range(aoff[a],aoff[b+1]):
                if f0[g-w0]>=0:F0[g]=fo+f0[g-w0];F1[g]=fo+f1[g-w0]
        else:st['seg_skip']+=1
        a=b+1
    # (٣) أين وقف القارئ؟ عند كل فجوة بين كلمتين نقارن فرضيتين: «وقف هنا وابتدأ» أم «وصل»، ونأخذ ما يطابق الصوت
    def lowrun(lo_,hi_,arr):
        lo_=max(0,lo_);hi_=min(NF,hi_);run=0;best=(0,-1)
        for f in range(lo_,hi_):
            if arr[f]:
                run+=1
                if run>best[0]:best=(run,f)
            else:run=0
        return best
    def quietest(lo_,hi_):
        lo_=max(0,lo_);hi_=min(NF,hi_)
        if hi_<=lo_:return max(0,min(NF-1,(lo_+hi_)//2))
        sm=np.convolve(db[lo_:hi_],np.ones(3)/3,'same');return lo_+int(sm.argmin())
    Gc=cfg.get('gap',9);cutb=np.full(nw+1,-1,np.int64);unsure=np.zeros(nw+1,bool);txt=lambda a_,b_:' '.join(uw[a_:b_+1])
    for i in range(1,nw):
        if F1[i-1]<0 or F0[i]<0:unsure[i]=True;continue
        G=F0[i]-F1[i-1]
        if G<Gc and not (meta[i-1] and G>=2):continue   # رأس الآية يُفحص دائماً: كثير من قرّاء الحدر يقفون عليه وقفة خاطفة
        p0=max(0,i-2);p1=min(nw-1,i+1)
        if F0[p0]<0 or F1[p1]<0:unsure[i]=True;continue
        try:
            _,a1=phon_words(txt(p0,i-1),4,2);_,a2=phon_words(txt(i,p1),4,2);_,bb=phon_words(txt(p0,p1),4,2)
        except Exception as e:
            unsure[i]=True;st['ab_err']+=1;continue
        st['cand']+=1
        if ''.join(a1)+''.join(a2)==''.join(bb):
            r,f=lowrun(F1[i-1],F0[i]+1,low)
            if r>=max(8,0.5*G):cutb[i]=quietest(f-r+1,f+1);st['cut_same']+=1
            continue
        fa=max(0,F0[p0]-4);fb=min(NF,F1[p1]+12);lp=LP[fa:fb]
        try:
            tA=build_toks(a1+a2,[k==len(a1)-1 for k in range(len(a1)+len(a2))],lead=True,optfin=False);tB=build_toks(bb,[False]*len(bb),lead=True,optfin=False)
            if len(lp)<max(len(tA),len(tB))+3:unsure[i]=True;continue
            pA,sA=viterbi(lp,tA);pB,sB=viterbi(lp,tB);d=sA-sB
        except Exception as e:
            unsure[i]=True;st['ab_err']+=1;continue
        if d>=cfg.get('ab',2.0):
            la=-1;fi=-1;k1=len(a1)-1
            for f,sx in enumerate(pA):
                if sx%2==1:
                    t=tA[sx//2]
                    if t['s']>=0 and t['w']==k1:la=f
                    if t['s']>=0 and t['w']==k1+1 and fi<0:fi=f
            if la<0 or fi<0 or fi<=la:unsure[i]=True;continue
            cutb[i]=quietest(fa+la+2,fa+fi-1);st['cut_ab']+=1
        elif d>-cfg.get('ab',2.0):unsure[i]=True;st['unsure']+=1
    if F0[0]>=0:r,f=lowrun(F0[0]-60,F0[0],quiet);cutb[0]=quietest(f-r+1,f+1) if r>=6 else max(0,F0[0]-12)
    if F1[nw-1]>=0:cutb[nw]=min(NF-1,F1[nw-1]+25)
    # كل «نفَس» = ما بين وقفتين مؤكدتين. الأصل أن يُحفظ كاملاً. ومع sub (للمجوّد والمعلّم، وأنفاسهما طويلة):
    #   • نفَس فيه موضع لم نحسم أوقف القارئ عنده أم وصل: نحذف الكلمتين حول الموضع ونحفظ ما قبلهما وما بعدهما (نطقه لا يتأثر بالجواب)؛
    #   • نفَس أطول من سياق النموذج: نقسمه عند حدود كلمات إلى أجزاء متتالية.
    # الجزء يُكتب نطقه كما قيل داخل نفَسه (وصلاً عند موضع القطع)، ويُعلَّم بـcont إن انتهى وسط النفَس (فلا تُضاف بعده سكتة في التدريب).
    SUB=cfg.get('sub',0);maxd=cfg.get('maxdur',27.0);groups=[];i=0
    # نقطة القطع قبل الكلمة k (وسط النفَس): منتصف ما بين نهاية السابقة وبداية هذه؛ وإن لم تُحاذَ الجارة فعند حدّ الكلمة المحاذاة نفسها
    cp=lambda k:int((F1[k-1]+F0[k]+1)//2) if (F1[k-1]>=0 and F0[k]>=0) else (int(F0[k]) if F0[k]>=0 else int(F1[k-1])+1)
    while i<nw:
        if cutb[i]<0:i+=1;continue
        j=i
        while j+1<nw and cutb[j+1]<0:j+=1
        if cutb[j+1]>=0:
            bad=[u for u in range(i+1,j+1) if unsure[u]];alg=all(F0[k]>=0 for k in range(i,j+1))
            if not bad and alg:groups.append((i,j,i,j))
            else:
                st['grp_unsure']+=1
                if SUB:
                    brk={u-1 for u in bad}|{u for u in bad}|{k for k in range(i,j+1) if F0[k]<0};a_=i
                    for k in range(i,j+2):
                        if k==j+1 or k in brk:
                            if k-a_>=3:groups.append((i,j,a_,k-1));st['sub_unsure']+=1
                            a_=k+1
        i=j+1
    # (٤) النطق الصحيح لكل نفَس + اختيار طول المدّ الأقرب للمسموع
    G_=[]
    edge=lambda i,j,a_,b_:(int(max(cutb[i],F0[i]-25)) if a_==i else cp(a_),int(min(cutb[j+1],F1[j]+60)) if b_==j else cp(b_+1))
    pieces=[]
    for (i,j,a_,b_) in groups:
        fs,fe=edge(i,j,a_,b_);d=(fe-fs)/50
        if d<0.8:st['len_skip']+=1;continue
        if d<=maxd:pieces.append((i,j,a_,b_));continue
        if not SUB:st['len_skip']+=1;continue
        try:phc,_=phon_words(txt(i,j),4,2);P=word_pos(words[i:j+1],phc)
        except Exception as e:st['phon_err']+=1;continue
        # موضع قطع آمن: قبل الكلمة k، وليس بين الكلمتين حرف مدغم مشترك (آخر الأولى = أول الثانية) ولا كلمة بلا صوت
        safe=lambda k:P[k-i]>P[k-1-i] and P[k+1-i]>P[k-i] and phc[P[k-i]-1]!=phc[P[k-i]]
        n=int(np.ceil(d/(0.8*maxd)));cuts=[a_];ok=True
        for q in range(1,n):
            tq=fs+q*(fe-fs)/n;cand=[k for k in range(cuts[-1]+2,b_) if safe(k) and abs(cp(k)-tq)<=200]
            if not cand:ok=False;break
            cuts.append(max(cand,key=lambda k:(min(int(F0[k]-F1[k-1]),6),-abs(cp(k)-tq))))
        if not ok:st['len_skip']+=1;continue
        st['split']+=1
        for q,k in enumerate(cuts):
            e=cuts[q+1]-1 if q+1<len(cuts) else b_;f0_,f1_=edge(i,j,k,e)
            if 0.8<=(f1_-f0_)/50<=maxd:pieces.append((i,j,k,e))
            else:st['len_skip']+=1
    for (i,j,a_,b_) in pieces:
        fs,fe=edge(i,j,a_,b_);heard=greedy_str(LP[fs:fe]);c=[]
        try:
            for (mf,ar) in CANDS:
                # نطق النفَس كاملاً، ثم كلماته الحقيقية (بالإسقاط) — ومنها كلمات هذا الجزء إن كان جزءاً
                ph,_=phon_words(txt(i,j),mf,ar);P=word_pos(words[i:j+1],ph);pw=[ph[P[k-i]:P[k-i+1]] for k in range(a_,b_+1)];ph=''.join(pw)
                c.append((edlib.align(heard,ph)['editDistance'],mf,ar,ph,pw))
        except Exception as e:
            st['phon_err']+=1;continue
        G_.append({'i':a_,'j':b_,'fs':fs,'fe':fe,'heard':heard,'c':c,'cont':int(b_!=j),'mid':int(a_!=i)})
    vote=collections.Counter()
    for g in G_:
        d2=min(c[0] for c in g['c'] if c[1]==2);d4=min(c[0] for c in g['c'] if c[1]==4)
        if d2!=d4:vote[2 if d2<d4 else 4]+=1
    mf=4 if vote[4]>=vote[2] else 2;st['mf']=mf
    clips=[]
    for g in G_:
        d,_,ar,ph,pw=min((c for c in g['c'] if c[1]==mf),key=lambda c:(c[0],abs(c[2]-4)))
        if len(ph)<4 or any(ch not in SYMSET for ch in ph):st['sym_skip']+=1;continue
        fs,fe=g['fs'],g['fe'];lp=LP[fs:fe]
        # (٥) التحقق: نحاذي الصوت مع المكتوب، ونفحص كل كلمة
        toks=build_toks(pw,[False]*len(pw),lead=True,optfin=False)
        if len(lp)<len(toks)+3:st['short']+=1;continue
        path,_=viterbi(lp,toks);sc,ct,fr0,fr1=tok_scores(lp,toks,path)
        wsc=[];wb=[];ok=True
        for wi in range(len(pw)):
            ks=[k for k,t in enumerate(toks) if t['w']==wi and t['s']>=0 and ct[k]>0]
            need=[k for k,t in enumerate(toks) if t['w']==wi and t['s']>=0 and not t['opt']]
            if not pw[wi]:wsc.append(0.0);wb.append([-1,-1]);continue
            if not ks:ok=False;break
            v=sorted(sc[k] for k in ks);miss=sum(1 for k in need if ct[k]==0)
            wsc.append(float(np.mean(v[1:]) if len(v)>=3 else np.mean(v))-2.0*miss)
            wb.append([int(min(fr0[k] for k in ks)),int(max(fr1[k] for k in ks))])
        if not ok:st['rej_word']+=1;continue
        extra=0
        for f,sx in enumerate(path):
            if sx%2==1 and toks[sx//2]['s']<0 and not low[fs+f]:extra+=1
        allsc=float(np.nanmean(sc[[k for k,t in enumerate(toks) if t['s']>=0 and ct[k]>0]]))
        r,_,n=uer(g['heard'],ph);mn=min(wsc)
        rec_={'rid':rid,'s':s,'w':[ids[g['i']][0]+1,ids[g['i']][1],ids[g['j']][0]+1,ids[g['j']][1]],'dur':round((fe-fs)/50,2),'uer':round(r,3),'mf':mf,'ar':ar,'lab':ph,'pw':pw,'wb':wb,'wmin':round(mn,2),'sc':round(allsc,3),'extra':extra,'heard':g['heard'],'role':role}
        good=r<=cfg['uer'] and mn>=cfg['wmin'] and allsc>=cfg['sc'] and extra<=cfg.get('extra',10)
        if g['cont']:rec_['cont']=1
        if g['mid']:rec_['mid']=1
        fe2=int(fe) if g['cont'] else max(int(min(cutb[g['j']+1],F1[g['j']]+150,fs+1475,NF)),int(fe))
        if good:
            # كلام غير مكتوب قبل أول حرف أو بعد آخر حرف داخل ما سنحفظه (كإعادة القارئ لأول الآية، أو ترديد خلفه): يُرفض المقطع.
            # مدّ أطول من المكتوب يظهر رمزاً واحداً مكرراً فلا يُعدّ كلاماً زائداً (نشترط رمزين مختلفين على الأقل).
            sy=[k for k,t in enumerate(toks) if t['s']>=0 and ct[k]>0];th=greedy_str(LP[fs+int(fr1[sy[-1]])+2:fe2]);hh=greedy_str(LP[fs:fs+max(0,int(fr0[sy[0]])-2)])
            if (len(th)>=2 and len(set(th))>=2) or (len(hh)>=2 and len(set(hh))>=2):st['edge_speech']+=1;good=False
        if good:
            st['ok']+=1;st['sec']+=(fe2-fs)/50;rec_['mel']=raw_mel(x[fs*320:fe2*320])[:, :2*(fe2-fs)].astype(np.float16)
            rec_['fs']=int(fs);rec_['fe']=int(fe2);rec_['dur']=round((fe2-fs)/50,2)
            lay=tok_layout(pw);sym=[k for k,t in enumerate(toks) if t['s']>=0]
            if len(sym)==len(lay) and all(toks[k]['c']==l[1] and toks[k]['n']==l[2] for k,l in zip(sym,lay)):
                rec_['tk']={'c':''.join(l[1] for l in lay),'n':[l[2] for l in lay],'n1':[l[3] for l in lay],'w':[l[0] for l in lay],'p':[l[4] for l in lay],
                            'f':[int(fr0[k]) for k in sym],'e':[int(fr1[k]) for k in sym]}
            else:st['tk_miss']+=1
            clips.append(rec_)
        else:
            st['rej']+=1
            if cfg.get('keep_rej'):rec_['mel']=None;clips.append(rec_)
    if cfg.get('only_sub'):
        keep=[c for c in clips if c.get('cont') or c.get('mid')];st['ok']=sum(1 for c in keep if c.get('mel') is not None);st['sec']=sum(c['dur'] for c in keep if c.get('mel') is not None);clips=keep
    st['words']=nw;st['aligned']=int((F0>=0).sum());st['groups']=len(groups);st['dur']=dur;st['sub_ok']=sum(1 for c in clips if c.get('mel') is not None and (c.get('cont') or c.get('mid')))
    return clips,dict(st)
def save(clips,name):
    good=[c for c in clips if c.get('mel') is not None]
    M=np.concatenate([c['mel'] for c in good],1) if good else np.zeros((80,0),np.float16)
    off=np.cumsum([0]+[c['mel'].shape[1] for c in good]);meta=[]
    for c,o0,o1 in zip(good,off[:-1],off[1:]):
        m={k:v for k,v in c.items() if k!='mel'};m['o']=[int(o0),int(o1)];meta.append(m)
    rej=[{k:v for k,v in c.items() if k!='mel'} for c in clips if c.get('mel') is None]
    np.save(f'{OUT}/{name}.mel.npy',M);json.dump({'clips':meta,'rej':rej},open(f'{OUT}/{name}.json','w'),ensure_ascii=False)
# حدود القبول: uer أقصى اختلاف بين المسموع والمكتوب · wmin أدنى درجة لكلمة (بعد استبعاد أسوأ حرف فيها) · sc متوسط درجات الحروف · gap أقل فجوة بين كلمتين نفحص عندها الوقف (×20 مللي ثانية)
CFG={'hadr':{'uer':0.30,'wmin':-5.0,'sc':-1.2,'gap':8},'xhadr':{'uer':0.40,'wmin':-6.0,'sc':-1.5,'gap':6},'fast':{'uer':0.22,'wmin':-4.0,'sc':-1.0,'gap':9},
     'slow':{'uer':0.20,'wmin':-4.0,'sc':-1.0,'gap':10},'style':{'uer':0.22,'wmin':-4.0,'sc':-1.0,'gap':10,'sub':1}}
def run(plan,shard=0,nshard=1):
    t0=time.time();tot=collections.Counter();jobs=[(j,s) for j in plan for s in j['surahs']]
    for n,(job,s) in enumerate(jobs):
        if n%nshard!=shard:continue
        rid,role=job['rid'],job['role'];name=f"{job.get('set','train')}_{rid}{job.get('sfx','')}_{s:03d}"
        if os.path.exists(f'{OUT}/{name}.json'):continue
        if time.time()-t0>float(os.environ.get('MU_TMAX','150'))*60:      # حارس الوقت: لا نبدأ سورة جديدة قرب حدّ المهمة، حتى يُرفع ما اكتمل
            print('TIME GUARD: توقف قبل',name,'· بقي',sum(1 for m,_ in enumerate(jobs[n:]) if (n+m)%nshard==shard),'مهمة',flush=True);break
        try:
            cfg=dict(CFG[role]);cfg.update(job.get('cfg',{}))
            clips,st=process(rid,s,role,cfg);save(clips,name);tot.update({k:v for k,v in st.items() if k in('ok','sec','rej','dur')})
            print(f"{name} {role}: مقبول {st.get('ok',0)} ({st.get('sec',0):.0f}ث من {st.get('dur',0):.0f}ث) مرفوض {st.get('rej',0)} · محاذاة {st.get('aligned',0)}/{st.get('words',0)} · منفصل {st.get('mf')} · أخرى { {k:v for k,v in st.items() if k not in('ok','sec','rej','dur','words','aligned','groups','mf')} } | المجموع {tot['sec']/3600:.2f}س من {tot['dur']/3600:.2f}س | {time.time()-t0:.0f}ث",flush=True)
        except Exception as e:
            print('ERR',name,repr(e)[:300],flush=True)
    print('DONE',shard,dict(tot),flush=True)
if __name__=='__main__':
    plan=json.load(open(sys.argv[1]));run(plan,int(sys.argv[2]) if len(sys.argv)>2 else 0,int(sys.argv[3]) if len(sys.argv)>3 else 1)
