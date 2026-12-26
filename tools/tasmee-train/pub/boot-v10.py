# -*- coding: utf-8 -*-
# تدريب عدة بذور بالتوازي على كرت شاشة واحد (Colab) ببيانات مجهّزة من خادمنا، ثم متوسط أوزانها (soup)
# وحفظ النتيجة في مجلد النتائج (Google Drive إن كان موصولاً، وإلا مجلد محلي).
#   nohup python -u boot-v10.py > /content/g14.log 2>&1 &     التشغيل الكامل في الخلفية (لا يتأثر بإيقاف الخلايا)
#   python boot-v10.py watch                                  متابعة السجل حتى الانتهاء
# المتغيرات (كلها اختيارية):
#   MU_DATA=v4+v4x1+v4x2   MU_NAME=g6   MU_RUNS='seed=7;seed=11;seed=23' (لكل تدريب إعداداته: seed=7,p_len=0.5)
#   MU_PAR=3 (أقصى عدد متوازٍ؛ يبدأ التالي فقط إن اتسعت له ذاكرة الكرت)   MU_RES=<مجلد النتائج>   MU_A_*=إعدادات مشتركة
#   MU_RESUME=1 (الافتراضي): بعد كل دورة تُحفظ نسخة احتياطية في مجلد النتائج (ck/)، وإن انقطعت الجلسة يُستأنف منها عند إعادة التشغيل
#   MU_DATA_FROM=<مجلد بيانات جولة سابقة في الجلسة نفسها> (تُربط ملفاته بدل تنزيلها)
#   MU_EXTRA=<مجلد بيانات خاصة، مثلاً على Drive> (تُنسخ ملفاته train_*.json/.mel.npy إلى مجلد البيانات؛ لا تمرّ بخادمنا — لتسجيلات مستخدم التطبيق بإذنه)
#   MU_INIT=<رابط أوزان البداية>   MU_EXPORT=1 (تصدير سريع هنا؛ الافتراضي لا، فالتصدير والقياس يجريان على GitHub)
import os,sys,subprocess,urllib.request,tarfile,time,json,shutil,glob,hashlib
from concurrent.futures import ThreadPoolExecutor
E=os.environ;B='https://musaed-audio.fra1.digitaloceanspaces.com/d/train/'
NAME=E.get('MU_NAME','g9');TAGS=E.get('MU_DATA','v4+v4x1+v4x2+v4x3+v4x4+v4x5').split('+');V=E.get('MU_CODE','code-v11.tar.gz')
# موازنة الأساليب (الافتراضي من g9): تكرار المجوّد/المعلّم ×2 والحدر ×1.5 في كل دورة، وتبطيء حتى 0.85 أحياناً (يُغيَّر بـ MU_A_*)
for _k,_v in (('MU_A_REP_STYLE','2'),('MU_A_REP_HADR','1.5'),('MU_A_SLOW_LO','0.85')):E.setdefault(_k,_v)
CB=E.get('MU_CODE_BASE','https://raw.githubusercontent.com/AliXGam3r/musaed-almumin-data/main/tools/tasmee-train/pub/')
W='/content' if os.path.isdir('/content') else os.getcwd()
LOG=f'{W}/{NAME}.log';PIDF=f'{W}/{NAME}.pid'
if len(sys.argv)>1 and sys.argv[1]=='watch':
    pos=0;dead=0
    while True:
        try:
            with open(LOG,encoding='utf8',errors='replace') as f:f.seek(pos);s=f.read();pos=f.tell()
        except FileNotFoundError:s=''
        if s:
            print(s,end='',flush=True)
            if ' ALL DONE ' in s or ' FAILED ' in s:break
        try:os.kill(int(open(PIDF).read()),0);dead=0
        except Exception:dead+=1
        if dead>3 and not s:print('المشغّل متوقف (لا عملية تعمل)',flush=True);break
        time.sleep(20)
    sys.exit(0)
open(PIDF,'w').write(str(os.getpid()));t0=time.time()
def P(*a):print(time.strftime('%H:%M:%S'),*a,flush=True)
def sh(c,**k):P('>>',' '.join(c)[:200]);return subprocess.run(c,**k)
DRV='/content/drive/MyDrive'
OUT=E.get('MU_RES') or ((DRV+'/مساعد المؤمن - نماذج التسميع/'+NAME) if os.path.isdir(DRV) else f'{W}/out_{NAME}')
LOC=f'{W}/mu_{NAME}';os.makedirs(OUT,exist_ok=True);os.makedirs(LOC,exist_ok=True)
P('النتائج في:',OUT,'| البيانات:',TAGS,'| الاسم:',NAME)
def get(u,p):
    if not os.path.exists(p):
        for k in range(5):
            try:urllib.request.urlretrieve(u,p+'.part');os.replace(p+'.part',p);break
            except Exception:
                if k==4:raise
                time.sleep(3+3*k)
    return os.path.getsize(p)
