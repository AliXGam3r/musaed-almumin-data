# أدوات قياس محرك التسميع: تحميل تلاوة من خادمنا، تقطيعها بالآيات، تشغيل النموذج، ومقارنة المسموع بالمطلوب
import os,sys,json,gzip,subprocess,time,urllib.request,numpy as np,onnxruntime as ort
from faster_whisper.feature_extractor import FeatureExtractor
GH=os.environ.get('MU_GATE_HOME');MD=GH or '/home/claude/ctc';DATA=GH or '/home/claude/musaed-almumin-data'   # MU_GATE_HOME: تشغيل البوابة خارج مساحة العمل
meta=json.load(open(MD+'/config.json'));PH=meta['phonemes']
so=ort.SessionOptions();so.intra_op_num_threads=int(os.environ.get('MU_THR','2'))
sess=None if os.environ.get('MU_NOMODEL') else ort.InferenceSession(os.environ.get('MU_ONNX',MD+'/onnx/model-int8.onnx'),so,providers=['CPUExecutionProvider'])  # MU_ONNX: نموذج بديل للمقارنة
fe=FeatureExtractor(feature_size=80)
REC={r['id']:r for r in json.load(open(DATA+'/recitations.v56.json'))['list']}
# مراجع إضافية للاختبار والتدريب (تُقرأ من مصدرها مباشرة)
try:
    for _r in json.load(open((GH or '/home/claude/tasmee/train')+'/refs.json',encoding='utf8')):REC[_r['rid']]=_r
