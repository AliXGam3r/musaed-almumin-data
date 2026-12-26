# تدريب إضافي للنموذج الصوتي على بياناتنا المجهّزة (الإصدار ٤).
# الهدف: أن يسمع التلاوة السريعة (الحدر) وأساليب المعلّم والمجوّد بدقة أعلى، دون أن يفقد أمرين:
#   (أ) السماع المتصل: التطبيق يسمع تلاوة متواصلة فيها وقفات، لا مقطعاً واحداً ينتهي بانتهاء الملف. لذلك نضمّ المقاطع المتتالية
#       (بسكتاتها الحقيقية) في مثال واحد، ونقصّ أول المثال وآخره عند حدود الكلمات كما تفعل نافذة السماع.
#   (ب) الأمانة: أن يكتب ما قيل لا ما «ينبغي» أن يُقال. لذلك نصنع أخطاء حقيقية الصوت ونعطيها ملصقها الصحيح:
#       حذف كلمة/تكرارها/تبديل كلمتين/استبدال كلمة بأخرى، وتقصير المدّ والغنّة والشدّة وإطالة الحركة (بتمديد زمن الصوت نفسه).
import os,sys,json,glob,math,random,time,collections,numpy as np,torch,torch.nn.functional as F
HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
from common import build,PHONEMES,SYM
from units import uer,cer,SKX
import edlib
def raw(x):return ''.join(ch for ch in x if ch not in SKX and ch!=' ')
def xdist(h,r):return edlib.align(raw(h),raw(r))['editDistance']
from safetensors.torch import save_file
DATA=os.environ.get('MU_OUT',HERE+'/data');RUN=os.environ.get('MU_RUN',HERE+'/run');os.makedirs(RUN,exist_ok=True)
A=dict(epochs=6,lr_enc=3e-5,lr_head=3e-4,warm=300,frames=56000,workers=3,p_join=0.6,p_crop=0.3,p_splice=0.15,p_len=0.35,join_max=2300,p_rev=0.25,
       eval_n=0,seed=7,max_steps=0,wd=0.01,max_min=0.0,threads=0,ep0=0,p_vtlp=0.5,p_noise=0.45,p_eq=0.4,rep_style=1.0,rep_hadr=1.0,slow_lo=0.95,p_vow=0.0,rep_ord=1.0,p_lin=0.0,p_con=0.0,rep_usr=1.0)
for k,v in os.environ.items():
    if k.startswith('MU_A_') and k[5:].lower() in A:A[k[5:].lower()]=type(A[k[5:].lower()])(v)
VOW='َُِاۦۥ';LMAP={'َ':'ا','ِ':'ۦ','ُ':'ۥ'};LSET=set('اۦۥ');NAS4=set('نم');NAS3=set('ں۾');LIM=2960
try:NW={k:len(v.split('|')) for k,v in json.load(open(HERE+'/phon.json',encoding='utf8')).items()}
except Exception:NW={}
class Shards:
    def __init__(self,prefix):
        self.M=[];self.items=[];self.rng_of={}
        for jf in sorted(glob.glob(f'{DATA}/{prefix}_*.json')):
            d=json.load(open(jf,encoding='utf8'))['clips']
            if not d:continue
            self.M.append(jf[:-5]+'.mel.npy');k=len(self.M)-1;b=len(self.items)
            for c in d:self.items.append((k,c))
            self.rng_of[k]=(b,len(self.items))
        # المقطع التالي مباشرة في التلاوة (نفس الملف، والكلمة التالية تماماً)
        self.nxt=[-1]*len(self.items)
        for i in range(len(self.items)-1):
            k,c=self.items[i];k2,c2=self.items[i+1]
            if k!=k2:continue
            a1,w1=c['w'][2],c['w'][3];nw=NW.get(f"{c['s']}:{a1}")
            if not nw:continue
            if (c2['w'][0],c2['w'][1])==((a1,w1+1) if w1+1<nw else (a1+1,0)):self.nxt[i]=i+1
        self._mm={}
    def mel(self,k,o):
        # إن وُجدت نسخة «.melT.npy» (مرتّبة بالزمن: إطار بعد إطار) قرأنا منها: المقطع فيها متجاور على القرص، فتبقى القراءة سريعة
        # حتى لو لم تتسع ذاكرة الجهاز لكل البيانات (الترتيب الأصلي يوزّع المقطع الواحد على 80 موضعاً متباعداً في الملف).
        if k not in self._mm:
            t=self.M[k][:-8]+'.melT.npy'
            self._mm[k]=(np.load(t,mmap_mode='r'),1) if os.path.exists(t) else (np.load(self.M[k],mmap_mode='r'),0)
        a,tm=self._mm[k]
        return np.ascontiguousarray(a[o[0]:o[1]].T,dtype=np.float32) if tm else np.array(a[:,o[0]:o[1]],dtype=np.float32)
def tempo_range(role):
    # xhadr: حدر شديد (≈190 كلمة/د) نبطّئه أحياناً ليملأ ما بين 110 و170
    p,lo,hi={'hadr':(0.5,0.92,1.12),'xhadr':(0.7,0.6,1.05),'fast':(0.7,0.95,1.6),'slow':(0.65,0.95,2.0),'style':(0.5,0.95,1.6),'ord':(0.4,0.9,1.25),'usr':(0.5,0.85,1.3)}.get(role,(0.5,0.95,1.3))
    # slow_lo<0.95: نبطّئ أحياناً أيضاً (قراءة متأنّية/تعليمية)؛ لا يُطبّق على الحدر (له مداه)
    return (p,min(lo,A['slow_lo']),hi) if role not in('hadr','xhadr') else (p,lo,hi)
def normalize(r):
    r=np.maximum(r,r.max()-8.0);return (r+4.0)/4.0
def interp(seg,n):
    n=int(n)
    if n==seg.shape[1]:return seg
    return F.interpolate(torch.from_numpy(np.ascontiguousarray(seg,dtype=np.float32))[None],size=n,mode='linear',align_corners=False)[0].numpy()
