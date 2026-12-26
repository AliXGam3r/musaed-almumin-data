# تجهيز «الأصوات العادية»: مقاطع Common Voice العربية (رخصة CC0) التي نصّها آيات — ناس عاديون يقرؤون بميكروفوناتهم بلا تجويد.
# لماذا: قرّاء التدريب محترفون؛ قِسنا النموذج على هذه المقاطع فأخطأ في 13% من الحروف (مقابل 1% على القرّاء)، وزيادة تلاوات القرّاء لم تغيّر ذلك.
# لكل مقطع: (١) نطابق جملته مع كلمات المصحف، (٢) نبني من نطقها المجوَّد سلسلة رموز فيها اختيارات القراءة العادية (cvlab.py)،
# (٣) نحاذيها مع ما يسمعه النموذج ونقرأ من المسار ما قيل فعلاً، (٤) نحفظ بصمته الصوتية (mel) ووسمه بنفس صيغة prep.py وبدور «ord».
#   python prep_cv.py <split: train|validation|test> <رقم الملف 0..7> <بادئة الاسم: train|valord>
# MU_KIND=rq : المصدر «Quranic Audio Dataset» (RetaSy/quranic_audio_dataset، رخصة CC BY 4.0 — يُذكر المصدر): ≈6800 تلاوة لقصار السور من ≈1300 متطوّع
#   غير عربي بجوّالاتهم (3 ملفات: train 0..2). نصّ الآية في العمود Aya، والقارئ reciter_id، والتصنيف البشري final_label (لقلّة منها).
#   نستبعد ما صُنّف خارج المطلوب أو خاطئ النطق، والباقي يمرّ بالمصفاة نفسها (المطابقة مع ما يسمعه النموذج).
import os,sys,json,re,io,subprocess,time,collections,urllib.request,numpy as np,edlib
HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
import pyarrow.parquet as pq
import cvlab
from align import SYM,WILD
from modeling import PHONEMES
from prep import raw_mel,lp_of,greedy_str,tok_layout,save,OUT
from units import uer
KIND=os.environ.get('MU_KIND','cv')
SRC=os.environ.get('MU_CV','https://huggingface.co/datasets/RetaSy/quranic_audio_dataset/resolve/main/data' if KIND=='rq' else 'https://huggingface.co/datasets/fixie-ai/common_voice_17_0/resolve/main/ar')
RQ_BAD=('not_related_quran','not_match_aya','multiple_aya','in_complete','in_correct')
PHON=json.load(open(HERE+'/phon.json',encoding='utf8'));UTH=json.load(open(HERE+'/uthmani_words.json',encoding='utf8'))
DIA=re.compile('[\u064b-\u065f\u0670\u06d6-\u06ed\u0640\u08f0-\u08ff]')
TAN=re.compile('[\u064b\u064c\u064d\u08f0\u08f1\u08f2]')
def nrm(w):
    # هيكل للمطابقة فقط بين الرسم الإملائي (جمل Common Voice) والرسم العثماني: بلا تشكيل ولا همزات ولا حروف علّة، والتاء المربوطة هاء،
    # واللامات المتتالية لام واحدة («الليل» إملائياً بلامين وفي المصحف بلام مشدّدة)
    w=DIA.sub('',w);w=re.sub('[^\u0621-\u064a\u0671]','',w);w=w.replace('ة','ه');w=re.sub('[اأإآٱءؤئويى]','',w)
    return re.sub('ل+','ل',w)
