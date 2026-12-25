# يولّد عيّنات «بحث بالتلاوة»: مقاطع قصيرة (٣–٧ كلمات) من قرّاء وظروف مختلفة، ويحفظ ما سمعه النموذج لكل مقطع مع الآية الصحيحة
#   MU_ONNX=<model> python vs_gen.py <out.json>
import sys,os,json,random,urllib.request,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
out=sys.argv[1];random.seed(11);rs=np.random.default_rng(0)
def mq_t(read,s):
    d=json.loads(urllib.request.urlopen(urllib.request.Request(f"https://www.mp3quran.net/api/v3/ayat_timing?surah={s}&read={read}",headers={'User-Agent':'Mozilla/5.0'}),timeout=40).read())
    return {e['ayah']:(e['start_time']/1000,e['end_time']/1000) for e in d if e['ayah']>=1}
def rev(x,rt,wet):
    n=int(16000*rt*1.2);h=rs.normal(0,1,n)*np.exp(-6.9*np.arange(n)/16000/rt);h/=np.sqrt((h**2).sum());m=len(x)+n-1;N=1<<(m-1).bit_length()
    y=np.fft.irfft(np.fft.rfft(x,N)*np.fft.rfft(h,N),N)[:len(x)];x=x+wet*y;return (x/max(1e-6,float(np.abs(x).max()))*0.9).astype(np.float32)
SETS=[('العفاسي','hafs-20',[67,36],''),('السديس','hafs-12',[67,36],''),('حدر علوان','hafs-901',[67,36],''),('المعيقلي','hafs-14',[67],''),
      ('علي جابر','mq-76',[67,78],''),('الثبيتي','mq-49',[67,78],''),('الكلباني','mq-160',[67,78],''),('المقرن','mq-257',[67,78],''),('حدر الشريمي','mq-218',[67],''),
      ('جابر+صدى0.5','mq-76',[67],'rev0.5'),('جابر+صدى1.0','mq-76',[67],'rev1.0'),('العفاسي×1.5','hafs-20',[67],'x1.5')]
R=[]
for name,rid,surahs,fx in SETS:
    for s in surahs:
        tempo=1.5 if fx=='x1.5' else 1.0;x=audio(rid,s,tempo)
        if fx.startswith('rev'):x=rev(x,float(fx[3:]),0.5 if fx=='rev0.5' else 0.7)
        nay=0
        while f'{s}:{nay+1}' in PHON:nay+=1
        if 'wt' in REC[rid]:
            T=timing(rid,s);span=lambda a,w0,n:(T[a][w0]/1000/tempo-0.1,(T[a][w0+n]/1000 if w0+n<len(T[a]) else (T[a+1][0]/1000 if a+1<nay else len(x)*tempo/16000))/tempo-0.02);nw=lambda a:len(T[a])
        else:
            M=mq_t(REC[rid]['read'],s);W=[PHON[f'{s}:{a+1}'].split('|') for a in range(nay)]
            def span(a,w0,n):
                t0,t1=M[a+1];L=[len(w) for w in W[a]];c=np.cumsum([0]+L)/sum(L);return (t0+(t1-t0)*c[w0]-0.05,t0+(t1-t0)*c[w0+n])
            nw=lambda a:len(W[a])
        picks=[]
        for _ in range(600):
            a=random.randrange(nay);n=random.choice([3,4,5,6,7])
            if nw(a)<n:continue
            w0=random.randrange(0,nw(a)-n+1);picks.append((a,w0,n))
            if len(picks)>=(36 if len(surahs)==1 else 20):break
        for a,w0,n in picks:
            t0,t1=span(a,w0,n);seg=np.concatenate([np.zeros(4800,np.float32),x[int(max(0,t0)*16000):int(t1*16000)],np.zeros(16000,np.float32)])
            if len(seg)<16000*1.6:continue
            g=greedy(logprobs(seg[:16000*12]));R.append({'set':name,'key':f'{s}:{a+1}','w0':w0,'n':n,'s':''.join(c for c,_,_ in g),'dur':round(len(seg)/16000-1.3,2)})
        print(name,s,len(R),flush=True)
json.dump(R,open(out,'w'),ensure_ascii=False);print('saved',len(R))