def word_cuts(wb,T):
    # حدود الكلمات بإطارات الـmel: منتصف المسافة بين آخر صوت في الكلمة وأول صوت في التي بعدها
    n=len(wb);cut=[0]+[int(wb[i][1]+wb[i+1][0]+1) for i in range(n-1)]+[T]
    return [min(T,max(0,x)) for x in cut]
def perturb(m,pw,cut,tk,rng,kmax=2,only=None):
    # خطأ طول مصنوع: نمدّد أو نضغط زمن صوت واحد (مدّ/غنّة/شدّة/حركة) من وسطه، ونكتب في الملصق ما صار يُسمع فعلاً
    c=tk['c'];n=tk['n'];n1=tk['n1'];w=tk['w'];p=tk['p'];f=tk['f'];e=tk['e'];N=len(c)
    nx=[-1]*N;last=-1
    for k in range(N-1,-1,-1):
        nx[k]=last
        if f[k]>=0:last=k
    cand=collections.defaultdict(list)
    for k in range(N):
        if f[k]<0 or n1[k]!=n[k]:continue
        ch=c[k];q=nx[k]
        if ch in LSET:
            if q<0 or k==0 or f[k-1]<0 or c[k-1] not in LMAP or w[k-1]!=w[k]:continue
            a=f[k-1];L=f[q]-a
            if L<5:continue
            ra=a+max(1,math.ceil(0.15*L));rb=a+int(0.65*L)
            if n[k]>=4:cand['Ld'].append((k,ra,rb,L))
            elif n[k]==2:cand['Lu'].append((k,ra,rb,L));cand['Lc'].append((k,ra,rb,L))
        elif ch in LMAP:
            if q!=k+1 or c[q] in LSET or w[q]!=w[k]:continue
            a=f[k];L=f[q]-a
            if L<4 or L>16:continue
            cand['Vu'].append((k,a+1,a+max(2,int(round(0.6*L))),L))
        elif n[k]>=2:
            a=f[k];b=e[k];D=b-a
            if ch in NAS4 and n[k]==4 and D>=6:cand['Nd'].append((k,a+max(1,math.ceil(0.2*D)),b-int(0.15*D),D+2))
            elif ch in NAS3 and n[k]>=3 and D>=5:cand['Nd'].append((k,a+max(1,math.ceil(0.2*D)),b-int(0.15*D),D+2))
            elif n[k]==2 and ch not in NAS4 and ch not in NAS3 and ch!='ء' and D>=3:cand['Cd'].append((k,a+1,b,D+2))
    types=sorted(t for t in cand if only is None or t in only)
    if not types:return m,pw,cut,[]
    picks=[]
    for _ in range(rng.randint(1,kmax)):
        t=rng.choice(types);k,ra,rb,L=rng.choice(cand[t])
        if any(abs(k-x[0])<4 for x in picks):continue
        picks.append((k,t,ra,rb,L))
    picks.sort(key=lambda x:-x[2]);pw=list(pw);edits=[];done=[]
    for k,t,ra,rb,L in picks:
        ch=c[k];nk=n[k]
        # نِسَب واضحة لا لبس فيها (قِسناها على النموذج الأساس: يسمع أغلبها كما نكتبها)
        if t=='Ld':n2=4 if (nk==6 and rng.random()<0.3) else 2;Fq=n2/nk*rng.uniform(0.78,0.95)
        elif t=='Lu':n2=4;Fq=rng.uniform(2.2,2.8)
        elif t=='Lc':n2=0;Fq=rng.uniform(0.38,0.5)
        elif t=='Vu':n2=2;Fq=rng.uniform(2.2,2.8)
        elif t=='Nd':n2=2 if ch in NAS4 else 1;Fq=rng.uniform(0.32,0.42) if ch in NAS4 else rng.uniform(0.3,0.38)
        else:n2=1;Fq=rng.uniform(0.3,0.4)
        a2,b2=2*ra,2*rb;old=b2-a2
        if old<2 or b2>m.shape[1]:continue
        new=int(round(old+(Fq-1)*2*L))
        if new<2:
            new=2
            if (2*L-old+new)/(2*L)>Fq+0.2:continue
        wi=w[k];pos=p[k];s=pw[wi]
        if t=='Vu':
            if pos>=len(s) or s[pos]!=ch:continue
            pw[wi]=s[:pos+1]+LMAP[ch]*2+s[pos+1:]
        else:
            if s[pos:pos+nk]!=ch*nk:continue
            pw[wi]=s[:pos]+ch*n2+s[pos+nk:]
        m=np.concatenate([m[:,:a2],interp(m[:,a2:b2],new),m[:,b2:]],1);edits.append((a2,b2,new));done.append(t)
    if edits:
        def mp(x):
            y=x
            for a2,b2,new in edits:
                if x>=b2:y+=new-(b2-a2)
                elif x>a2:y+=int((x-a2)*(new/(b2-a2)-1))
            return y
        cut=[mp(x) for x in cut]
    return m,pw,cut,done
