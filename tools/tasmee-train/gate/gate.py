# بوابة القبول لنموذج جديد: نقيسه مقابل النموذج الحالي على (١) تلاوات صحيحة كاملة (حدر/مرتل/معلّم، قرّاء وسور خارج التدريب)
# و(٢) تسجيلات المتعلمين (QDAT، بتقييم بشري): هل ما زال يكشف أخطاءهم؟   الاستعمال: MU_ONNX=<model.onnx> python gate.py <tag> [model|qdat|all]
import sys,os,json,time,io,glob,collections
GH=os.environ.get('MU_GATE_HOME') or '/home/claude/tasmee/bench';sys.path.insert(0,GH)
tag=sys.argv[1];what=sys.argv[2] if len(sys.argv)>2 else 'all';OUT=f'{GH}/gate_{tag}.json'
res=json.load(open(OUT)) if os.path.exists(OUT) else {}
import b1
from lib import logprobs,greedy
if what in('model','all'):
    CASES=[('hafs-901',78,1.0),('hafs-901',67,1.0),('hafs-901',36,1.0),('hafs-14',67,1.0),('hafs-12',67,1.0),('hafs-20',67,1.0),('hafs-1',78,1.0),('hafs-902',78,1.0),('hafs-908',78,1.0),('hafs-20',67,1.5),('hafs-1',78,2.0)]
    for rid,s,tp in CASES:
        k=f'{rid}/{s}/{tp}'
        if k in res.get('model',{}):continue
        t0=time.time();r,ex,_=b1.run(rid,s,tp);res.setdefault('model',{})[k]=r;json.dump(res,open(OUT,'w'),ensure_ascii=False)
        print(f"{r['name'][:16]:16} {r['style']:5} س{s} x{tp} {r['wpm']:4}ك/د | حروف {r['cons_err%']:5}% (بدل {r['C_sub']} حذف {r['C_del']} زيادة {r['C_ins']}) | حركات {r['vowel_err%']:5}% | مدّ فائت {r['madd_miss%']:5}% | قصر مدّ {r['madd_short%']:4}% غنّة ناقصة {r['ghunna_short%']:4}% شدّة ساقطة {r['shadda_miss%']:4}% زائدة {r['shadda_extra%']:4}% | {time.time()-t0:.0f}ث",flush=True)
if what in('qdat','all') and 'qdat' not in res:
    import numpy as np,pyarrow.parquet as pq,soundfile as sf
    rows=[];n=0;t0=time.time()
    for f in sorted(glob.glob(os.environ.get('MU_QDAT','/home/claude/qdat/d/data')+'/*.parquet')):
        for b in pq.ParquetFile(f).iter_batches(batch_size=32):
            for r in b.to_pylist():
                x,sr=sf.read(io.BytesIO(r['audio']['bytes']),dtype='float32')
                if x.ndim>1:x=x.mean(1)
                if sr!=16000:x=np.interp(np.arange(0,len(x),sr/16000),np.arange(len(x)),x).astype(np.float32)
                o=greedy(logprobs(x.astype(np.float32)));d={k:r[k] for k in ('separate_tide','the_tight_noon','concealment')};d['s']=''.join(c for c,_,_ in o);rows.append(d);n+=1
    # نفس حساب ev.py
    REF="قَاالُۥۥلَااعِلمَلَنَااااءِننننَكَءَںںںتَعَللَاامُلغُيُۥۥۥۥبڇ"
    def units(s):
        u=[]
        for ch in s:
            if ch=='ڇ':continue
            if u and u[-1][0]==ch and ch not in 'َُِ':u[-1][1]+=1
            else:u.append([ch,1])
        return u
    cls=lambda c:{'ں':'ن','۾':'م'}.get(c,c);R=units(REF)
    iM=[i for i,(c,n_) in enumerate(R) if c=='ا' and n_==4][0];iN=[i for i,(c,n_) in enumerate(R) if c=='ن' and n_==4][0];iK=[i for i,(c,n_) in enumerate(R) if c=='ں'][0]
    def align(H):
        n_,m=len(H),len(R);D=[[0]*(m+1) for _ in range(n_+1)]
        for i in range(1,n_+1):D[i][0]=i
        for j in range(1,m+1):D[0][j]=j
        for i in range(1,n_+1):
            for j in range(1,m+1):D[i][j]=min(D[i-1][j-1]+(0 if cls(H[i-1][0])==cls(R[j-1][0]) else 2),D[i-1][j]+1,D[i][j-1]+1)
        i,j=n_,m;mp={}
        while i>0 and j>0:
            if D[i][j]==D[i-1][j-1]+(0 if cls(H[i-1][0])==cls(R[j-1][0]) else 2):
                if cls(H[i-1][0])==cls(R[j-1][0]):mp[j-1]=H[i-1]
                i-=1;j-=1
            elif D[i][j]==D[i-1][j]+1:i-=1
            else:j-=1
        return mp,D[n_][m]
    per=[];bad=0;dsum=0
    for r in rows:
        mp,d=align(units(r['s']));dsum+=d
        if d>len(R)*0.6:bad+=1;continue
        per.append((r,mp.get(iM,[None,0])[1],mp.get(iN,[None,0])[1],mp.get(iK,[None,0])))
    def prf(pred,lab):
        tp=sum(1 for x in per if pred(x) and not lab(x));fp=sum(1 for x in per if pred(x) and lab(x));fn=sum(1 for x in per if not pred(x) and not lab(x));tn=sum(1 for x in per if not pred(x) and lab(x))
        return {'errors':tp+fn,'caught%':round(100*tp/max(1,tp+fn),1),'false%':round(100*fp/max(1,fp+tn),1)}
    q={'clips':len(rows),'unaligned':bad,'avg_dist':round(dsum/len(rows),2),
       'noon':prf(lambda x:x[2]<=2,lambda x:x[0]['the_tight_noon']==1),'ikhfa':prf(lambda x:x[3][0]!='ں' or x[3][1]<=2,lambda x:x[0]['concealment']==1),'madd':prf(lambda x:x[1]<=2,lambda x:x[0]['separate_tide']==1)}
    res['qdat']=q;json.dump(res,open(OUT,'w'),ensure_ascii=False);print('QDAT',json.dumps(q,ensure_ascii=False),f'{time.time()-t0:.0f}ث',flush=True)
