# تشغيل كامل على جهاز فيه كرت شاشة: تجهيز البيانات ← التدريب (إعدادان) ← التصدير ← تجميع النتائج في مجلد واحد
import os,sys,json,subprocess,time,shutil,glob
HERE=os.path.dirname(os.path.abspath(__file__));PY=sys.executable
DATA=os.environ.setdefault('MU_OUT','/tmp/mu_data');OUTD=os.environ.get('MU_RES','/kaggle/working/out');os.makedirs(OUTD,exist_ok=True);os.makedirs(DATA,exist_ok=True)
plan=sys.argv[1] if len(sys.argv)>1 else HERE+'/plan.json';NP=int(os.environ.get('MU_NPROC',str(min(4,(os.cpu_count() or 2)+1))));t0=time.time()
# MU_SCALE: نسبة ما يُؤخذ من سور قرّاء التدريب (غير الحدر) لتقصير الوقت على الأجهزة الضعيفة
SC=float(os.environ.get('MU_SCALE','1'))
if SC<1:
    P=json.load(open(plan))
    for j in P:
        if j.get('set','train')=='train' and j['role']!='hadr':j['surahs']=j['surahs'][:max(1,int(len(j['surahs'])*SC+0.5))]
    plan='/tmp/plan_scaled.json';json.dump(P,open(plan,'w'))
def status(msg):
    open(OUTD+'/status.txt','a').write('%6.0f %s\n'%(time.time()-t0,msg))
def sh(cmd,env=None,log=None):
    e=dict(os.environ);e.update(env or {})
    print('>>',' '.join(cmd),flush=True)
    if log:
        with open(log,'a') as f:return subprocess.Popen(cmd,env=e,stdout=f,stderr=subprocess.STDOUT)
    return subprocess.run(cmd,env=e)
try:
    import torch;ng=torch.cuda.device_count();print('torch',torch.__version__,'gpus',ng,[torch.cuda.get_device_name(i) for i in range(ng)],flush=True)
except Exception as e:ng=0;print('no torch gpu',e)
# (٠) فحص سريع قبل العمل الطويل: الأدوات موجودة، والتصدير يعمل، والتجهيز يُخرج مقاطع
def smoke():
    import numpy as np,torch,onnxruntime as ort
    sys.path.insert(0,HERE);from common import build;from export import export,Wrap
    assert subprocess.run(['ffmpeg','-version'],capture_output=True).returncode==0,'ffmpeg غير موجود'
    import quran_transcript,importlib.metadata as im;print('quran-transcript',im.version('quran-transcript'),flush=True)
    w=HERE+'/base/model.safetensors';info=export(w,'/tmp/smoke-fp32.onnx','/tmp/smoke-int8.onnx');print('export',info,flush=True)
    assert 'int8_error' not in info,info
    m=Wrap(build(w).eval());x=torch.randn(1,80,400)*0.3;ref=m(x,torch.zeros(1,dtype=torch.long)).detach().numpy()
    for f in ('/tmp/smoke-fp32.onnx','/tmp/smoke-int8.onnx'):
        o=ort.InferenceSession(f,providers=['CPUExecutionProvider']).run(None,{'mel':x.numpy(),'riwaya':np.zeros(1,np.int64)})[0]
        print(f,'max diff %.4f'%float(np.abs(o-ref).max()),'argmax agree %.3f'%float((o.argmax(-1)==ref.argmax(-1)).mean()),flush=True)
        if 'fp32' in f:assert np.abs(o-ref).max()<0.02
    tp='/tmp/smoke_plan.json';json.dump([{'rid':'hafs-901','role':'hadr','set':'smoke','surahs':[112,113]}],open(tp,'w'))
    r=subprocess.run([PY,HERE+'/prep.py',tp],env=dict(os.environ,MU_OUT='/tmp/mu_smoke'),capture_output=True,text=True);print(r.stdout[-600:],r.stderr[-600:],flush=True)
    n=sum(len(json.load(open(f))['clips']) for f in glob.glob('/tmp/mu_smoke/smoke_*.json'));assert n>=2,'التجهيز لم يُخرج مقاطع'
    print('SMOKE OK',n,'clips',time.time()-t0,flush=True)