EMPH=set('صضطظقخغر')
def vowel_swap(m,pw,tk,rng,kmax=2,lo=-0.2,hi=0.8):
    # خطأ حركة مصنوع: نبدّل جسم حركة قصيرة (فتحة/ضمة/كسرة) بجسم حركة أخرى مختلفة من المقطع نفسه (القارئ نفسه)، ونكتب في الملصق
    # الحركة التي صارت تُسمع. المدة لا تتغيّر. جسم الحركة قِسناه: من قبل أول إطار لرمزها بخُمس المسافة إلى الرمز التالي حتى 80% منها
    # (بهذا يسمع النموذج الأساس الحركة الجديدة كما نكتبها في ~85% من المواضع؛ بوسط الحركة فقط 7%).
    # لا نبدّل حركة قبل واو/ياء ساكنة (حرف لين)، ونأخذ البديل من سياق مثله تفخيماً وترقيقاً (فتحة المفخّم غير فتحة المرقّق).
    # الغاية: أن يكتب النموذج الحركة التي يسمعها لا التي يتوقعها من حفظه للنص — وهذا أكثر ما يخطئ فيه القارئ.
    c=tk['c'];n=tk['n'];w=tk['w'];p=tk['p'];f=tk['f'];N=len(c);T=m.shape[1];cand=[]
    for k in range(N-1):
        if c[k] not in LMAP or n[k]!=1 or f[k]<0 or f[k+1]<0 or c[k+1] in LSET or k==0:continue
        if c[k+1] in 'وي' and (k+2>=N or c[k+2] not in LMAP):continue
        a=2*f[k];b=2*f[k+1];L=b-a
        if L<6 or L>36 or b>T:continue
        ra=a+int(round(lo*L));rb=a+max(3,int(round(hi*L)))
        if ra<0 or rb-ra<3:continue
        cand.append((k,ra,rb,c[k-1] in EMPH))
    if len(cand)<2:return m,pw,[]
    m=m.copy();pw=list(pw);done=[];used=set()
    for _ in range(rng.randint(1,kmax)):
        k,a,b,em=rng.choice(cand)
        if any(abs(k-x)<4 for x in used):continue
        ds=[x for x in cand if c[x[0]]!=c[k] and abs(x[0]-k)>=2 and x[0] not in used and x[3]==em and 0.55<=(x[2]-x[1])/(b-a)<=1.8]
        if not ds:continue
        d,da,db,_=rng.choice(ds);wi=w[k];pos=p[k];s_=pw[wi]
        if pos>=len(s_) or s_[pos]!=c[k]:continue
        seg=interp(m[:,da:db],b-a);old=m[:,a:b].copy()
        seg=seg+float(np.clip(old.mean()-seg.mean(),-0.6,0.6))          # نفس الجهارة تقريباً (القيم لوغاريتمية)
        seg[:,-1]=0.5*(seg[:,-1]+old[:,-1])                             # وصل ناعم عند آخره
        m[:,a:b]=seg;pw[wi]=s_[:pos]+c[d]+s_[pos+1:];used.add(k);done.append((c[k],c[d]))
    return m,pw,done
LINV={'و':'ُ','ي':'ِ'}
def lin_cands(tk,T,lo=-0.2,hi=0.8):
    c=tk['c'];n=tk['n'];w=tk['w'];f=tk['f'];N=len(c);tg=[];dn=[]
    for k in range(1,N-2):
        if f[k]<0 or f[k+1]<0 or f[k+2]<0 or f[k-1]<0 or not (w[k-1]==w[k]==w[k+1]):continue
        if c[k+2] in LMAP or c[k+2] in LSET:continue
        Lv=2*(f[k+1]-f[k]);Lw=2*(f[k+2]-f[k+1])
        if Lv<2 or Lw<2 or Lw>44:continue
        ra=2*f[k]+int(round(lo*Lv));rb=2*f[k+1]+max(2,int(round(hi*Lw)))
        if ra<0 or rb>T or rb-ra<8 or rb-ra>64:continue
        if c[k]=='َ' and n[k]==1 and c[k+1] in LINV and n[k+1]==1:tg.append((k,ra,rb,c[k-1] in EMPH))
        elif c[k] in 'ُِ' and n[k]==1 and c[k+1]==LMAP[c[k]] and n[k+1]==2:dn.append((k,ra,rb,c[k-1] in EMPH))
    return tg,dn
def lin_swap(m,pw,tk,rng,lo=-0.2,hi=0.8,only=None):
    # خطأ «اللين» مصنوع: «ـَوْ» تُقرأ «ـُو» و«ـَيْ» تُقرأ «ـِي» (يَوْم→يُوم، نَوْم→نُوم، عَلَيْهِم→عَلِيهِم، بَيْت→بِيت) — من أشيع أخطاء القارئ
    # العادي (لهجته تُميل اللين إلى مدّ). تبديل الحركات (vowel_swap) يستثني ما قبل الواو/الياء الساكنة، فلم يسمع النموذج هذا الخطأ قط.
    # نبدّل جسم (الفتحة + حرف اللين) بجسم (ضمة + واو مدّ) أو (كسرة + ياء مدّ) من المقطع نفسه (القارئ نفسه، وسياق مثله تفخيماً وترقيقاً)،
    # بالمدة نفسها، ونكتب في الملصق ما صار يُسمع. قِسنا النموذج الحالي (g10r1): يسمع البديل كما نكتبه في 88% من 41 موضعاً.
    # القارئ العادي لا يأتي بالخطأ صافياً دائماً (يَوْم بين «يَوْ» و«يُو»)، فنمزج الجسم البديل بالأصل بنسبة ألفا: 70% من المرات ألفا 0.5–1
    # ونكتب الخطأ (النموذج الحالي يسمع الخطأ عند ألفا 0.8 في 85% وعند 0.65 في 63% وعند 0.5 في 27%)، و30% ألفا 0.1–0.3 ونُبقي الملصق
    # الصحيح (ميل خفيف لا يُعدّ خطأ؛ النموذج الحالي يسمعه صحيحاً في 98%) — فيتعلّم أين الحدّ ولا ينبّه على اللين الطبيعي.
    c=tk['c'];w=tk['w'];p=tk['p'];tg,dn=lin_cands(tk,m.shape[1],lo,hi)
    if only is not None:tg=[x for x in tg if x[0]==only]
    if not tg or not dn:return m,pw,[]
    tg=list(tg);rng.shuffle(tg)
    for k,a,b,em in tg:
        v=LINV[c[k+1]];ds=[x for x in dn if c[x[0]]==v and abs(x[0]-k)>=3 and x[3]==em and 0.55<=(x[2]-x[1])/(b-a)<=1.8]
        if not ds:continue
        d,da,db,_=rng.choice(ds);wi=w[k];pos=p[k];s_=pw[wi]
        if s_[pos:pos+2]!=c[k]+c[k+1]:continue
        m=m.copy();pw=list(pw);seg=interp(m[:,da:db],b-a);old=m[:,a:b].copy()
        seg=seg+float(np.clip(old.mean()-seg.mean(),-0.6,0.6));seg[:,-1]=0.5*(seg[:,-1]+old[:,-1]);seg[:,0]=0.5*(seg[:,0]+old[:,0])
        err=rng.random()<0.7;al=rng.uniform(0.5,1.0) if err else rng.uniform(0.1,0.3)
        m[:,a:b]=al*seg+(1-al)*old
        if err:pw[wi]=s_[:pos]+v+LMAP[v]*2+s_[pos+2:]
        return m,pw,[(c[k]+c[k+1],v+LMAP[v]*2 if err else '',round(al,2))]
    return m,pw,[]
