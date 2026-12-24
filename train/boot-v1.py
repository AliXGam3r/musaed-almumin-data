# تشغيل تدريب نموذج التسميع على Kaggle/Colab: ينزّل الكود والنموذج الأساس من خادمنا ثم يشغّل كل الخطوات.
#   python -u boot.py smoke   ← فحص سريع فقط (دقيقتان)
#   python -u boot.py         ← التشغيل الكامل
import os,sys,subprocess,urllib.request,tarfile,time
B='https://musaed-audio.fra1.digitaloceanspaces.com/d/train/';V=os.environ.get('MU_CODE','code-v1.tar.gz')
W='/kaggle/working' if os.path.isdir('/kaggle/working') else os.getcwd();t0=time.time()
def sh(c,**k):print('>>',' '.join(c),flush=True);return subprocess.run(c,**k)
sh([sys.executable,'-m','pip','install','-q','quran-transcript==0.7.1','edlib','faster-whisper','onnx','onnxruntime'])
sh(['nvidia-smi','--query-gpu=name,memory.total','--format=csv'])
def get(u,p):
    if not os.path.exists(p):urllib.request.urlretrieve(u,p)
    print('got',p,os.path.getsize(p),flush=True)
get(B+V,'/tmp/code.tgz');tarfile.open('/tmp/code.tgz').extractall('/tmp');os.makedirs('/tmp/mu/base',exist_ok=True)
get(B+'base-tajweed-v2.safetensors','/tmp/mu/base/model.safetensors');get(B+'base-tajweed-v2-int8.onnx','/tmp/mu/base/model-int8.onnx')
env=dict(os.environ,MU_RES=W+'/out',PYTHONUNBUFFERED='1')
if len(sys.argv)>1 and sys.argv[1]=='smoke':env['MU_ONLY_SMOKE']='1'
p=subprocess.Popen([sys.executable,'-u','/tmp/mu/run_all.py'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,env=env)
for line in p.stdout:print(line,end='',flush=True)
print('exit',p.wait(),'· %.0f دقيقة'%((time.time()-t0)/60),flush=True)