if os.environ.get('MU_SMOKE','1')=='1':smoke()
if os.environ.get('MU_ONLY_SMOKE')=='1':sys.exit(0)
# (١) التجهيز على عدة عمليات
ps=[sh([PY,HERE+'/prep.py',plan,str(k),str(NP)],env={'CUDA_VISIBLE_DEVICES':str(k%ng)} if ng else {},log=f'{OUTD}/prep_{k}.log') for k in range(NP)]
while any(p.poll() is None for p in ps):
    time.sleep(120);n=len(glob.glob(DATA+'/*.json'));print(f'  prep: {n} ملف جاهز · {time.time()-t0:.0f}ث',flush=True)
print('prep done',[p.returncode for p in ps],time.time()-t0,flush=True)
tot={}
for jf in glob.glob(DATA+'/*.json'):
    d=json.load(open(jf));k=os.path.basename(jf).split('_')[0];tot.setdefault(k,[0,0.0,0]);tot[k][0]+=len(d['clips']);tot[k][1]+=sum(c['dur'] for c in d['clips'])/3600;tot[k][2]+=len(d['rej'])
print('البيانات:',{k:(v[0],round(v[1],2)) for k,v in tot.items()},flush=True);json.dump(tot,open(OUTD+'/data_summary.json','w'))
# (٢) التدريب: إعدادان، ثم (٣) التصدير
PRE={'a':['a','3e-5','3e-4','6'],'b':['b','1.5e-5','1.5e-4','5'],'c':['c','5e-5','5e-4','6']}
RUNS=[PRE[k] for k in os.environ.get('MU_CFG','ab')] if 'MU_RUNS' not in os.environ else json.loads(os.environ['MU_RUNS'])
status('prep done '+json.dumps({k:(v[0],round(v[1],2)) for k,v in tot.items()}))
def train_one(tag,le,lh,ep,gpu):
    run=f'/tmp/mu_run_{tag}';env={'MU_RUN':run,'MU_A_LR_ENC':le,'MU_A_LR_HEAD':lh,'MU_A_EPOCHS':ep,'CUDA_VISIBLE_DEVICES':str(gpu)}
    return sh([PY,HERE+'/train.py'],env=env,log=f'{OUTD}/phon3{tag}-train.log')
par=ng>=2 and len(RUNS)>1;procs=[]
for n,(tag,le,lh,ep) in enumerate(RUNS):
    p=train_one(tag,le,lh,ep,n%max(1,ng));procs.append((tag,p))
    if not par:
        while p.poll() is None:
            time.sleep(60);print('  train',tag,open(f'{OUTD}/phon3{tag}-train.log').read()[-300:].replace('\n',' | '),flush=True)
while any(p.poll() is None for _,p in procs):
    time.sleep(120)
    for tag,p in procs:print('  train',tag,open(f'{OUTD}/phon3{tag}-train.log').read()[-260:].replace('\n',' | '),flush=True)
for tag,p in procs:
    run=f'/tmp/mu_run_{tag}';print('train',tag,p.returncode,time.time()-t0,flush=True)
    if os.path.exists(run+'/best.safetensors'):
        shutil.copy(run+'/best.safetensors',f'{OUTD}/phon3{tag}.safetensors');shutil.copy(run+'/train_log.jsonl',f'{OUTD}/phon3{tag}-train_log.jsonl')
        r=sh([PY,HERE+'/export.py',run,'phon3'+tag,OUTD],env={'CUDA_VISIBLE_DEVICES':''});print('export',tag,r.returncode,time.time()-t0,flush=True)
        status('done '+tag)
status('ALL DONE')
print('ALL DONE',time.time()-t0,sorted(os.listdir(OUTD)),flush=True)