# (g16) خطأ «إبدال الحرف» مصنوع: حرف يُنطق حرفاً قريباً منه — أكثر ما يخطئ فيه القارئ العادي بعد الحركات، ولم يكن في التدريب.
# نبدّل جسم المقطع (آخر الصوت السابق + الحرف + حركته القصيرة كلها) بمثله من مقطع آخر للقارئ نفسه في السورة نفسها، حرفه هو الحرف القريب
# وحركته هي الحركة نفسها والصوت الذي قبله هو نفسه، بالمدة والجهارة نفسيهما، ونكتب في الملصق الحرف الذي صار يُسمع.
# قِسنا (scratch/con/con_test2.py، g10r1): يسمعه النموذج كما كُتب 72% (lo=0.8، hi=1.0؛ بلا ما قبل الحرف 29%).
CONF={'س':'صث','ص':'س','ت':'ط','ط':'ت','د':'ض','ض':'دظ','ذ':'ظز','ظ':'ذزض','ز':'ذظ','ث':'س','ك':'ق','ق':'ك','ه':'ح','ح':'ه','ء':'ع','ع':'ء','خ':'غ','غ':'خ'}
def con_sites(tk,T,lo=0.8,hi=1.0):
    c=tk['c'];n=tk['n'];w=tk['w'];f=tk['f'];N=len(c);out=[]
    for k in range(1,N-2):
        if c[k] in LMAP or c[k] in LSET or n[k]!=1 or c[k+1] not in LMAP or n[k+1]!=1 or w[k]!=w[k+1]:continue
        if f[k]<0 or f[k+1]<0 or f[k+2]<0 or f[k-1]<0:continue
        Lp=2*(f[k]-f[k-1]);Lc=2*(f[k+1]-f[k]);Lv=2*(f[k+2]-f[k+1])
        if Lc<2 or Lc>30 or Lv<3 or Lv>30 or Lp<2:continue
        ra=2*f[k]-max(1,int(round(lo*min(Lp,16))));rb=2*f[k+1]+max(2,int(round(hi*Lv)))
        if ra<0 or rb>T or rb-ra<6:continue
        out.append((k,ra,rb,c[k-1]))
    return out
def con_swap(sh,idx,m,pw,tk,rng,tries=8):
    k0=sh.items[idx][0];i0,i1=sh.rng_of[k0];c=tk['c'];tg=[x for x in con_sites(tk,m.shape[1]) if c[x[0]] in CONF]
    if not tg:return m,pw,[]
    rng.shuffle(tg)
    for k,a,b,pv in tg[:3]:
        X=c[k];v=c[k+1];wi=tk['w'][k];pos=tk['p'][k];s_=pw[wi]
        if pos>=len(s_) or s_[pos]!=X:continue
        for _ in range(tries):
            j=rng.randrange(i0,i1);c2=sh.items[j][1];tk2=c2.get('tk')
            if not tk2:continue
            o=c2['o'];c2c=tk2['c']
            ds=[d for d in con_sites(tk2,o[1]-o[0]) if c2c[d[0]] in CONF[X] and c2c[d[0]+1]==v and d[3]==pv and 0.55<=(d[2]-d[1])/(b-a)<=1.8 and (j!=idx or abs(d[0]-k)>=3)]
            if not ds:continue
            dk,da,db,_=rng.choice(ds);seg=interp(np.asarray(sh.mel(k0,(o[0]+da,o[0]+db)),dtype=np.float32),b-a);m=m.copy();pw=list(pw);old=m[:,a:b].copy()
            seg=seg+float(np.clip(old.mean()-seg.mean(),-0.6,0.6));seg[:,-1]=0.5*(seg[:,-1]+old[:,-1]);seg[:,0]=0.5*(seg[:,0]+old[:,0])
            m[:,a:b]=seg;pw[wi]=s_[:pos]+c2c[dk]+s_[pos+1:]
            return m,pw,[(X,c2c[dk])]
    return m,pw,[]
def donor(sh,idx,rng):
    # كلمة من مقطع آخر للقارئ نفسه في السورة نفسها (لاستبدال كلمة بها)
    k=sh.items[idx][0];lo,hi=sh.rng_of[k]
    for _ in range(4):
        j=rng.randrange(lo,hi)
        if j==idx:continue
        c2=sh.items[j][1];pw2=c2['pw'];wb2=c2['wb'];n2=len(pw2)
        if n2<3 or not all(b[0]>=0 for b in wb2):continue
        okv=[bool(x) and x[-1] in VOW for x in pw2];cand=[i for i in range(1,n2-1) if okv[i-1] and okv[i]]
        if not cand:continue
        i=rng.choice(cand);o=c2['o'];cut2=word_cuts(wb2,o[1]-o[0])
        if cut2[i+1]-cut2[i]<8:continue
        return sh.mel(k,(o[0]+cut2[i],o[0]+cut2[i+1])),pw2[i]
    return None
