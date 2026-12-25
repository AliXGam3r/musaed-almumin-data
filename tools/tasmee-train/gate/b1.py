# قياس على مستوى النموذج: نسبة خطأ الحروف والحركات والمدود في تلاوة صحيحة كاملة لسورة، حسب القارئ والسرعة
import sys,json,collections,time,numpy as np
import os;sys.path.insert(0,os.environ.get('MU_GATE_HOME') or '/home/claude/tasmee/bench')
from lib import *
NAY={}
def surah_words(s):
    W=[];a=1
    while f'{s}:{a}' in PHON:
        ws=PHON[f'{s}:{a}'].split('|');W+=[(w,a,i==len(ws)-1) for i,w in enumerate(ws)];a+=1
    return W
def run(rid,s,tempo=1.0,verbose=0,x=None,dec=None):
    if x is None:x=audio(rid,s,tempo)
    dur=len(x)/16000
    if dec is None:dec=decode_long(x)
    W=surah_words(s);hs=''.join(c for c,_,_ in dec)
    # البسملة في أول الملف (غير الفاتحة والتوبة) تُضاف للمطلوب
    words=[w for w,_,_ in W]
    if s not in(1,9):words=PHON['1:1'].split('|')+words
    H=units(hs);best=None
    # الاستعاذة قبل البسملة اختيارية: نجرّب المطلوب معها وبدونها ونأخذ الأقرب
    IST='ءَعُۥۥذُ|بِللَااهِ|مِنَ|ششَيطَاانِ|ررَجِۦۦم'.split('|')
    for pre in ([],IST):
        R_=ref_units(pre+words);o_=galign(H,R_);c_=sum(1 for x in o_ if x[0]!='=')
        if best is None or c_<best[0]:best=(c_,o_,pre)
    ops=best[1];words=best[2]+words
    # كلام قبل أول المطلوب أو بعد آخره (مقدمة، صدق الله العظيم): لا يُحسب
    k0=0
    while k0<len(ops) and ops[k0][0]=='I':k0+=1
    k1=len(ops)
    while k1>k0 and ops[k1-1][0]=='I':k1-=1
    ops=ops[k0:k1]
    C=collections.Counter();ex=[];werr=collections.defaultdict(int);wlen=collections.defaultdict(int)
    refs=[r_ for _,_,r_ in ops if r_ is not None];ri=-1
    for op,h,r in ops:
        k=(r or h)[0]
        if r is not None:
            ri+=1
            C['ref_'+k]+=1
            if k=='C':wlen[r[3]]+=1
            if r[0]=='V' and r[4]:C['ref_Vfin']+=1
        if op=='=':
            if k=='L':
                C['L_ok']+=1
                if h[2]<=1 and r[2]>=2:C['L_short']+=1
                # أحكام التجويد التي يصدرها التطبيق تعتمد على عدد التكرار: نقيس الإنذار الكاذب المتوقع في تلاوة صحيحة
                nx=refs[ri+1] if ri+1<len(refs) else None
                if r[2]>=6 or (r[2]>=4 and nx is not None and nx[1]=='ء' and nx[3]==r[3]):   # اللازم والمتّصل فقط (كما يحكم التطبيق)؛ المنفصل والعارض فيهما أوجه
                    C['M4']+=1
                    if h[2]<=2:C['M4_short']+=1
            elif k=='C':
                if r[1] in 'نم' and r[2]>=3:
                    C['GH']+=1
                    if h[2]<=(2 if r[2]>=4 else 1):C['GH_short']+=1
                elif r[2]>=2:
                    C['SH']+=1
                    if h[2]<2:C['SH_miss']+=1
                elif r[2]==1 and not r[4]:
                    C['S1']+=1
                    if h[2]>=2:C['S1_extra']+=1
            continue
        if r is not None and r[0]=='V' and r[4]:C['Vfin_'+op]+=1;continue
        C[k+'_'+op]+=1
        if r is not None and k=='C':werr[r[3]]+=1
        if verbose and len(ex)<verbose and k=='C':ex.append((op,h and h[1],r and r[1],words[r[3]] if r else ''))
    refC=C['ref_C'];refV=C['ref_V']-C['ref_Vfin'];refL=C['ref_L'];nw=len(words)
    badw=sum(1 for w,e in werr.items() if e>int(wlen[w]*0.34))
    voiced=dur
    res={'rid':rid,'name':REC[rid]['name'],'style':REC[rid]['style'],'s':s,'tempo':tempo,'words':nw,'sec':round(dur),'wpm':round(nw/dur*60),
         'cons_err%':round(100*(C['C_S']+C['C_D']+C['C_I'])/max(1,refC),2),'C_sub':C['C_S'],'C_del':C['C_D'],'C_ins':C['C_I'],
         'vowel_err%':round(100*(C['V_S']+C['V_D']+C['V_I'])/max(1,refV),2),'V_sub':C['V_S'],'V_del':C['V_D'],'V_ins':C['V_I'],
         'madd_miss%':round(100*(C['L_D']+C['L_S'])/max(1,refL),2),'madd_short%':round(100*C['M4_short']/max(1,C['M4']),2),'ghunna_short%':round(100*C['GH_short']/max(1,C['GH']),2),'shadda_miss%':round(100*C['SH_miss']/max(1,C['SH']),2),'shadda_extra%':round(100*C['S1_extra']/max(1,C['S1']),2),'n_m4':C['M4'],'n_gh':C['GH'],'n_sh':C['SH'],'L_ins':C['L_I'],'words_any_cons_err%':round(100*len(werr)/nw,1),'words_bad%':round(100*badw/nw,1)}
    return res,ex,dec
if __name__=='__main__':
    rid=sys.argv[1];s=int(sys.argv[2]);tempo=float(sys.argv[3]) if len(sys.argv)>3 else 1.0
    t=time.time();r,ex,_=run(rid,s,tempo,verbose=14);print(json.dumps(r,ensure_ascii=False));print('time',round(time.time()-t))
    for e in ex:print('  ',e)