def dd(s):return re.sub(r'(.)\1+',r'\1',s)
AR=re.compile('[\u0621-\u064a]')
SUN='تثدذرزسشصضطظلن'
def letters(sent):
    # حروف الجملة بتقريب نطقها (مع حروف المدّ) لمقارنتها بنطق الموضع المرشَّح: يميّز «قال ربِّ» من «قُل ربِّ»، ويردّ جملة ليست من القرآن طابق هيكلها آية
    out=[]
    for w in sent.split():
        tn=bool(TAN.search(w));w=DIA.sub('',w);w=w.replace('آ','ءا');w=re.sub('[أإؤئ]','ء',w);w=re.sub('[^\u0621-\u064a]','',w)
        if not w:continue
        if w.endswith('لله') and len(w)<=6:out.append(w[:-3].lstrip('ا')+'لاه');continue
        for pre in ('','و','ف','ب','ك','ل','ول','فل','وب','فب','وك'):
            if w.startswith(pre+'ال') and len(w)>len(pre)+3:
                r=w[len(pre)+2:];w=pre+('' if r[0] in SUN and not re.match('(ذي|تي|ذين|ذان|تان|لاتي|لاءي|لذ)',r) else 'ل')+r;break
            if w.startswith(pre+'لل') and pre in('','و','ف') and len(w)>len(pre)+3 and w!=pre+'لله':
                r=w[len(pre)+2:];w=pre+'ل'+('' if r[0] in SUN else 'ل')+r;break
        if w.endswith('وا') and len(w)>3:w=w[:-1]
        if w.endswith('ى'):w=w[:-1]+'ا'
        w=w.replace('ى','ا')
        if w.endswith('ة'):w=w[:-1]+'ت'
        if tn:w=(w[:-1] if w.endswith('ا') and len(w)>2 else w)+'ن'
        if w[0]=='ا' and len(w)>2:w=w[1:]
        out.append(w)
    return dd(''.join(out))
PM={'ۦ':'ي','ۥ':'و','ں':'ن','۾':'م','ٲ':'ا'}
def pskel(pw):return dd(''.join(PM.get(c,c) for c in ''.join(pw) if c not in 'َُِڇ'))
# فهرس: هيكل كل كلمة عثمانية ← مواضعها (الكلمات القصيرة في فهرس احتياطي)
AY={};IDX=collections.defaultdict(list);IDX2=collections.defaultdict(list)
for k,ws in UTH.items():
    n=[nrm(w) for w in ws];AY[k]=n
    for i,x in enumerate(n):
        if len(x)>=3:IDX[x].append((k,i))
        elif len(x)==2:IDX2[x].append((k,i))
def find(sent):
    words=[w for w in sent.split() if AR.search(w)];sw=[nrm(w) for w in words]
    if len(sw)<2:return None
    S=''.join(sw)
    if len(S)<4:return None
    i=max(range(len(sw)),key=lambda q:len(sw[q]));anc=sw[i]
    cands=IDX.get(anc,[]) if len(anc)>=3 else (IDX2.get(anc,[]) if len(anc)==2 else [])
    L=''.join(sw[:i]);R=''.join(sw[i+1:]);le=0
    while le<i and sw[le]=='':le+=1
    te=0
    while te<len(sw)-1-i and sw[len(sw)-1-te]=='':te+=1
    lt=letters(sent);best=None
    for k,j in cands:
        n=AY[k];a=j;acc=''
        while len(acc)<len(L) and a>0:a-=1;acc=n[a]+acc
        if acc!=L:continue
        q=le
        while q>0 and a>0 and n[a-1]=='':a-=1;q-=1
        b=j;acc2=''
        while len(acc2)<len(R) and b<len(n)-1:b+=1;acc2=acc2+n[b]
        if acc2!=R:continue
        q=te
        while q>0 and b<len(n)-1 and n[b+1]=='':b+=1;q-=1
        if abs((b-a+1)-len(sw))>2:continue
        ps=pskel(PHON[k].split('|')[a:b+1]);d=edlib.align(lt,ps)['editDistance']/max(1,max(len(lt),len(ps)))
        if best is None or d<best[0]:best=(d,k,a,b)
        if d==0:break
    if best is None or best[0]>0.23:return None
    return best[1],best[2],best[3]