def tok_cut(m,pw,tk,rng,head,tail):
    # قصّ عند حدود الرموز (وسط الكلمة): نافذة السماع المتحركة في التطبيق تبدأ وتنتهي في أي لحظة، لا عند حدود الكلمات
    f=tk['f'];w=tk['w'];p=tk['p'];ok=[k for k in range(len(f)) if f[k]>=0]
    if len(ok)<12:return m,pw
    pw=list(pw);h=len(ok)//2;ak=rng.choice(ok[2:h]) if (head and rng.random()<A['p_crop']) else None;bk=rng.choice(ok[h+1:-1]) if (tail and rng.random()<A['p_crop']) else None
    m0,pw0=m,list(pw)
    if bk is not None:
        wi=w[bk];pw=pw[:wi]+[pw[wi][:p[bk]]];m=m[:,:2*f[bk]]
    if ak is not None:
        wi=w[ak];pw=[pw[wi][p[ak]:]]+pw[wi+1:];m=m[:,max(0,2*f[ak]-4):]
    if m.shape[1]<80 or len(''.join(pw))<6:return m0,pw0
    return m,pw
def part(sh,idx,train,rng,head,tail):
    k,c=sh.items[idx];m=sh.mel(k,c['o']);pw=list(c['pw']);wb=c['wb'];n=len(pw);T=m.shape[1]
    if not train or n<2 or not all(b[0]>=0 for b in wb) or ''.join(pw)!=c['lab']:return m,pw
    cut=word_cuts(wb,T)
    if any(cut[i]>cut[i+1] for i in range(n)):return m,pw
    u=rng.random()
    edited=False
    if c.get('tk') and A['p_lin']>0 and rng.random()<A['p_lin']:
        # خطأ اللين: احتمال مستقل، لأن المقاطع التي فيها لين وبديل صالح قليلة (≈7%)؛ إن طُبّق لم نُضف خطأ مصنوعاً آخر في المقطع نفسه
        m,pw,done=lin_swap(m,pw,c['tk'],rng);edited=bool(done)
    if not edited and c.get('tk') and A['p_con']>0 and rng.random()<A['p_con']:
        m,pw,done=con_swap(sh,idx,m,pw,c['tk'],rng);edited=bool(done)
    if edited:pass
    elif c.get('tk') and u<A['p_len']:
        m,pw,cut,done=perturb(m,pw,cut,c['tk'],rng);edited=bool(done)
    elif c.get('tk') and u<A['p_len']+A['p_vow']:
        m,pw,done=vowel_swap(m,pw,c['tk'],rng);edited=bool(done)
    elif u<A['p_len']+A['p_vow']+A['p_splice'] and n>=4:
        okv=[bool(x) and x[-1] in VOW for x in pw];op=rng.choice(['del','rep','swap','sub']);cand=[i for i in range(1,n-1) if okv[i-1] and okv[i]]
        if op=='swap':cand=[i for i in cand if i+1<n-1 and okv[i+1]]
        if cand:
            i=rng.choice(cand);seg=lambda a,b:m[:,cut[a]:cut[b]];ok=True
            if op=='del':m=np.concatenate([seg(0,i),seg(i+1,n)],1);pw=pw[:i]+pw[i+1:]
            elif op=='rep':m=np.concatenate([seg(0,i+1),seg(i,n)],1);pw=pw[:i+1]+pw[i:]
            elif op=='swap':m=np.concatenate([seg(0,i),seg(i+1,i+2),seg(i,i+1),seg(i+2,n)],1);pw=pw[:i]+[pw[i+1],pw[i]]+pw[i+2:]
            else:
                d=donor(sh,idx,rng)
                if d is not None:m=np.concatenate([seg(0,i),d[0],seg(i+1,n)],1);pw=pw[:i]+[d[1]]+pw[i+1:]
                else:ok=False
            if ok:cut=None
    # قصّ أول المثال وآخره عند حدود الكلمات (كما تبدأ نافذة السماع وتنتهي وسط الكلام)
    if cut is not None and c.get('tk') and not edited and (head or tail) and rng.random()<0.5:
        return tok_cut(m,pw,c['tk'],rng,head,tail)
    if cut is not None and len(pw)>=3:
        if head and rng.random()<A['p_crop']:
            a=rng.randrange(1,len(pw)-1)
            if m.shape[1]-cut[a]>=80:m=m[:,cut[a]:];pw=pw[a:];cut=[x-cut[a] for x in cut[a:]]
        if tail and len(pw)>=3 and rng.random()<A['p_crop']:
            b=rng.randrange(2,len(pw))
            if cut[b]>=80:m=m[:,:cut[b]];pw=pw[:b];cut=cut[:b+1]
    return m,pw