def put(src,name=None):
    # نسخ إلى مجلد النتائج (قد يكون Google Drive) مع إعادة المحاولة
    dst=OUT+'/'+(name or os.path.basename(src))
    for k in range(4):
        try:shutil.copyfile(src,dst+'.part');os.replace(dst+'.part',dst);return dst
        except Exception as e:
            P('تعذّر النسخ',os.path.basename(dst),repr(e)[:120]);time.sleep(5+5*k)
    return ''
if E.get('MU_SKIP_SETUP')=='1':      # للتجربة المحلية بلا تنزيل
    H=E['MU_HOME'];D=E.get('MU_DATADIR','/tmp');TRAIN=[sys.executable,'-u',E['MU_TRAIN']]
else:
    sh([sys.executable,'-m','pip','install','-q','edlib','faster-whisper','onnx','onnxruntime','pyarrow','soundfile'])
    if os.path.exists('/tmp/code5.tgz'):os.remove('/tmp/code5.tgz')
    shutil.rmtree('/tmp/mu4',ignore_errors=True)
    try:get(CB+V,'/tmp/code5.tgz')
    except Exception:get(B+V,'/tmp/code5.tgz')
    tarfile.open('/tmp/code5.tgz').extractall('/tmp');H='/tmp/mu4';os.makedirs(H+'/base',exist_ok=True)
    get(B+'base-tajweed-v2.safetensors',H+'/base/model.safetensors');get(B+'base-tajweed-v2-int8.onnx',H+'/base/model-int8.onnx')
    D='/tmp/mu_data_'+'_'.join(TAGS);os.makedirs(D,exist_ok=True)
    SRC=E.get('MU_DATA_FROM','')      # مجلد بيانات نُزّل في هذه الجلسة لجولة سابقة: نربط ملفاته (hard link) بدل تنزيلها ثانية
    for TAG in TAGS:
        t1=time.time();idx=json.loads(urllib.request.urlopen(B+f'data/{TAG}/index.json').read())
        if SRC and os.path.isdir(SRC):
            nl=0
            for f,sz in idx.items():
                for g in ([f,f[:-8]+'.melT.npy'] if f.endswith('.mel.npy') else [f]):
                    if not os.path.exists(D+'/'+g) and os.path.exists(SRC+'/'+g) and (g!=f or os.path.getsize(SRC+'/'+g)==sz):
                        try:os.link(SRC+'/'+g,D+'/'+g);nl+=1
                        except Exception:pass
            P('البيانات %s: رُبط %d ملف من %s'%(TAG,nl,SRC))
        with ThreadPoolExecutor(8) as ex:n=sum(ex.map(lambda f:get(B+f'data/{TAG}/'+f,D+'/'+f),idx.keys()))
        bad=[f for f,s in idx.items() if os.path.getsize(D+'/'+f)!=s];P('البيانات %s: %d ملف · %.2f GB · %.0f ث · مختلف %d'%(TAG,len(idx),n/1e9,time.time()-t1,len(bad)))
        assert not bad,bad[:5]
    X=E.get('MU_EXTRA','')
    if X:
        nx=0
        for f in (sorted(os.listdir(X)) if os.path.isdir(X) else []):
            if f.startswith('train_') and (f.endswith('.json') or f.endswith('.mel.npy')):shutil.copyfile(X+'/'+f,D+'/'+f);nx+=1
        P('بيانات خاصة من %s: %d ملف'%(X,nx))
        assert nx,'MU_EXTRA: لا ملفات train_* في '+X
    if E.get('MU_MELT','1')=='1':
        # الملف الأصلي (80 × الزمن) يوزّع المقطع الواحد على 80 موضعاً متباعداً، فإن لم تتسع ذاكرة الجهاز لكل البيانات صارت القراءة من القرص
        # هي عنق الزجاجة (جهاز T4 في Colab: 12 GB). النسخة المرتّبة بالزمن تجعل المقطع متجاوراً فتُقرأ بسرعة. القيم نفسها تماماً.
        import numpy as np
        def tmaj(f):
            t=f[:-8]+'.melT.npy';a=np.load(f,mmap_mode='r')
            try:
                b=np.load(t,mmap_mode='r')
                if b.shape==(a.shape[1],a.shape[0]) and b.dtype==a.dtype:return 0
            except Exception:pass
            np.save(t+'.part.npy',np.ascontiguousarray(np.asarray(a).T));os.replace(t+'.part.npy',t)
            try:fd=os.open(f,os.O_RDONLY);os.posix_fadvise(fd,0,0,os.POSIX_FADV_DONTNEED);os.close(fd)
            except Exception:pass
            return 1
        t1=time.time();fs=sorted(glob.glob(D+'/*.mel.npy'))
        with ThreadPoolExecutor(3) as ex:nn=sum(ex.map(tmaj,fs))
        P('ترتيب الخصائص بالزمن: %d ملف (جديد %d) · %.0f ث'%(len(fs),nn,time.time()-t1))
    TRAIN=[sys.executable,'-u',H+'/train.py']