def attrs(u):
    # خصائص الكلمة من رسمها العثماني: تنوين، تنوين فتح، نون ساكنة في آخرها، تاء مربوطة، همزة وصل في أولها
    b=re.sub('[^\u0621-\u064a\u0671]','',u);tan=bool(TAN.search(u));fath=bool(re.search('[\u064b\u08f0]',u))
    last=u.rstrip('\u06d6\u06d7\u06d8\u06d9\u06da\u06db\u06dc\u06de\u06e9 ')
    ns=(not tan) and b.endswith('ن') and not re.search('ن[\u064e\u064f\u0650\u0651]+[\u0670\u06e5\u06e6\u0653]*$',last)
    return {'tan':tan,'fath':fath,'ns':ns,'tam':b.endswith('ة'),'hw':b.startswith('ٱ')}
def dec(b):
    r=subprocess.run(['ffmpeg','-loglevel','error','-i','pipe:0','-f','s16le','-ar','16000','-ac','1','pipe:1'],input=b,capture_output=True)
    return np.frombuffer(r.stdout,'<i2').astype(np.float32)/32768
CFG={'sc':-1.6,'uer':0.32,'minw':2,'maxdur':22.0}
def process(row,st):
    s=row['sentence'];f=find(s)
    if not f:st['no_match']+=1;return None
    k,u0,u1=f;pw0=PHON[k].split('|')[u0:u1+1]
    if any(not w for w in pw0) or any(ch not in SYM for w in pw0 for ch in w):st['sym_skip']+=1;return None
    x=dec(row['audio']['bytes'])
    if len(x)<16000*0.8 or len(x)>16000*CFG['maxdur']:st['dur_skip']+=1;return None
    LP=lp_of(x);at=[attrs(u) for u in UTH[k][u0:u1+1]]
    words=s.split();dia=sum(1 for w in words if DIA.search(w))>=0.5*len(words)
    toks=cvlab.build(pw0,at,SYM,WILD,dia)
    if len(LP)<len(toks)+3:st['short']+=1;return None
    path,_=cvlab.viterbi(LP,toks);pw,wb,info=cvlab.label(toks,path,LP,PHONEMES);lab=''.join(pw)
    if len(lab)<6 or any(not w for w in pw):st['empty_word']+=1;return None
    real=[f_ for f_,sx in enumerate(path) if sx%2==1 and toks[sx//2]['s']>=0]
    if not real:st['no_speech']+=1;return None
    fs=max(0,real[0]-15);fe=min(len(LP),real[-1]+25);heard=greedy_str(LP[fs:fe]);r,_,_=uer(heard,lab)
    a=int(k.split(':')[1]);sn=int(k.split(':')[0])
    rec={'rid':KIND+'-'+row['client_id'][:10],'s':sn,'w':[a,u0,a,u1],'dur':round((fe-fs)/50,2),'uer':round(r,3),'lab':lab,'pw':pw,'wb':[[b0-fs,b1-fs] if b0>=0 else [-1,-1] for b0,b1 in wb],
         'sc':round(info['sc'],3),'heard':heard,'role':'ord','dia':int(dia),'izh':[info['izh'],info['izh_n']],'fin':[info['fin_drop'],info['fin_n']],'hz':info['hz_drop'],'vd':[info.get('v_diff',0),info.get('v_n',0)],
         'age':row.get('age') or '','gender':row.get('gender') or '','fs':int(fs),'fe':int(fe),'ref':'|'.join(pw0)}
    st['izh']+=info['izh'];st['izh_n']+=info['izh_n'];st['fin_drop']+=info['fin_drop'];st['fin_n']+=info['fin_n']
    if info['sc']<CFG['sc'] or r>CFG['uer']:
        st['rej']+=1;rec['mel']=None;return rec
    rec['mel']=raw_mel(x[fs*320:fe*320])[:, :2*(fe-fs)].astype(np.float16)
    # مواضع الرموز (لتنويعات التدريب: تبديل الحركات والأطوال والقصّ وسط الكلمة) إن وافقت تخطيط الوسم
    seq=[];prev=-1
    em=collections.OrderedDict()
    for f_,sx in enumerate(path):
        if sx%2==1 and toks[sx//2]['s']>=0:
            q=sx//2
            if q not in em:em[q]=[f_,f_]
            em[q][1]=f_
    lay=tok_layout(pw);pos=[v for v in em.values()]
    if len(lay)==len(pos):
        rec['tk']={'c':''.join(l[1] for l in lay),'n':[l[2] for l in lay],'n1':[l[3] for l in lay],'w':[l[0] for l in lay],'p':[l[4] for l in lay],'f':[int(p[0]-fs) for p in pos],'e':[int(p[1]-fs) for p in pos]}
    else:st['tk_miss']+=1
    st['ok']+=1;st['sec']+=(fe-fs)/50;return rec
def run(split,idx,prefix):
    name=(f'{prefix}_rq-{idx}_000' if KIND=='rq' else f'{prefix}_cvq-{split[:2]}{idx}_000');t0=time.time()
    if os.path.exists(f'{OUT}/{name}.json'):return
    url=(f'{SRC}/train-{idx:05d}-of-00003.parquet' if KIND=='rq' else f'{SRC}/{split}-{idx:05d}-of-00008.parquet');tmp=f'/tmp/cv_{split}_{idx}.parquet'
    for t in range(4):
        try:urllib.request.urlretrieve(url,tmp);break
        except Exception as e:
            if t==3:raise
            time.sleep(5*(t+1))
    T=pq.ParquetFile(tmp);st=collections.Counter();clips=[];n=0;spk=set()
    for bt in T.iter_batches(batch_size=32):
        d=bt.to_pydict()
        for i in range(len(d['Aya' if KIND=='rq' else 'sentence'])):
            n+=1;row={c:d[c][i] for c in d}
            if KIND=='rq':
                if (row.get('final_label') or '') in RQ_BAD:st['votes_skip']+=1;continue
                rid=str(row.get('reciter_id') or '');row=dict(row,sentence=str(row.get('Aya') or ''),client_id=(rid if rid and rid!='Unknown' else 'unknown').replace('-',''),age=str(row.get('reciter_age') or ''),gender=str(row.get('reciter_gender') or ''))
                if not row['sentence'].strip() or not row.get('audio') or not row['audio'].get('bytes'):st['no_match']+=1;continue
            elif (row.get('down_votes') or 0)>=(row.get('up_votes') or 0):st['votes_skip']+=1;continue
            try:rec=process(row,st)
            except Exception as e:st['err']+=1;print('ERR',repr(e)[:200],flush=True);rec=None
            if rec is not None:
                clips.append(rec)
                if rec.get('mel') is not None:spk.add(rec['rid'])
        if n%640==0:print(f"{name}: {n}/{T.metadata.num_rows} · مقبول {st['ok']} ({st['sec']/60:.1f} د) · {time.time()-t0:.0f}ث",flush=True)
    # القرّاء المتتابعون في الملف نفسه يُرتَّبون معاً (لا يضرّ، ويسهّل الفحص)
    clips.sort(key=lambda c:(c['rid'],c['s'],c['w'][0],c['w'][1]))
    save(clips,name)
    print(f"{name}: جمل {n} · آيات مطابقة {n-st['no_match']-st['votes_skip']} · مقبول {st['ok']} ({st['sec']/3600:.2f} س) من {len(spk)} قارئاً · مرفوض {st['rej']} · إظهار {st['izh']}/{st['izh_n']} · حركة أخيرة سقطت {st['fin_drop']}/{st['fin_n']} · أخرى { {k:v for k,v in st.items() if k not in('ok','sec','rej','izh','izh_n','fin_drop','fin_n','no_match')} } · {time.time()-t0:.0f}ث",flush=True)
if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]),sys.argv[3] if len(sys.argv)>3 else 'train')