def make(sh,item,mode,rng):
    train=mode=='train';idxs=tuple(item) if isinstance(item,(tuple,list)) else (item,)
    role=sh.items[idxs[0]][1]['role'];lab0=''.join(sh.items[i][1]['lab'] for i in idxs);ms=[];labs=[];tot=0
    ln=[sh.items[i][1]['o'][1]-sh.items[i][1]['o'][0] for i in idxs]
    for q,idx in enumerate(idxs):
        kq,c=sh.items[idx]
        if mode=='pert':
            m=sh.mel(kq,c['o']);pw=list(c['pw'])
            if c.get('tk') and all(b[0]>=0 for b in c['wb']) and ''.join(pw)==c['lab']:m,pw,_,_=perturb(m,pw,word_cuts(c['wb'],m.shape[1]),c['tk'],rng)
        else:m,pw=part(sh,idx,train,rng,q==0,q==len(idxs)-1)
        ms.append(m);labs.append(''.join(pw));tot+=m.shape[1]
        if q<len(idxs)-1:
            # السكتة بين المقطعين: نعيد طولها الحقيقي (المخزَّن منها ٣ث فقط) ونطيلها أحياناً، بتكرار إطارات هادئة من آخر المقطع
            c2=sh.items[idxs[q+1]][1];gap=max(0,2*(c2['fs']-c['fe'])) if ('fe' in c and 'fs' in c2) else 0;ext=0
            if train:
                if gap and rng.random()<0.5:ext+=min(gap,500)
                if rng.random()<0.2 and not c.get('cont'):ext+=rng.randrange(20,200)      # cont: الجزء ينتهي وسط النفَس والتالي يكمله بلا سكتة
            elif gap:ext=min(gap,300)
            ext=min(ext,max(0,2880-tot-sum(ln[q+1:])))
            if ext>0:
                tl=m[:,-min(6,m.shape[1]):];ms.append(tl[:,[rng.randrange(tl.shape[1]) for _ in range(ext)]]);tot+=ext
    m=np.concatenate(ms,1) if len(ms)>1 else ms[0];lab=''.join(labs)
    if not lab or any(ch not in SYM for ch in lab):
        k,c=sh.items[idxs[0]];m=sh.mel(k,c['o']);lab=c['lab'];lab0=lab
    ids=[SYM[ch] for ch in lab];need=len(ids)+sum(1 for a,b in zip(ids,ids[1:]) if a==b)
    if train:
        p,lo,hi=tempo_range(role)
        if rng.random()<p:
            r=rng.uniform(lo,hi);nt=int(round(m.shape[1]/r));nt=min(LIM,max(nt,int(2*1.25*need)+8))
            if nt!=m.shape[1]:m=interp(m,nt)
        if rng.random()<A['p_vtlp']:
            # اختلاف الأصوات (طول المجرى الصوتي يختلف من شخص لآخر): نمطّ أو نضغط محور التردد قليلاً. بيانات التدريب قرّاء محترفون،
            # والمستخدم صوت عادي (رجل، امرأة، فتى) لم يُسمع مثله؛ هذا يقرّب النموذج من تنوّع أصوات الناس دون تغيير ما قيل.
            al=rng.uniform(0.88,1.12);bb=np.arange(80,dtype=np.float32);b0=0.8*79*min(al,1.0)/al
            src=np.where(bb<=b0,bb*al,b0*al+(bb-b0)*(79-b0*al)/(79-b0));i0=np.clip(np.floor(src).astype(np.int64),0,78);fq=(src-i0).astype(np.float32)[:,None]
            m=(m[i0]*(1-fq)+m[i0+1]*fq).astype(np.float32)
        if rng.random()<A['p_eq']:
            # لون الصوت والمايك: صوت المستخدم العادي (ومايك الجوال القريب) أغلظ وأضعف في الوسط من تسجيلات القرّاء. قِسنا تسجيل مستخدم حقيقي:
            # +15..20 dB تحت 300 هرتز و−5..−11 dB بين 1.2 و3.3 كيلوهرتز عن متوسط أصوات التدريب. ميل عام + تضخيم للجهير + نتوء/حفرة ناعمة.
            bb=np.arange(80,dtype=np.float32);cv=rng.uniform(-0.30,0.10)*(bb-30)
            if rng.random()<0.6:cv=cv+rng.uniform(0,14)*np.clip((12-bb)/8,0,1)
            cv=cv+rng.gauss(0,3.5)*np.exp(-0.5*((bb-rng.uniform(15,65))/rng.uniform(5,12))**2)
            m=(m+(np.clip(cv,-18,22)/10)[:,None]).astype(np.float32)
        if rng.random()<A['p_rev']:
            # صدى الغرفة/المسجد: ذيل طاقة يتلاشى بعد كل صوت (كثير من التسجيلات والمستخدمين في أماكن فيها صدى)
            rt=rng.uniform(0.25,1.3);al=10**(-0.06/rt);g=rng.uniform(0.15,1.2);P=np.power(10.0,m);tail=np.empty_like(P);r=np.zeros(80,np.float32)
            for t in range(P.shape[1]):
                tail[:,t]=r;r=al*r+P[:,t]
            m=np.log10(P+g*(1-al)*tail+1e-10).astype(np.float32)
        S=float(np.percentile(m,90))
        if rng.random()<A['p_noise']:   # ضجيج الغرفة/الشارع/المكيّف (مايك الجوال يلتقطه أكثر من الاستوديو)
            snr=rng.uniform(8,35);tilt=rng.uniform(-1.5,0.5);nz=(S-snr/10)+tilt*(np.arange(80)[:,None]/80-0.5)+np.random.default_rng(rng.randrange(2**31)).normal(0,0.12,m.shape).astype(np.float32)
            m=np.log10(np.power(10.0,m)+np.power(10.0,nz)).astype(np.float32)
        if rng.random()<0.5:m=m+rng.uniform(-1.0,0.3)
        if rng.random()<0.15:   # تسجيل ضيّق النطاق (هاتف/تسجيل قديم): نُضعف ما فوق حدّ عشوائي بين ≈1.8 و4.5 كيلوهرتز
            g=np.zeros((80,1),np.float32);g[rng.randrange(40,65):]-=rng.uniform(1.5,5);g[:5]-=rng.uniform(0.0,2);m=m+g
        if rng.random()<0.15:
            w=rng.randrange(2,7);b0=rng.randrange(0,80-w);m=m.copy();m[b0:b0+w]=m.min()
        pa,pb=rng.randrange(20,80),rng.randrange(20,80)
    else:pa=pb=40
    if m.shape[1]>LIM:m=m[:,:LIM]
    pb=max(2,min(pb,3000-m.shape[1]-pa))
    m=np.concatenate([np.full((80,pa),-10.0,np.float32),np.maximum(m,-10.0),np.full((80,pb),-10.0,np.float32)],1)
    if m.shape[1]>3000:m=m[:,:3000]
    if m.shape[1]%2:m=m[:,:-1]
    return normalize(m).astype(np.float32),ids,lab,role,lab0
