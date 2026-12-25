# زرع أخطاء تجويد حقيقية الصوت في تلاوة صحيحة: نقصّ وسط المدّ المتصل/اللازم أو وسط غنّة النون/الميم المشدّدتين
# حتى يبقى نحو ثلث مدّته (فيصير المدّ ≈ حركة ونصف، والغنّة كحرف غير مغنون). التحديد بالنموذج الأساس دائماً، فالصوت واحد لكل النماذج المختبَرة.
#   python3 -I tj_plant.py rid,surah ...        ← tj_cache/<rid>_<s>.npz + .json
import sys,json,os,re,random,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
assert os.environ.get('MU_TJ_BASE')=='1' or not os.environ.get('MU_ONNX'),'الزرع بالنموذج الأساس فقط (MU_TJ_BASE=1 إقرار بأن MU_ONNX هو الأساس)'
from lib import *
SR=16000;OUT=os.environ.get('MU_TJ_OUT','/home/claude/tasmee/bench/tj_cache/')
def words(rid,s,x):
    T=timing(rid,s);W=[]
    for a in range(len(T)):
        ws=PHON[f'{s}:{a+1}'].split('|')
        if len(ws)!=len(T[a]):return None
        for w in range(len(ws)):
            t0=T[a][w]/1000;t1=(T[a][w+1]/1000) if w+1<len(ws) else ((T[a+1][0]/1000-0.15) if a+1<len(T) else len(x)/SR)
            W.append((a,w,t0,max(t0+0.05,t1),ws[w],len(ws)))
    return W
def site(ph):
    p=''.join(c for c in ph if c not in SKX);r=[]
    for m in re.finditer(r'ا{4,}|ۥ{4,}|ۦ{4,}',p):
        if m.end()<len(p):r.append(('madd6' if len(m.group(0))>=6 else 'madd4',m.group(0)[0],len(m.group(0))))
    for m in re.finditer(r'ن{4}|م{4}',p):r.append(('ghn',m.group(0)[0],4))
    return r[0] if len(r)==1 else None       # كلمة فيها موضع واحد فقط
def span(x,t0,t1,c,need):
    a=max(0,t0-0.4);seg=x[int(a*SR):int((t1+0.4)*SR)];g=[(ch,t+a,p) for ch,t,p in greedy(logprobs(seg))]
    runs=[];i=0
    while i<len(g):
        j=i
        while j<len(g) and g[j][0]==c:j+=1
        if j-i>=need and t0-0.12<=g[i][1]<=t1+0.12:
            te=g[j][1] if j<len(g) else g[j-1][1]+(g[j-1][1]-g[i][1])/max(1,j-i-1)
            runs.append((g[i][1],te,j-i))
        i=max(j,i+1)
    return runs[0] if len(runs)==1 else None
def plant(rid,s,seed=3,step=5,keep=0.35,maxn=40):
    x=audio(rid,s);W=words(rid,s,x)
    if W is None:return None
    rng=random.Random(seed);cuts=[];plan=[];g=rng.randrange(3,7);last={'madd4':-99,'madd6':-99,'ghn':-99}
    while g<len(W)-3 and len(plan)<maxn:
        a,w,t0,t1,ph,n=W[g];st=site(ph) if 1<=w<n-1 else None
        if st:
            kind,c,cnt=st;sp=span(x,t0,t1,c,3 if kind!='ghn' else 2)
            if sp and sp[1]-sp[0]>=(0.30 if kind!='ghn' else 0.22):
                ts,te,k=sp;d=te-ts;f=keep if kind!='ghn' else 0.30;c0=ts+f*d/2;c1=te-f*d/2
                cuts.append((c0,c1));plan.append({'g':g,'kind':kind,'ph':ph,'d0':round(d,2),'d1':round(f*d,2),'heard':k});g+=step+rng.randrange(0,3);continue
        g+=1
    out=[];pos=0;X=int(0.010*SR)
    for c0,c1 in cuts:
        i0,i1=int(c0*SR),int(c1*SR);A=x[pos:i0].copy();B=x[i1:i1+X]
        if len(A)>X and len(B)==X:
            r=np.linspace(0,1,X,dtype=np.float32);A[-X:]=A[-X:]*(1-r)+B*r;pos=i1+X
        else:pos=i1
        out.append(A)
    out.append(x[pos:]);y=np.concatenate(out+[np.zeros(SR*2,np.float32)])
    return y,plan,len(W)
if __name__=='__main__':
    for c in sys.argv[1:]:
        rid,s=c.split(',')[0],int(c.split(',')[1]);r=plant(rid,s)
        if r is None:print(rid,s,'timing mismatch');continue
        y,plan,nw=r;np.savez_compressed(f'{OUT}{rid}_{s}.npz',x=(y*32767).astype(np.int16));json.dump({'plan':plan,'nw':nw},open(f'{OUT}{rid}_{s}.json','w'),ensure_ascii=False)
        import collections;k=collections.Counter(p['kind'] for p in plan)
        print(REC[rid]['name'],s,'| مواضع',len(plan),dict(k),'| مثال',[(p['ph'],p['d0'],p['d1']) for p in plan[:4]],flush=True)
