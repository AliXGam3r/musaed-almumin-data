# «نبضات السمع» كما يراها التطبيق (نافذة 6 ثوانٍ كل 160 مللي ثانية) لتلاوات الاختبار. تُحسب مرة لكل نموذج على أجهزة GitHub
# (الجزء الثقيل: تشغيل النموذج) وتُحفظ على خادمنا؛ ثم يُشغَّل متابِع التطبيق عليها محلياً في ثوانٍ.
#   MU_GATE_HOME=<هذا المجلد> MU_ONNX=<النموذج> python ticks.py <outdir> <spec>
#   spec:  p:<rid>:<s1+s2>:<tempo>  تلاوة صحيحة   |   e:<rid>:<s>  أخطاء كلمات مزروعة   |   h:<rid>:<s>  أخطاء حركات مزروعة   |   t:<rid>:<s>  أخطاء تجويد مزروعة (الصوت المزروع من خادمنا)
import sys,os,json,gzip,io,time,random,urllib.request,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
SR=16000;TJ=os.environ.get('MU_TJ','https://musaed-audio.fra1.digitaloceanspaces.com/d/train/tests/tj1/')
def key(spec):return spec.replace(':','_').replace('+','-')
def ticks(x,W=6.0,every=0.16):
    t=0.0;n=len(x)/SR
    while t<n:
        t=min(n,t+every);a=max(0.0,t-W);seg=x[int(a*SR):int(t*SR)]
        if len(seg)<SR*0.3:continue
        g,al,aq=greedy_alt(logprobs(seg))
        lv=float(np.sqrt(np.mean(x[max(0,int((t-0.25)*SR)):int(t*SR)]**2)+1e-12))
        yield {'now':round(t,2),'s':''.join(c for c,_,_ in g),'t':[round(a+tt,2) for _,tt,_ in g],'p':[p for _,_,p in g],'a':al,'q':aq,'lv':round(lv,5)}
def cons_of(p):return ''.join(ch for ch in p if ch not in 'َُِ'+SKX)
def plant_err(rid,s,seed=5,step=13):
    # حذف كلمة أو استبدالها بكلمة أخرى للقارئ نفسه (بحسب توقيت الكلمات؛ بلا نموذج، فالنتيجة واحدة على كل جهاز)
    x=audio(rid,s);T=timing(rid,s);rng=random.Random(seed);W=[]
    for a in range(len(T)):
        ws=PHON[f'{s}:{a+1}'].split('|')
        if len(ws)!=len(T[a]):return None
        for w in range(len(ws)):
            t0=T[a][w]/1000;t1=(T[a][w+1]/1000) if w+1<len(ws) else ((T[a+1][0]/1000-0.15) if a+1<len(T) else len(x)/SR)
            W.append((a,w,t0,max(t0+0.05,t1),ws[w],len(ws)))
    sites=[];g=rng.randrange(6,10)
    while g<len(W)-4:
        a,w,t0,t1,ph,n=W[g]
        if 1<=w<n-1 and t1-t0>0.12:sites.append(g);g+=step+rng.randrange(0,4)
        else:g+=1
    out=[];pos=0.0;plan=[]
    for k,g in enumerate(sites):
        a,w,t0,t1,ph,n=W[g];out.append(x[int(pos*SR):int(t0*SR)])
        if k%2==0:plan.append((g,'del',ph,''))
        else:
            c=[j for j in range(len(W)) if abs(j-g)>6 and W[j][4]!=ph and cons_of(W[j][4])!=cons_of(ph) and 0.6<(W[j][3]-W[j][2])/(t1-t0)<1.6 and 1<=W[j][1]<W[j][5]-1]
            if not c:plan.append((g,'del',ph,''))
            else:
                j=rng.choice(c);out.append(x[int(W[j][2]*SR):int(W[j][3]*SR)]);plan.append((g,'sub',ph,W[j][4]))
        pos=t1
    out.append(x[int(pos*SR):]);return np.concatenate(out+[np.zeros(SR*2,np.float32)]),plan,len(W)
_IDX=None
def skel(p):return ''.join(ch for ch in p if ch not in 'َُِ'+SKX)
def hk_index():
    # كل كلمات المصحف (وسط الآية) مفهرسة بهيكلها بلا الحركات القصيرة
    global _IDX
    if _IDX is None:
        _IDX={}
        for k,v in PHON.items():
            if ':' not in k:continue
            s,a=k.split(':');ws=v.split('|')
            for w,ph in enumerate(ws):
                if 1<=w<len(ws)-1:_IDX.setdefault(skel(ph),[]).append((int(s),int(a)-1,w,ph))
    return _IDX
def hk_diff(p,q):
    # كلمتان بهيكل واحد تختلفان في حركة قصيرة واحدة فقط → نوع الموضع: end (حركة آخر الكلمة) · nas (تنوين: بعدها نون/غنّة فقط) · in (داخل الكلمة)
    if p==q or len(p)!=len(q):return None
    d=[i for i,(x,y) in enumerate(zip(p,q)) if x!=y]
    if len(d)!=1 or p[d[0]] not in 'َُِ' or q[d[0]] not in 'َُِ':return None
    rest=''.join(ch for ch in p[d[0]+1:] if ch not in SKX);nv=sum(1 for ch in p if ch in 'َُِ')
    if not rest:return 'end'
    if all(ch in 'نںم۾' for ch in rest):return 'in' if nv==1 else 'nas'      # كلمة بحركة واحدة (مِن/مَن، إِن/أَن): الحركة داخلها لا في آخرها
    return 'in'