def plan(sh,mode,rng):
    # أمثلة الدورة: مقطع مفرد، أو سلسلة مقاطع متتالية تُضمّ في مثال واحد
    n=len(sh.items);ln=[sh.items[i][1]['o'][1]-sh.items[i][1]['o'][0] for i in range(n)]
    if mode in('single','pert'):its=[(i,) for i in range(n)]
    else:
        its=[];used=[False]*n
        for i in range(n):
            if used[i]:continue
            ch=[i];used[i]=True;tot=ln[i]
            if mode=='join' or rng.random()<A['p_join']:
                lim=2000 if mode=='join' else rng.randrange(700,A['join_max']+1);j=i
                while sh.nxt[j]>=0 and not used[sh.nxt[j]] and tot+ln[sh.nxt[j]]<=lim and len(ch)<8:
                    j=sh.nxt[j];ch.append(j);used[j]=True;tot+=ln[j]
            if mode!='join' or len(ch)>=2:its.append(tuple(ch))
    if mode=='train' and (A['rep_style']>1 or A['rep_hadr']>1 or A['rep_ord']>1):
        # موازنة الأساليب: المجوّد/المعلّم (style) والحدر قليلان في البيانات، فنكرّر مقاطعهما في الدورة (كل نسخة بتنويع مختلف)
        # و«ord» = أصوات عادية (ناس يقرؤون بميكروفوناتهم بلا تجويد): ساعات قليلة مقابل مئات ساعات القرّاء، فتُكرَّر ليكون لها وزن
        ext=[]
        for ch in its:
            f={'style':A['rep_style'],'hadr':A['rep_hadr'],'xhadr':A['rep_hadr'],'ord':A['rep_ord'],'usr':A['rep_usr']}.get(sh.items[ch[0]][1]['role'],1.0)
            k=int(f)-1+(1 if ((ch[0]*2654435761)%1000)/1000<f-int(f) else 0)
            ext+=[ch]*max(0,k)
        its=its+ext
    if mode!='train' and A['eval_n'] and len(its)>A['eval_n']:
        st=len(its)/A['eval_n'];its=[its[int(k*st)] for k in range(A['eval_n'])]
    return its,[sum(ln[i] for i in ch) for ch in its]
class DS(torch.utils.data.Dataset):
    def __init__(self,sh,batches,mode):self.sh=sh;self.b=batches;self.mode=mode
    def __len__(self):return len(self.b)
    def __getitem__(self,i):
        if self.mode=='train':
            rng=random.Random((torch.initial_seed()+i*7919)%2**31);its=[make(self.sh,j,self.mode,rng) for j in self.b[i]]
        else:its=[make(self.sh,j,self.mode,random.Random(j[0]*13+5)) for j in self.b[i]]
        T=max(x[0].shape[1] for x in its);mel=np.zeros((len(its),80,T),np.float32);fr=[]
        for q,x in enumerate(its):
            t=x[0].shape[1];mel[q,:,:t]=x[0];mel[q,:,t:]=x[0].min();fr.append(t)
        return torch.from_numpy(mel),torch.tensor(fr),[x[1] for x in its],[x[2] for x in its],[x[3] for x in its],[x[4] for x in its]
def batches(sh,budget,mode,rng):
    its,ln=plan(sh,mode,rng);order=sorted(range(len(its)),key=lambda i:ln[i]);out=[];cur=[];mx=0
    for i in order:
        t=min(3000,int(ln[i]*(1.1 if mode=='train' else 1.0))+160)
        if cur and max(mx,t)*(len(cur)+1)>budget:out.append(cur);cur=[];mx=0
        cur.append(its[i]);mx=max(mx,t)
    if cur:out.append(cur)
    if mode=='train':rng.shuffle(out)
    return out
def loader(sh,mode,rng):
    b=batches(sh,A['frames'],mode,rng)
    return torch.utils.data.DataLoader(DS(sh,b,mode),batch_size=None,shuffle=False,num_workers=A['workers'],persistent_workers=False,prefetch_factor=4 if A['workers'] else None)
def greedy_ids(lo,n):
    ids=lo[:n].argmax(-1).tolist();o=[];prev=0
    for i in ids:
        if i!=prev and i!=0:o.append(PHONEMES[i-1])
        prev=i
    return ''.join(o)
class Meter:
    # uer: خطأ الوحدات (بلا عدّ التكرار) · cer: هيكل الحروف · xer: خطأ الرموز كما هي (يحسب طول المدّ والغنّة والشدّة)
    # «الأمانة»: في الأمثلة التي صنعنا فيها خطأ، هل كتب النموذج ما قيل (faith) أم ما في المصحف (auto: صحّح من عنده)؟
    def __init__(self):self.r=[0,0,0,0,0,0];self.np=0;self.faith=0;self.auto=0
    def add(self,h,lab,lab0):
        _,d,n=uer(h,lab);cd,cn=cer(h,lab);dx=xdist(h,lab);r=self.r;r[0]+=d;r[1]+=n;r[2]+=cd;r[3]+=cn;r[4]+=dx;r[5]+=len(raw(lab))
        if lab0!=lab:
            d0=xdist(h,lab0);self.np+=1;self.faith+=dx<d0;self.auto+=d0<dx
    def out(self):
        r=self.r;o={'uer':round(100*r[0]/max(1,r[1]),3),'cer':round(100*r[2]/max(1,r[3]),3),'xer':round(100*r[4]/max(1,r[5]),3),'units':r[1]}
        if self.np:o.update(faith=round(100*self.faith/self.np,1),auto=round(100*self.auto/self.np,1),n=self.np)
        return o
