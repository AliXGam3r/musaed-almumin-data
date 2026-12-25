# تدريب على جهاز فيه كرت شاشة (Colab/Kaggle) ببيانات مجهّزة من خادمنا (وسم أو أكثر)، ثم تصدير سريع وحزم النتيجة في ملف واحد للتنزيل.
#   MU_DATA=v4+v4x1 MU_NAME=g5a MU_A_EPOCHS=6 python -u boot-v5.py
# اختياري: MU_INIT=<رابط أوزان البداية>  MU_GATE=1 (بوابة القبول هنا؛ بطيئة على معالج Colab — الأفضل تشغيلها على GitHub بعد رفع الأوزان)
import os,sys,subprocess,urllib.request,tarfile,time,json,shutil,glob,zipfile
from concurrent.futures import ThreadPoolExecutor
B='https://musaed-audio.fra1.digitaloceanspaces.com/d/train/';V=os.environ.get('MU_CODE','code-v5.tar.gz');TAGS=os.environ.get('MU_DATA','v4').split('+');NAME=os.environ.get('MU_NAME','g5a')
OUT=os.environ.get('MU_RES',os.getcwd()+'/out');os.makedirs(OUT,exist_ok=True);t0=time.time()
def sh(c,**k):print('>>',' '.join(c)[:220],flush=True);return subprocess.run(c,**k)
sh([sys.executable,'-m','pip','install','-q','edlib','faster-whisper','onnx','onnxruntime','pyarrow','soundfile'])
def get(u,p):
    if not os.path.exists(p):
        for k in range(5):
            try:urllib.request.urlretrieve(u,p+'.part');os.replace(p+'.part',p);break
            except Exception as e:
                if k==4:raise
                time.sleep(3+3*k)
    return os.path.getsize(p)
if os.path.exists('/tmp/code5.tgz'):os.remove('/tmp/code5.tgz')
shutil.rmtree('/tmp/mu4',ignore_errors=True);get(B+V,'/tmp/code5.tgz');tarfile.open('/tmp/code5.tgz').extractall('/tmp');H='/tmp/mu4';os.makedirs(H+'/base',exist_ok=True)
get(B+'base-tajweed-v2.safetensors',H+'/base/model.safetensors');get(B+'base-tajweed-v2-int8.onnx',H+'/base/model-int8.onnx')
D='/tmp/mu_data_'+'_'.join(TAGS);os.makedirs(D,exist_ok=True)
for TAG in TAGS:
    t1=time.time();idx=json.loads(urllib.request.urlopen(B+f'data/{TAG}/index.json').read())
    with ThreadPoolExecutor(8) as ex:n=sum(ex.map(lambda f:get(B+f'data/{TAG}/'+f,D+'/'+f),idx.keys()))
    bad=[f for f,s in idx.items() if os.path.getsize(D+'/'+f)!=s];print('البيانات %s: %d ملف · %.2f GB · %.0f ث · مختلف %d'%(TAG,len(idx),n/1e9,time.time()-t1,len(bad)),flush=True)
    assert not bad,bad[:5]
run=f'/tmp/mu_run_{NAME}';shutil.rmtree(run,ignore_errors=True);env=dict(os.environ,MU_OUT=D,MU_RUN=run,PYTHONUNBUFFERED='1')
if os.environ.get('MU_INIT'):
    get(os.environ['MU_INIT'],'/tmp/mu_init.safetensors');env['MU_W']='/tmp/mu_init.safetensors';print('init',os.environ['MU_INIT'],flush=True)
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
    # الحزمة أولاً (الأوزان + السجل) كي تُنزَّل فور انتهاء التدريب؛ التصدير والبوابة بعدها اختياريان
    z=f'{OUT}/{NAME}.zip'
    with zipfile.ZipFile(z,'w',zipfile.ZIP_STORED) as zf:
        for f in (f'{NAME}.safetensors',f'{NAME}-last.safetensors',f'{NAME}-train_log.jsonl',f'{NAME}-train.log'):
            if os.path.exists(f'{OUT}/{f}'):zf.write(f'{OUT}/{f}',f)
    print('PACKED',z,'%.1f MB'%(os.path.getsize(z)/1e6),'· %.0f دقيقة'%((time.time()-t0)/60),flush=True)
    if os.environ.get('MU_EXPORT','1')=='1':
        r=sh([sys.executable,'-u',H+'/export.py',run,NAME,OUT],env=dict(env,CUDA_VISIBLE_DEVICES=''),capture_output=True,text=True);print(r.stdout[-2500:],r.stderr[-600:],flush=True)
    if os.environ.get('MU_GATE','0')=='1' and os.path.exists(f'{OUT}/{NAME}-int8.onnx'):
        sh(['bash',H+'/gate/run.sh',f'{OUT}/{NAME}-int8.onnx',NAME,os.environ.get('MU_GATE_WHAT','all')])
print('ALL DONE %.0f دقيقة'%((time.time()-t0)/60),sorted(os.listdir(OUT)),flush=True)