INIT=''
if E.get('MU_INIT'):
    INIT='/tmp/mu_init.safetensors';get(E['MU_INIT'],INIT);P('أوزان البداية:',E['MU_INIT'])
RUNS=[]
for i,spec in enumerate([x.strip() for x in E.get('MU_RUNS','seed=7;seed=11;seed=23').split(';') if x.strip()],1):
    RUNS.append(dict(tag=f'r{i}',kv=dict(p.split('=',1) for p in spec.split(',') if '=' in p),tries=0,p=None,done=False))
PAR=max(1,int(E.get('MU_PAR','3')));NC=os.cpu_count() or 2
WK=max(2,min(10,NC//max(1,min(PAR,len(RUNS)))-1))
def smi(q):
    try:return subprocess.run(['nvidia-smi',q,'--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=20).stdout.strip().splitlines()
    except Exception:return []
def gpu():
    try:tot,used,ut=[int(float(x)) for x in smi('--query-gpu=memory.total,memory.used,utilization.gpu')[0].split(',')];return tot,used,ut
    except Exception:return None
def last_step(logp):
    try:
        with open(logp,'rb') as f:f.seek(0,2);n=f.tell();f.seek(max(0,n-6000));t=f.read().decode('utf8','replace')
    except Exception:return 0,''
    st=0;ln=''
    for l in t.splitlines():
        if l.startswith('  ep ') and ' step ' in l:
            try:st=int(l.split(' step ')[1].split('/')[0]);ln=l.strip()
            except Exception:pass
    return st,ln
def tail(logp,n=700):
    try:
        with open(logp,'rb') as f:f.seek(0,2);z=f.tell();f.seek(max(0,z-n));return f.read().decode('utf8','replace')
    except Exception:return ''
def lastf(tag):return f'{LOC}/{NAME}-{tag}-last.safetensors'
CK=OUT+'/ck';os.makedirs(CK,exist_ok=True);RESUME=E.get('MU_RESUME','1')=='1'
def epn(f):return int(os.path.basename(f).rsplit('ep',1)[1][:-12])
def ckmeta(tag):return f'{CK}/{NAME}-{tag}.json'
def ckfile(tag,n):return f'{CK}/{NAME}-{tag}-ep{n}.safetensors'
def ckconf(r):return {'kv':r['kv'],'data':TAGS,'A':{k:v for k,v in sorted(E.items()) if k.startswith('MU_A_') and k not in('MU_A_WORKERS','MU_A_THREADS','MU_A_EP0')},'init':E.get('MU_INIT','')}
def backup(r):
    # نسخة احتياطية بعد كل دورة (آخر ep*.safetensors) في مجلد النتائج، حتى لا يضيع التدريب إن انقطعت الجلسة
    try:
        eps=sorted(glob.glob(r['run']+'/ep*.safetensors'),key=epn)
        if not eps:return
        n=epn(eps[-1])
        if r.get('ck',0)>=n or time.time()-os.path.getmtime(eps[-1])<8:return
        dst=ckfile(r['tag'],n);shutil.copyfile(eps[-1],dst+'.part');os.replace(dst+'.part',dst)
        if os.path.exists(r['run']+'/train_log.jsonl'):shutil.copyfile(r['run']+'/train_log.jsonl',f'{CK}/{NAME}-{r["tag"]}-train_log.jsonl')
        json.dump(dict(ckconf(r),ep=n,t=time.strftime('%Y-%m-%d %H:%M:%S')),open(ckmeta(r['tag'])+'.part','w',encoding='utf8'),ensure_ascii=False);os.replace(ckmeta(r['tag'])+'.part',ckmeta(r['tag']))
        for f in glob.glob(f'{CK}/{NAME}-{r["tag"]}-ep*.safetensors'):
            if epn(f)<n:os.remove(f)
        r['ck']=n;P('نسخة احتياطية:',r['tag'],'بعد الدورة',n)
    except Exception as e:P('تعذّرت النسخة الاحتياطية',r['tag'],repr(e)[:160])
def resume(r):
    if not RESUME:return 0,''
    try:
        m=json.load(open(ckmeta(r['tag']),encoding='utf8'));f=ckfile(r['tag'],m['ep'])
        if all(m.get(k)==v for k,v in ckconf(r).items()) and os.path.getsize(f)>1e6:return int(m['ep']),f
        P('نسخة احتياطية لا تطابق الإعدادات الحالية، تُهمل:',r['tag'])
    except FileNotFoundError:pass
    except Exception as e:P('تعذّرت قراءة النسخة الاحتياطية',r['tag'],repr(e)[:120])
    return 0,''
def start(r):
    run=f'/tmp/mu_run_{NAME}_{r["tag"]}';shutil.rmtree(run,ignore_errors=True)
    env=dict(E,MU_OUT=D,MU_RUN=run,PYTHONUNBUFFERED='1',PYTORCH_CUDA_ALLOC_CONF='expandable_segments:True')
    env.setdefault('MU_A_WORKERS',str(WK))
    if INIT:env['MU_W']=INIT
    for k,v in r['kv'].items():env['MU_A_'+k.upper()]=v
    ep0,ckf=resume(r);r['ck']=ep0;r['ck0']=ep0;r['ckf']=''
    if ep0:
        r['ckf']=f'{LOC}/{NAME}-{r["tag"]}-resume.safetensors';shutil.copyfile(ckf,r['ckf']);env['MU_W']=r['ckf'];env['MU_A_EP0']=str(ep0)
        P('استئناف',r['tag'],'من النسخة الاحتياطية بعد الدورة',ep0)
    r['run']=run;r['log']=f'{LOC}/{NAME}-{r["tag"]}-train.log';r['tries']+=1;r['t']=time.time()
    r['p']=subprocess.Popen(TRAIN,stdout=open(r['log'],'w'),stderr=subprocess.STDOUT,env=env)
    P('بدأ التدريب',r['tag'],r['kv'],'| محاولة',r['tries'],'| عمّال',env['MU_A_WORKERS'])
def finish(r,rc):
    global PAR
    eps=sorted(glob.glob(r['run']+'/ep*.safetensors'),key=epn)
    if not eps and r.get('ckf') and os.path.exists(r['ckf']):eps=[r['ckf']]      # اكتملت كل الدورات قبل الانقطاع
    put(r['log'])
    if rc==0 and eps:
        shutil.copyfile(eps[-1],lastf(r['tag']));put(lastf(r['tag']))
        info={'tag':r['tag'],'kv':r['kv'],'epochs':len(eps),'resumed_after':r.get('ck0',0),'minutes':round((time.time()-r['t'])/60,1)}
        try:
            L=[json.loads(x) for x in open(r['run']+'/train_log.jsonl',encoding='utf8') if x.strip()]
            info['scores']=[round(x['score'],3) for x in L if 'score' in x];info['val_last']=L[-1].get('val');info['val_before']=L[0].get('val')
            shutil.copyfile(r['run']+'/train_log.jsonl',f'{LOC}/{NAME}-{r["tag"]}-train_log.jsonl');put(f'{LOC}/{NAME}-{r["tag"]}-train_log.jsonl')
        except Exception as e:info['log_error']=repr(e)[:120]
        json.dump(info,open(f'{LOC}/{NAME}-{r["tag"]}.json','w',encoding='utf8'),ensure_ascii=False);put(f'{LOC}/{NAME}-{r["tag"]}.json')
        r['done']=True;P('انتهى',r['tag'],'· %d دورات · %.0f دقيقة · النتائج'%(len(eps),info['minutes']),info.get('scores'))
        return
    tl=tail(r['log']);P('فشل',r['tag'],'rc',rc,'|',tl[-500:].replace('\n',' ⏎ '))
    if 'out of memory' in tl.lower() and PAR>1:PAR-=1;P('ذاكرة الكرت لا تكفي: أقصى عدد متوازٍ صار',PAR)
    if r['tries']<2:queue.append(r)
# ما اكتمل في تشغيل سابق (محفوظ في مجلد النتائج) لا يُعاد
for r in RUNS:
    j=f'{OUT}/{NAME}-{r["tag"]}.json';w=f'{OUT}/{NAME}-{r["tag"]}-last.safetensors'
    try:
        if os.path.exists(j) and os.path.exists(w) and json.load(open(j,encoding='utf8')).get('kv')==r['kv']:
            shutil.copyfile(w,lastf(r['tag']));r['done']=True;P('موجود من تشغيل سابق:',r['tag'])
    except Exception:pass
queue=[r for r in RUNS if not r['done']];active=[];tS=0
P('تدريبات:',[(r['tag'],r['kv']) for r in queue],'| متوازية حتى',PAR,'| أنوية',NC,'| الكرت',gpu())
while queue or active:
    for r in list(active):
        rc=r['p'].poll()
        if rc is not None:active.remove(r);backup(r);finish(r,rc)
    if queue and len(active)<PAR:
        go=not active
        if active and all(last_step(a['log'])[0]>=100 for a in active):
            g=gpu()
            if g is None:go=True
            else:per=g[1]/len(active);go=(g[0]-g[1])>=per*1.3+300
        if go:
            r=queue.pop(0);start(r);active.append(r);time.sleep(5);continue
    for a in active:backup(a)
    if time.time()-tS>=60:
        tS=time.time();g=gpu()
        P('الحالة | '+' | '.join(f"{a['tag']}: {last_step(a['log'])[1][:70] or 'يبدأ…'}" for a in active)+(' | في الانتظار '+','.join(q['tag'] for q in queue) if queue else '')+(f' | الكرت {g[1]}/{g[0]}MB {g[2]}%' if g else ''))
    time.sleep(10)
ok=[r for r in RUNS if r['done']];miss=[r['tag'] for r in RUNS if not r['done']]
if not ok:P('FAILED لا توجد أوزان مكتملة');sys.exit(1)
soup=f'{LOC}/{NAME}.safetensors'
r=sh([sys.executable,H+'/soup.py',soup]+[lastf(x['tag']) for x in ok],capture_output=True,text=True);P(r.stdout.strip()[-300:],r.stderr.strip()[-300:])
if not os.path.exists(soup):P('FAILED تعذّر حساب متوسط الأوزان');sys.exit(1)
h=hashlib.sha256()
with open(soup,'rb') as f:
    for b in iter(lambda:f.read(1<<20),b''):h.update(b)
done={'name':NAME,'data':TAGS,'runs':[json.load(open(f'{LOC}/{NAME}-{x["tag"]}.json',encoding='utf8')) if os.path.exists(f'{LOC}/{NAME}-{x["tag"]}.json') else {'tag':x['tag'],'kv':x['kv']} for x in ok],'missing':miss,
      'soup':os.path.basename(soup),'bytes':os.path.getsize(soup),'sha256':h.hexdigest(),'minutes':round((time.time()-t0)/60,1),'init':E.get('MU_INIT','')}
json.dump(done,open(f'{LOC}/{NAME}-done.json','w',encoding='utf8'),ensure_ascii=False,indent=1)
dst=put(soup);put(f'{LOC}/{NAME}-done.json')
P('SOUP',os.path.basename(soup),'%.1f MB'%(done['bytes']/1e6),'sha256',done['sha256'])
if E.get('MU_EXPORT','0')=='1':
    run=f'/tmp/mu_run_{NAME}_soup';os.makedirs(run,exist_ok=True);shutil.copyfile(soup,run+'/best.safetensors');json.dump({'epoch':'soup'},open(run+'/best.json','w'))
    r=sh([sys.executable,'-u',H+'/export.py',run,NAME,LOC],env=dict(E,MU_OUT=D,CUDA_VISIBLE_DEVICES=''),capture_output=True,text=True);P(r.stdout[-1500:],r.stderr[-400:])
    for f in glob.glob(f'{LOC}/{NAME}-int8.onnx')+glob.glob(f'{LOC}/{NAME}-report.json'):put(f)
def drive_id(p,wait=900):
    # معرّف الملف في Google Drive يظهر بعد اكتمال رفعه (قبل ذلك يبدأ بـ local-)
    t=time.time()
    while time.time()-t<wait:
        try:i=os.getxattr(p,'user.drive.id').decode()
        except Exception:return ''
        if i and not i.startswith('local-'):return i
        time.sleep(10)
    return 'local'
if dst and dst.startswith(DRV):
    P('DRIVE_ID',os.path.basename(dst),drive_id(dst))
P('ALL DONE %.0f دقيقة'%((time.time()-t0)/60),'| مكتمل',[x['tag'] for x in ok],'| ناقص',miss,'|',sorted(os.listdir(OUT)))
