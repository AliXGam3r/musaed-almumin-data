# تدريب على جهاز فيه كرت شاشة (Colab/Kaggle) ببيانات مجهّزة من خادمنا، ثم التصدير، ثم بوابة القبول — في أمر واحد.
#   MU_DATA=<tag> MU_NAME=phon4a MU_A_EPOCHS=6 python -u boot-v4.py
import os,sys,subprocess,urllib.request,tarfile,time,json,shutil,glob
from concurrent.futures import ThreadPoolExecutor
B='https://musaed-audio.fra1.digitaloceanspaces.com/d/train/';V=os.environ.get('MU_CODE','code-v4.tar.gz');TAG=os.environ.get('MU_DATA','v4');NAME=os.environ.get('MU_NAME','phon4a')
OUT=os.environ.get('MU_RES',os.getcwd()+'/out');os.makedirs(OUT,exist_ok=True);t0=time.time()
def sh(c,**k):print('>>',' '.join(c)[:220],flush=True);return subprocess.run(c,**k)
sh([sys.executable,'-m','pip','install','-q','edlib','faster-whisper','onnx','onnxruntime','pyarrow','soundfile'])
def get(u,p):
    if not os.path.exists(p):
        for k in range(4):
            try:urllib.request.urlretrieve(u,p+'.part');os.replace(p+'.part',p);break
            except Exception as e:
                if k==3:raise
                time.sleep(3)
    return os.path.getsize(p)
if os.path.exists('/tmp/code4.tgz'):os.remove('/tmp/code4.tgz')
shutil.rmtree('/tmp/mu4',ignore_errors=True);get(B+V,'/tmp/code4.tgz');tarfile.open('/tmp/code4.tgz').extractall('/tmp');H='/tmp/mu4';os.makedirs(H+'/base',exist_ok=True)
get(B+'base-tajweed-v2.safetensors',H+'/base/model.safetensors');get(B+'base-tajweed-v2-int8.onnx',H+'/base/model-int8.onnx')
D='/tmp/mu_data' if (TAG=='v3b' and os.path.isdir('/tmp/mu_data')) else f'/tmp/mu_data_{TAG}';os.makedirs(D,exist_ok=True)
if os.path.exists(D+'/index.json.tmp'):os.remove(D+'/index.json.tmp')
get(B+f'data/{TAG}/index.json',D+'/index.json.tmp');idx=json.load(open(D+'/index.json.tmp'))
with ThreadPoolExecutor(8) as ex:n=sum(ex.map(lambda f:get(B+f'data/{TAG}/'+f,D+'/'+f),idx.keys()))
bad=[f for f,s in idx.items() if os.path.getsize(D+'/'+f)!=s];print('البيانات %s: %d ملف · %.2f GB · %.0f ث · مختلف %d'%(TAG,len(idx),n/1e9,time.time()-t0,len(bad)),flush=True)
assert not bad,bad[:5]
run=f'/tmp/mu_run_{NAME}';shutil.rmtree(run,ignore_errors=True);env=dict(os.environ,MU_OUT=D,MU_RUN=run,PYTHONUNBUFFERED='1')
p=subprocess.Popen([sys.executable,'-u',H+'/train.py'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,env=env);log=open(f'{OUT}/{NAME}-train.log','w')
for line in p.stdout:
    log.write(line);log.flush()
    if line.startswith('  ep'):
        try:st=int(line.split(' step ')[1].split('/')[0])
        except Exception:st=0
        if st%500:continue
    print(line[:1500],end='',flush=True)
rc=p.wait();print('train exit',rc,'· %.0f دقيقة'%((time.time()-t0)/60),flush=True)
if os.path.exists(run+'/best.safetensors'):
    shutil.copy(run+'/best.safetensors',f'{OUT}/{NAME}.safetensors');shutil.copy(run+'/train_log.jsonl',f'{OUT}/{NAME}-train_log.jsonl')
    eps=sorted(glob.glob(run+'/ep*.safetensors'),key=lambda f:int(os.path.basename(f)[2:-12]))
    if eps:shutil.copy(eps[-1],f'{OUT}/{NAME}-last.safetensors')
    r=sh([sys.executable,'-u',H+'/export.py',run,NAME,OUT],env=dict(env,CUDA_VISIBLE_DEVICES=''),capture_output=True,text=True);print(r.stdout[-2500:],r.stderr[-600:],flush=True)
    if os.environ.get('MU_GATE','1')=='1' and os.path.exists(f'{OUT}/{NAME}-int8.onnx'):
        sh(['bash',H+'/gate/run.sh',f'{OUT}/{NAME}-int8.onnx',NAME,os.environ.get('MU_GATE_WHAT','all')])
print('ALL DONE %.0f دقيقة'%((time.time()-t0)/60),sorted(os.listdir(OUT)),flush=True)
