# تجهيز تسجيلات مستخدم التطبيق (زر «حفظ التسجيل»: ملف wav + ملف json) بصيغة التدريب، بدور «ord» (قارئ عادي) أو MU_ROLE=usr (صاحب التطبيق).
# خصوصية: يعمل محلياً فقط. المخرجات (بصمة mel + الوسم) لا تُرفع إلى GitHub ولا إلى خادم التطبيق؛ تُنقل بإذن صاحبها إلى Google Drive خاصته للتدريب على Colab.
#   MU_W=<أوزان نموذج المحاذاة> MU_OUT=<مجلد المخرجات> python3 -I prep_user.py <rid مثل u1> <اسم الملف الناتج> <session.wav> <session.json> [آيات إضافية بعد آخر موضع=2]
# الطريقة (مثل prep_cv.py للأصوات العادية، لكن لتسجيل طويل):
#   (١) نقسّم التسجيل إلى أنفاس عند السكتات، (٢) نطابق ما سمعه النموذج في كل نفَس مع كلمات المقطع المقروء (من أول موضع إلى آخر موضع في ملف الجلسة)،
#   (٣) نبني وسم النفَس من نطق كلماته المجوَّد مع اختيارات القراءة العادية (cvlab) ونقرأ من مسار المحاذاة ما قيل فعلاً، (٤) نرفض النفَس الذي لا يطابق
#   (إعادة، تلعثم، خطأ في الكلمات) فلا يدخل التدريب. ما يُقبل هو القراءة الصحيحة المتصلة فقط.
import os,sys,json,wave,collections,numpy as np,edlib
HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
import cvlab
from align import SYM,WILD
from modeling import PHONEMES
from prep import raw_mel,lp_of,greedy_str,tok_layout,save
from units import uer
import prep_cv
from prep_cv import attrs,PM,PHON,UTH
CFG={'sc':-1.6,'uer':0.32,'maxdur':22.0,'mind':0.8,'gap':0.30,'match':0.34}
def dd(s):
    o=[]
    for ch in s:
        if not o or o[-1]!=ch:o.append(ch)
    return ''.join(o)