except Exception:pass
PHON=json.load(open((GH+'/phon.json') if GH else '/home/claude/app/www/data/phon.json'))
SKV='َُِ';SKX='ڇؙ۪ۜـ';SKM={'ۦ':'ي','ۥ':'و','ں':'ن','۾':'م','ٲ':'ا'};LONGV='اۦۥ'
def logprobs(audio,lead=0.4,riw=0):
    L=int(16000*lead);a=np.concatenate([np.zeros(L,np.float32),audio,np.zeros(L,np.float32)])
    mel=fe(a,padding=0);mel=mel[:,:min(3000,mel.shape[1]//2*2)]
    return sess.run(None,{'mel':mel[None].astype(np.float32),'riwaya':np.array([riw],np.int64)})[0][0]
def greedy(lp,lead=0.4):
    ids=lp.argmax(-1);out=[];prev=0
    for k,i in enumerate(ids):
        if i!=prev and i!=0:out.append((PH[i-1],round(k*0.02-lead,2),round(float(np.exp(lp[k,i])),2)))
        prev=i
    return out
# (0.94) «الدليل اللين»: مع كل حركة قصيرة نُخرج أقوى حركة قصيرة منافسة ونسبة كتلتها في الإطارات f-1..f+2 (q=منافس/(مسموع+منافس)).
# النموذج يغلّب أحياناً الحركة التي يتوقعها من حفظه للنص وهو «نصف سامع» لغيرها (يَوْم قُرئت مائلة إلى يُوم: q≈0.35 مقابل ≈0 في الصحيح).
_VSH=None;_GLD={}
def greedy_alt(lp,lead=0.4):
    global _VSH
    if _VSH is None:
        _VSH=[PH.index(c)+1 for c in 'َُِ'];ix=lambda c:PH.index(c)+1;_GLD.update({ix('و'):ix('ۥ'),ix('ۥ'):ix('و'),ix('ي'):ix('ۦ'),ix('ۦ'):ix('ي')})
    ids=lp.argmax(-1);out=[];al=[];aq=[];prev=0;n=len(ids)
    for k,i in enumerate(ids):
        if i!=prev and i!=0:
            out.append((PH[i-1],round(k*0.02-lead,2),round(float(np.exp(lp[k,i])),2)));a='-';q=0
            if i in _VSH:
                m=np.exp(lp[max(0,k-1):min(n,k+3)][:,_VSH]).sum(0);me=_VSH.index(i);mm=float(m[me]);m[me]=0;j=int(m.argmax());qq=float(m[j]/(mm+m[j]+1e-9))
                if qq>=0.05:a=PH[_VSH[j]-1];q=round(qq,2)
            elif i in _GLD:
                # حرف اللين/المدّ: منافسه نظيره (و↔ۥ ، ي↔ۦ)
                j=_GLD[i];m=np.exp(lp[max(0,k-1):min(n,k+3)][:,[i,j]]).sum(0);qq=float(m[1]/(m[0]+m[1]+1e-9))
                if qq>=0.05:a=PH[j-1];q=round(qq,2)
            al.append(a);aq.append(q)
        prev=i
    return out,''.join(al),aq
def audio(rid,s,tempo=1.0,src=None):
    u=src or ((REC[rid]['ob']+'%03d.ogg'%s) if 'ob' in REC[rid] else (REC[rid]['base']+'%03d.mp3'%s))
    af=[] if tempo==1.0 else ['-af','atempo=%.3f'%tempo]
    p=subprocess.run(['ffmpeg','-loglevel','error','-i',u]+af+['-ar','16000','-ac','1','-f','s16le','-'],capture_output=True)
    return np.frombuffer(p.stdout,'<i2').astype(np.float32)/32768
_T={}
def timing(rid,s):
    if rid not in _T:_T[rid]=json.load(gzip.open(DATA+'/'+REC[rid]['wt']))['s']
    return _T[rid][str(s)]['t']
def units(s):
    # وحدات: حرف (مع عدد تكراره) / حركة قصيرة / مدّ (مع عدد حركاته)
    u=[]
    for ch in s:
        if ch in SKX:continue
        if ch=='ٲ':ch='ا'
        k='V' if ch in SKV else ('L' if ch in LONGV else 'C')
        c=SKM.get(ch,ch) if k=='C' else ch
        if u and u[-1][0]==k and u[-1][1]==c and k!='V':u[-1][2]+=1
        else:u.append([k,c,1])
    return u
def ref_units(words):
    # وحدات المطلوب مع رقم الكلمة وموضع الوحدة (آخر الكلمة أم لا)
    R=[]
    for wi,w in enumerate(words):
        us=units(w);lastC=max((i for i,x in enumerate(us) if x[0]!='V'),default=-1)
        for i,x in enumerate(us):
            fin=i>=lastC
            if R and R[-1][0]==x[0] and R[-1][1]==x[1] and x[0]!='V':R[-1][2]+=x[2];R[-1][4]=1;continue   # إدغام عبر الكلمتين
            R.append([x[0],x[1],x[2],wi,1 if fin else 0])
    return R
def align(H,R):
    # محاذاة تحريرية بين وحدات المسموع H والمطلوب R، تعيد قائمة العمليات
    n,m=len(H),len(R);D=np.zeros((n+1,m+1),np.int32)
    D[:,0]=np.arange(n+1);D[0,:]=np.arange(m+1)
    for i in range(1,n+1):
        h=H[i-1]
        for j in range(1,m+1):
            r=R[j-1];c=0 if (h[0]==r[0] and h[1]==r[1]) else 1
            D[i,j]=min(D[i-1,j-1]+c,D[i-1,j]+1,D[i,j-1]+1)
    ops=[];i,j=n,m
    while i>0 or j>0:
        if i>0 and j>0 and D[i,j]==D[i-1,j-1]+(0 if (H[i-1][0]==R[j-1][0] and H[i-1][1]==R[j-1][1]) else 1):
            ops.append(('=' if (H[i-1][0]==R[j-1][0] and H[i-1][1]==R[j-1][1]) else 'S',H[i-1],R[j-1]));i-=1;j-=1
        elif j>0 and D[i,j]==D[i,j-1]+1:ops.append(('D',None,R[j-1]));j-=1
        else:ops.append(('I',H[i-1],None));i-=1
    return ops[::-1]
import edlib
def decode_long(x,win=20.0,hop=15.0,riw=0):
    # تفريغ تلاوة طويلة بنوافذ متداخلة، والوصل عند أوسع سكتة بين رمزين قرب الحدّ
    SR=16000;n=len(x)/SR;out=[];start=0.0;seam_prev=0.0
    while True:
        end=min(n,start+win);seg=x[int(start*SR):int(end*SR)]
        g=[(c,t+start,p) for c,t,p in greedy(logprobs(seg))]
        last=end>=n-1e-6
        if last:seam=n+1
        else:
            lo,hi=start+hop-2.5,start+hop+2.5;c=[(b[1]-a[1],(a[1]+b[1])/2) for a,b in zip(g,g[1:]) if lo<=a[1] and b[1]<=hi]
            seam=max(c)[1] if c else start+hop
        out+=[y for y in g if seam_prev<=y[1]<seam]
        if last:break
        seam_prev=seam;start=seam-2.5
    return out
def ustr(us):return ''.join(u[1] for u in us)
def galign(H,R):
    # محاذاة شاملة سريعة (edlib) بين وحدات المسموع والمطلوب
    r=edlib.align(ustr(H),ustr(R),task='path');import re
    ops=[];i=j=0
    for n_,op in re.findall(r'(\d+)([=XID])',r['cigar']):
        for _ in range(int(n_)):
            if op=='=':ops.append(('=',H[i],R[j]));i+=1;j+=1
            elif op=='X':ops.append(('S',H[i],R[j]));i+=1;j+=1
            elif op=='I':ops.append(('I',H[i],None));i+=1
            else:ops.append(('D',None,R[j]));j+=1
    return ops
