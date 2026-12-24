# تدريب على Colab/Kaggle ببيانات جاهزة: ينزّل الكود والنموذج الأساس والبيانات المجهّزة (من خادمنا) ثم يدرّب ويصدّر.
#   MU_DATA=<tag> MU_CFG=a python -u boot.py
import os,sys,subprocess,urllib.request,tarfile,time,json
from concurrent.futures import ThreadPoolExecutor
B='https://musaed-audio.fra1.digitaloceanspaces.com/d/train/';V=os.environ.get('MU_CODE','code-v2.tar.gz');TAG=os.environ.get('MU_DATA','v3')
W='/kaggle/working' if os.path.isdir('/kaggle/working') else os.getcwd();t0=time.time()
def sh(c,**k):print('>>',' '.join(c),flush=True);return subprocess.run(c,**k)
sh([sys.executable,'-m','pip','install','-q','quran-transcript==0.7.1','edlib','faster-whisper','onnx','onnxruntime'])
def get(u,p):
    if not os.path.exists(p):
        for k in range(4):
            try:urllib.request.urlretrieve(u,p+'.part');os.replace(p+'.part',p);break
            except Exception as e:
                if k==3:raise
                time.sleep(3)
    return os.path.getsize(p)
if os.path.exists('/tmp/code.tgz'):os.remove('/tmp/code.tgz')
get(B+V,'/tmp/code.tgz');tarfile.open('/tmp/code.tgz').extractall('/tmp');os.makedirs('/tmp/mu/base',exist_ok=True)
get(B+'base-tajweed-v2.safetensors','/tmp/mu/base/model.safetensors');get(B+'base-tajweed-v2-int8.onnx','/tmp/mu/base/model-int8.onnx')
D='/tmp/mu_data';os.makedirs(D,exist_ok=True);get(B+f'data/{TAG}/index.json',D+'/index.json.tmp');idx=json.load(open(D+'/index.json.tmp'))
print('data files',len(idx),'· %.2f GB'%(sum(idx.values())/1e9),flush=True)
with ThreadPoolExecutor(8) as ex:
    n=sum(ex.map(lambda f:get(B+f'data/{TAG}/'+f,D+'/'+f),idx.keys()))
bad=[f for f,s in idx.items() if os.path.getsize(D+'/'+f)!=s];print('downloaded %.2f GB in %.0f s · mismatched %d'%(n/1e9,time.time()-t0,len(bad)),flush=True)
assert not bad,bad[:5]
# خطة تطابق البيانات المنزّلة تماماً، فلا يُعاد تجهيز شيء على هذا الجهاز
plan={}
for f in idx:
    if f.endswith('.json'):
        st,rid,su=f[:-5].split('_');plan.setdefault((st,rid),[]).append(int(su))
json.dump([{'rid':rid,'role':'slow','set':st,'surahs':sorted(v)} for (st,rid),v in plan.items()],open('/tmp/plan_data.json','w'))
env=dict(os.environ,MU_RES=W+'/out',PYTHONUNBUFFERED='1',MU_SMOKE='0',MU_NPROC='1',MU_OUT=D);env.pop('MU_SCALE',None)
p=subprocess.Popen([sys.executable,'-u','/tmp/mu/run_all.py','/tmp/plan_data.json'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,env=env)
for line in p.stdout:print(line,end='',flush=True)
print('exit',p.wait(),'· %.0f دقيقة'%((time.time()-t0)/60),flush=True)