def skel(s):return dd(''.join(PM.get(c,c) for c in s if c not in 'َُِڇ'))
def breaths(x):
    # حدود الأنفاس بالطاقة: سكتة ≥ gap ثانية تفصل؛ النفَس الأطول من maxdur يُقسم عند أهدأ موضع قرب منتصفه
    fr=x[:len(x)//320*320].reshape(-1,320);en=np.sqrt((fr**2).mean(1)+1e-12);db=20*np.log10(en/np.percentile(en,95));sp=db>-28.0
    segs=[];i=0;n=len(sp);g=int(CFG['gap']*50)
    while i<n:
        if not sp[i]:i+=1;continue
        j=i;last=i
        while j<n and j-last<=g:
            if sp[j]:last=j
            j+=1
        segs.append([max(0,i-8),min(n,last+12)]);i=j
    out=[]
    for a,b in segs:
        st=[(a,b)]
        while st:
            a0,b0=st.pop()
            if (b0-a0)/50<=CFG['maxdur']:out.append((a0,b0));continue
            m0=a0+(b0-a0)//3;m1=b0-(b0-a0)//3;sm=np.convolve(db[m0:m1],np.ones(5)/5,'same');c=m0+int(sm.argmin());st.append((c,b0));st.append((a0,c))
    return sorted(o for o in out if (o[1]-o[0])/50>=CFG['mind'])
def passage(first,last,extra):
    # كلمات المقطع: من أول آية قُرئت إلى آخر آية (+ آيات إضافية احتياطاً)، بترتيب المصحف، عبر السور إن لزم
    W=[]
    for s in range(first['s'],last['s']+1):
        a=1
        while f'{s}:{a}' in PHON:
            ok=(s>first['s'] or a>=first['a']) and (s<last['s'] or a<=last['a']+extra)
            if ok:
                for wi,(pw,u) in enumerate(zip(PHON[f'{s}:{a}'].split('|'),UTH[f'{s}:{a}'])):W.append({'s':s,'a':a,'wi':wi,'pw':pw,'u':u,'sk':skel(pw)})
            a+=1
    return W
def cut_out(segs,cuts):
    # نحذف من كل نفَس النوافذ الممنوعة (بالثواني) ونبقي الأجزاء الباقية إن كانت بطول كافٍ
    out=[]
    for a,b in segs:
        parts=[(a,b)]
        for c0,c1 in cuts:
            f0,f1=int(c0*50),int(c1*50)+1;nx=[]
            for x0,x1 in parts:
                if f1<=x0 or f0>=x1:nx.append((x0,x1));continue
                if f0-x0>0:nx.append((x0,f0))
                if x1-f1>0:nx.append((f1,x1))
            parts=nx
        out+=[(x0,x1) for x0,x1 in parts if (x1-x0)/50>=CFG['mind']]
    return sorted(out)
def main(rid,name,wavp,jsonp,extra=2,cuts=None,write=True):
    w=wave.open(wavp,'rb');assert w.getframerate()==16000 and w.getnchannels()==1 and w.getsampwidth()==2,'المتوقع wav أحادي 16 كيلو'
    x=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(np.float32)/32768;w.close()
    J=json.load(open(jsonp,encoding='utf8'));W=passage(J['first'],J['last'],extra);st=collections.Counter();clips=[];ptr=0
    off=[0]
    for q in W:off.append(off[-1]+len(q['sk']))
    S=''.join(q['sk'] for q in W)
    BR=breaths(x)
    if cuts:n0=len(BR);BR=cut_out(BR,cuts);st['cut_parts']=len(BR)-n0
    for a,b in BR:
        seg=x[a*320:b*320];LP=lp_of(seg);heard0=greedy_str(LP);hs=skel(heard0);st['seg']+=1
        if len(hs)<4:st['short']+=1;continue
        # البحث حول الموضع المتوقع أولاً (يسمح بإعادة إلى الوراء وبقفزة إلى الأمام)، ثم في المقطع كله
        best=None
        for lo,hi in ((max(0,ptr-30),min(len(W),ptr+60)),(0,len(W))):
            r=edlib.align(hs,S[off[lo]:off[hi]],mode='HW',task='locations')
            if r['editDistance']>=0 and r['locations']:
                d=r['editDistance']/max(1,len(hs))
                if best is None or d<best[0]-0.05:best=(d,off[lo]+r['locations'][0][0],off[lo]+r['locations'][0][1])
            if best and best[0]<=0.2:break
        if best is None or best[0]>CFG['match']:st['no_match']+=1;continue
        c0,c1=best[1],best[2]
        ws=[i for i in range(len(W)) if min(c1+1,off[i+1])-max(c0,off[i])>=0.5*max(1,len(W[i]['sk']))]
        if len(ws)<2:st['one_word']+=1;continue
        u0,u1=ws[0],ws[-1];pw0=[W[i]['pw'] for i in range(u0,u1+1)]
        if any(not p for p in pw0) or any(ch not in SYM for p in pw0 for ch in p):st['sym_skip']+=1;continue
        at=[attrs(W[i]['u']) for i in range(u0,u1+1)];toks=cvlab.build(pw0,at,SYM,WILD,True)
        if len(LP)<len(toks)+3:st['short']+=1;continue
        path,_=cvlab.viterbi(LP,toks);pw,wb,info=cvlab.label(toks,path,LP,PHONEMES);lab=''.join(pw)
        if len(lab)<6 or any(not p for p in pw):st['empty_word']+=1;continue
        real=[f_ for f_,sx in enumerate(path) if sx%2==1 and toks[sx//2]['s']>=0]
        if not real:st['no_speech']+=1;continue
        fs=max(0,real[0]-15);fe=min(len(LP),real[-1]+25);heard=greedy_str(LP[fs:fe]);r,_,_=uer(heard,lab)
        rec={'rid':rid,'s':W[u0]['s'],'w':[W[u0]['a'],W[u0]['wi'],W[u1]['a'],W[u1]['wi']],'dur':round((fe-fs)/50,2),'uer':round(r,3),'lab':lab,'pw':pw,
             'wb':[[b0-fs,b1-fs] if b0>=0 else [-1,-1] for b0,b1 in wb],'sc':round(info['sc'],3),'heard':heard,'role':os.environ.get('MU_ROLE','ord'),'dia':1,'u':[u0,u1],'izh':[info['izh'],info['izh_n']],
             'fin':[info['fin_drop'],info['fin_n']],'hz':info['hz_drop'],'vd':[info.get('v_diff',0),info.get('v_n',0)],'fs':int(fs),'fe':int(fe),'ref':'|'.join(pw0),'t0':round(a/50,2),'src':os.path.basename(wavp)}
        if info['sc']<CFG['sc'] or r>CFG['uer']:
            st['rej']+=1;rec['mel']=None;clips.append(rec);continue
        rec['mel']=raw_mel(seg[fs*320:fe*320])[:, :2*(fe-fs)].astype(np.float16)
        em=collections.OrderedDict()
        for f_,sx in enumerate(path):
            if sx%2==1 and toks[sx//2]['s']>=0:
                q=sx//2
                if q not in em:em[q]=[f_,f_]
                em[q][1]=f_
        lay=tok_layout(pw);pos=list(em.values())
        if len(lay)==len(pos):
            rec['tk']={'c':''.join(l[1] for l in lay),'n':[l[2] for l in lay],'n1':[l[3] for l in lay],'w':[l[0] for l in lay],'p':[l[4] for l in lay],'f':[int(p[0]-fs) for p in pos],'e':[int(p[1]-fs) for p in pos]}
        else:st['tk_miss']+=1
        st['ok']+=1;st['sec']+=(fe-fs)/50;st['words']+=len(pw);clips.append(rec);ptr=u1+1
    if write:save(clips,name)
    print(f"{name}: مدة {len(x)/16000:.0f}ث · أنفاس {st['seg']} · مقبول {st['ok']} ({st['sec']:.0f}ث، {st['words']} كلمة) · مرفوض {st['rej']} · بلا مطابقة {st['no_match']} · أخرى { {k:v for k,v in st.items() if k not in('seg','ok','sec','words','rej','no_match')} }",flush=True)
    return clips,st
if __name__=='__main__':
    a=sys.argv;main(a[1],a[2],a[3],a[4],int(a[5]) if len(a)>5 else 2)