HK_TEST={67,78,93,94,95,112,113,114}
def plant_hk(rid,s,seed=7,step=8,maxn=26):
    # خطأ حركة حقيقي الصوت: نستبدل الكلمة بالكلمة نفسها بحركة واحدة مختلفة، من تلاوة القارئ نفسه في سورة أخرى (36 فما بعد، غير سور الاختبار)
    x=audio(rid,s);T=timing(rid,s);rng=random.Random(seed);W=[]
    for a in range(len(T)):
        ws=PHON[f'{s}:{a+1}'].split('|')
        if len(ws)!=len(T[a]):return None
        for w in range(len(ws)):
            t0=T[a][w]/1000;t1=(T[a][w+1]/1000) if w+1<len(ws) else ((T[a+1][0]/1000-0.15) if a+1<len(T) else len(x)/SR)
            W.append((a,w,t0,max(t0+0.05,t1),ws[w],len(ws)))
    IDX=hk_index();aud={}
    def wtime(s2,a,w):
        try:T2=timing(rid,s2);ws=PHON[f'{s2}:{a+1}'].split('|')
        except Exception:return None
        if a>=len(T2) or len(ws)!=len(T2[a]) or w+1>=len(ws):return None
        return T2[a][w]/1000,T2[a][w+1]/1000
    out=[];pos=0.0;plan=[];cur=0;g=rng.randrange(3,7)
    while g<len(W)-3 and len(plan)<maxn:
        a,w,t0,t1,ph,n=W[g];done=False
        if 1<=w<n-1 and t1-t0>0.15:
            cands=[]
            for s2,a2,w2,ph2 in IDX.get(skel(ph),[]):
                if s2==s or s2 in HK_TEST or s2<36:continue
                k=hk_diff(ph,ph2)
                if k:cands.append((s2,a2,w2,ph2,k))
            cands.sort(key=lambda c:(-c[0],c[1],c[2]))
            for s2,a2,w2,ph2,k in cands[:6]:
                tt=wtime(s2,a2,w2)
                if not tt or not(0.6<(tt[1]-tt[0])/(t1-t0)<1.6):continue
                if s2 not in aud:aud[s2]=audio(rid,s2)
                seg=aud[s2][int(tt[0]*SR):int(tt[1]*SR)]
                if len(seg)<SR*0.12:continue
                pre=x[int(pos*SR):int(t0*SR)];out.append(pre);cur+=len(pre);u0=cur/SR;out.append(seg);cur+=len(seg);pos=t1
                plan.append((g,'hk-'+k,ph,ph2,s2,round(u0,2),round(cur/SR,2)));done=True;break
        g+=(step+rng.randrange(0,4)) if done else 1
    out.append(x[int(pos*SR):]);return np.concatenate(out+[np.zeros(SR*2,np.float32)]),plan,len(W)
def stream(spec):
    p=spec.split(':');kind,rid=p[0],p[1]
    if kind=='p':
        tempo=float(p[3]) if len(p)>3 else 1.0
        return np.concatenate([audio(rid,int(k),tempo) for k in p[2].split('+')]+[np.zeros(SR*2,np.float32)]),{}
    s=int(p[2])
    if kind=='e':
        r=plant_err(rid,s);assert r is not None,'timing mismatch '+spec
        return r[0],{'plan':r[1],'nw':r[2]}
    if kind=='h':
        r=plant_hk(rid,s);assert r is not None,'timing mismatch '+spec
        return r[0],{'plan':r[1],'nw':r[2]}
    if kind=='t':
        def get(u):
            # الصوت المزروع يُرفع بمهمة «plant»؛ إن لم يكتمل رفعه بعد ننتظر (حتى ربع ساعة)
            for k in range(45):
                try:return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=120).read()
                except Exception:
                    if k==44:raise
                    time.sleep(20)
        x=np.load(io.BytesIO(get(f'{TJ}{rid}_{s}.npz')))['x'].astype(np.float32)/32767;j=json.loads(get(f'{TJ}{rid}_{s}.json'))
        return x,{'plan':j['plan'],'nw':j.get('nw')}
    raise SystemExit('spec? '+spec)
if __name__=='__main__':
    out=sys.argv[1];os.makedirs(out,exist_ok=True)
    for spec in sys.argv[2:]:
        t0=time.time();x,extra=stream(spec);tk=list(ticks(x))
        d={'spec':spec,'key':key(spec),'sec':round(len(x)/SR,2),'n':len(tk),'model':os.path.basename(os.environ.get('MU_ONNX','base')),'ort':ort.__version__,'extra':extra,'ticks':tk}
        with gzip.open(f'{out}/{key(spec)}.json.gz','wt',encoding='utf8') as f:json.dump(d,f,ensure_ascii=False,separators=(',',':'))
        print(f"{spec} | {d['sec']} ث · {len(tk)} نبضة · {time.time()-t0:.0f} ث حساب",flush=True)