@torch.no_grad()
def evaluate(model,sh,dev,mode='single'):
    model.eval();M=Meter();rng=random.Random(0)
    for mel,fr,ids,labs,roles,labs0 in loader(sh,mode,rng):
        mel=mel.to(dev);fr=fr.to(dev)
        with torch.autocast('cuda',dtype=torch.float16,enabled=dev=='cuda'):
            lo=model(mel,frames=fr,riwaya=torch.zeros(len(fr),dtype=torch.long,device=dev))['phonemes']
        lo=lo.float().cpu();nf=((fr+1)//2).cpu().tolist()
        for q in range(len(labs)):M.add(greedy_ids(lo[q],nf[q]),labs[q],labs0[q])
    return M.out()
def evalall(model,va,dev):
    ev={}
    for k,v in va.items():
        ev[k]=evaluate(model,v,dev,'single')
        if any(x>=0 for x in v.nxt):ev[k+'+J']=evaluate(model,v,dev,'join')
        if any(c.get('tk') for _,c in v.items):ev[k+'+P']=evaluate(model,v,dev,'pert')
    return ev
def brief(ev):
    o=[]
    for k,x in ev.items():
        t=f"{k} x{x['xer']:.2f} c{x['cer']:.2f}"
        if 'faith' in x:t+=f" أمانة{x['faith']:.0f}/تصحيح{x['auto']:.0f}"
        o.append(t)
    return ' | '.join(o)
def score(ev):
    v=[x['cer']+x['xer'] for x in ev.values() if x['units']];return sum(v)/max(1,len(v))
def main():
    sd=A['seed']+1000*A['ep0'];torch.manual_seed(sd);rng=random.Random(sd);dev='cuda' if torch.cuda.is_available() else 'cpu'
    if A['threads']:torch.set_num_threads(A['threads'])
    tr=Shards('train');va={k:Shards(k) for k in sorted({os.path.basename(f).split('_')[0] for f in glob.glob(DATA+'/val*_*.json')})};va={k:v for k,v in va.items() if v.items}
    hrs=sum(c['dur'] for _,c in tr.items)/3600;adj=sum(1 for x in tr.nxt if x>=0);tkn=sum(1 for _,c in tr.items if c.get('tk'))
    print(f'train clips {len(tr.items)} = {hrs:.1f} h · متتالية {adj} · بمواضع رموز {tkn} | val',{k:len(v.items) for k,v in va.items()},'| args',A,flush=True)
    model=build(os.environ.get('MU_W',HERE+'/base/model.safetensors')).to(dev)
    for n,p in model.named_parameters():p.requires_grad=n.startswith('enc.') or n.startswith('heads.phonemes')
    opt=torch.optim.AdamW([{'params':[p for n,p in model.named_parameters() if n.startswith('enc.')],'lr':A['lr_enc']},{'params':list(model.heads['phonemes'].parameters()),'lr':A['lr_head']}],weight_decay=A['wd'])
    nb=len(batches(tr,A['frames'],'train',random.Random(1)));total=A['max_steps'] or nb*A['epochs'];base=[g['lr'] for g in opt.param_groups]
    T0=[time.time()]
    def lr_at(s):
        # تسخين ثم هبوط تدريجي؛ عند تحديد زمن للتدريب (أجهزة بلا كرت شاشة) يهبط بحسب الزمن المنقضي لا عدد الخطوات
        if s<A['warm']:return (s+1)/A['warm']
        pr=(time.time()-T0[0])/(A['max_min']*60) if A['max_min'] else (s-A['warm'])/max(1,total-A['warm'])
        return 0.1+0.9*0.5*(1+math.cos(math.pi*min(1.0,pr)))
    scaler=torch.amp.GradScaler('cuda',enabled=dev=='cuda');log=open(RUN+'/train_log.jsonl','a')
    ev0=evalall(model,va,dev)
    print('قبل التدريب:',brief(ev0),flush=True);log.write(json.dumps({'epoch':0,'val':ev0},ensure_ascii=False)+'\n');log.flush()
    best=score(ev0);save_file(model.state_dict(),RUN+'/best.safetensors');json.dump({'epoch':0,'val':ev0},open(RUN+'/best.json','w'),ensure_ascii=False);step=A['ep0']*nb;t0=time.time();T0[0]=t0;stop=False
    if A['ep0']:print(f"استئناف بعد الدورة {A['ep0']} (الخطوة {step})",flush=True)
    for ep in range(A['ep0']+1,A['epochs']+1):
        model.train();ls=0;ln=0
        for mel,fr,ids,labs,roles,_ in loader(tr,'train',rng):
            mel=mel.to(dev,non_blocking=True);fr=fr.to(dev)
            for g,b in zip(opt.param_groups,base):g['lr']=b*lr_at(step)
            with torch.autocast('cuda',dtype=torch.float16,enabled=dev=='cuda'):
                lo=model(mel,frames=fr,riwaya=torch.zeros(len(fr),dtype=torch.long,device=dev))['phonemes']
            lp=lo.float().log_softmax(-1).transpose(0,1);tl=torch.tensor([len(x) for x in ids],device=dev);tg=torch.tensor([y for x in ids for y in x],device=dev)
            loss=F.ctc_loss(lp,tg,(fr+1)//2,tl,blank=0,zero_infinity=True)
            opt.zero_grad(set_to_none=True);scaler.scale(loss).backward();scaler.unscale_(opt);torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1.0);scaler.step(opt);scaler.update()
            ls+=float(loss.detach());ln+=1;step+=1
            if step%100==0:print(f'  ep {ep} step {step}/{total} loss {ls/ln:.4f} lr {opt.param_groups[0]["lr"]:.2e} {time.time()-t0:.0f}s',flush=True)
            if A['max_steps'] and step>=A['max_steps']:break
            if A['max_min'] and time.time()-t0>A['max_min']*60:stop=True;print('  انتهى الوقت المحدد للتدريب',flush=True);break
        ev=evalall(model,va,dev);sc=score(ev)
        print(f'بعد الدورة {ep}: loss {ls/max(1,ln):.4f} |',brief(ev),f'| score {sc:.3f} (best {best:.3f}) | {time.time()-t0:.0f}s',flush=True)
        log.write(json.dumps({'epoch':ep,'loss':ls/max(1,ln),'val':ev,'score':sc},ensure_ascii=False)+'\n');log.flush()
        save_file(model.state_dict(),RUN+f'/ep{ep}.safetensors')
        if sc<best:best=sc;save_file(model.state_dict(),RUN+'/best.safetensors');json.dump({'epoch':ep,'val':ev},open(RUN+'/best.json','w'),ensure_ascii=False)
        if (A['max_steps'] and step>=A['max_steps']) or stop:break
    print('DONE best',best,flush=True)
if __name__=='__main__':main()
