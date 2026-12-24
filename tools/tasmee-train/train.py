# تدريب إضافي للنموذج الصوتي على بياناتنا المجهّزة. الهدف: أن يسمع التلاوة السريعة (الحدر) وأساليب المعلّم والمجوّد
# بدقة أعلى، دون أن يفقد دقته في المرتّل ولا قدرته على سماع الخطأ كما قيل (لذلك نضيف أمثلة «خطأ مصنوع»: حذف كلمة/تكرارها/تبديل كلمتين).
import os,sys,json,glob,math,random,time,collections,numpy as np,torch,torch.nn.functional as F
HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
from common import build,PHONEMES,SYM
from units import uer,cer
from safetensors.torch import save_file
DATA=os.environ.get('MU_OUT',HERE+'/data');RUN=os.environ.get('MU_RUN',HERE+'/run');os.makedirs(RUN,exist_ok=True)
A=dict(epochs=6,lr_enc=3e-5,lr_head=3e-4,warm=300,frames=56000,workers=3,p_crop=0.3,p_splice=0.15,seed=7,max_steps=0,wd=0.01,max_min=0.0,threads=0)
for k,v in os.environ.items():
    if k.startswith('MU_A_'):A[k[5:].lower()]=type(A[k[5:].lower()])(v)
VOW='َُِاۦۥ'
class Shards:
    def __init__(self,prefix):
        self.M=[];self.items=[]
        for jf in sorted(glob.glob(f'{DATA}/{prefix}_*.json')):
            d=json.load(open(jf))['clips']
            if not d:continue
            self.M.append(jf[:-5]+'.mel.npy');k=len(self.M)-1
            for c in d:self.items.append((k,c))
        self._mm={}
    def mel(self,k,o):
        if k not in self._mm:self._mm[k]=np.load(self.M[k],mmap_mode='r')
        return np.array(self._mm[k][:,o[0]:o[1]],dtype=np.float32)
def tempo_range(role):
    return {'hadr':(0.5,0.92,1.12),'fast':(0.7,0.95,1.6),'slow':(0.65,0.95,2.0),'style':(0.5,0.95,1.6)}[role]
def normalize(r):
    r=np.maximum(r,r.max()-8.0);return (r+4.0)/4.0
def make(sh,idx,train,rng):
    k,c=sh.items[idx];m=sh.mel(k,c['o']);pw=list(c['pw']);wb=c['wb'];n=len(pw);T=m.shape[1]
    lab=c['lab']
    if train and n>=4 and all(b[0]>=0 for b in wb):
        # حدود الكلمات بإطارات الـmel (منتصف المسافة بين كلمتين)
        cut=[0]+[int(wb[i][1]+wb[i+1][0]+1) for i in range(n-1)]+[T]   # (f1+f0)/2 ×2
        cut=[min(T,max(0,x)) for x in cut];okv=[bool(w) and w[-1] in VOW for w in pw]
        u=rng.random()
        if u<A['p_splice']:
            cand=[i for i in range(1,n-1) if okv[i-1] and okv[i]];op=rng.choice(['del','rep','swap'])
            if op=='swap':cand=[i for i in cand if i+1<n-1 and okv[i+1]]
            if cand:
                i=rng.choice(cand);seg=lambda a,b:m[:,cut[a]:cut[b]]
                if op=='del':m=np.concatenate([seg(0,i),seg(i+1,n)],1);pw=pw[:i]+pw[i+1:]
                elif op=='rep':m=np.concatenate([seg(0,i+1),seg(i,n)],1);pw=pw[:i+1]+pw[i:]
                else:m=np.concatenate([seg(0,i),seg(i+1,i+2),seg(i,i+1),seg(i+2,n)],1);pw=pw[:i]+[pw[i+1],pw[i]]+pw[i+2:]
                lab=''.join(pw)
        elif u<A['p_splice']+A['p_crop']:
            i=rng.randrange(0,n-1);j=rng.randrange(i+1,n)
            if (j-i+1)<n and cut[j+1]-cut[i]>=120:m=m[:,cut[i]:cut[j+1]];lab=''.join(pw[i:j+1])
    if not lab:lab=c['lab'];m=sh.mel(k,c['o'])
    ids=[SYM[ch] for ch in lab];need=len(ids)+sum(1 for a,b in zip(ids,ids[1:]) if a==b)
    if train:
        p,lo,hi=tempo_range(c['role'])
        if rng.random()<p:
            r=rng.uniform(lo,hi);nt=int(round(m.shape[1]/r));nt=max(nt,int(2*1.25*need)+8)
            if nt!=m.shape[1]:m=F.interpolate(torch.from_numpy(m)[None],size=nt,mode='linear',align_corners=False)[0].numpy()
        S=float(np.percentile(m,90))
        if rng.random()<0.3:   # ضجيج خفيف
            snr=rng.uniform(12,35);tilt=rng.uniform(-1.5,0.5);nz=(S-snr/10)+tilt*(np.arange(80)[:,None]/80-0.5)+np.random.default_rng(rng.randrange(2**31)).normal(0,0.12,m.shape).astype(np.float32)
            m=np.log10(np.power(10.0,m)+np.power(10.0,nz)).astype(np.float32)
        if rng.random()<0.5:m=m+rng.uniform(-1.0,0.3)
        if rng.random()<0.1:   # صوت شبيه بسماعة الهاتف
            g=np.zeros((80,1),np.float32);g[56:]-=rng.uniform(1.5,4);g[:5]-=rng.uniform(0.5,2);m=m+g
        if rng.random()<0.15:
            w=rng.randrange(2,7);b0=rng.randrange(0,80-w);m=m.copy();m[b0:b0+w]=m.min()
        pa,pb=rng.randrange(20,80),rng.randrange(20,80)
    else:pa=pb=40
    m=np.concatenate([np.full((80,pa),-10.0,np.float32),np.maximum(m,-10.0),np.full((80,pb),-10.0,np.float32)],1)
    if m.shape[1]>3000:m=m[:,:3000]
    if m.shape[1]%2:m=m[:,:-1]
    return normalize(m).astype(np.float32),ids,lab,c['role']
class DS(torch.utils.data.Dataset):
    def __init__(self,sh,batches,train):self.sh=sh;self.b=batches;self.train=train
    def __len__(self):return len(self.b)
    def __getitem__(self,i):
        rng=random.Random((torch.initial_seed()+i*7919)%2**31) if self.train else random.Random(i)
        its=[make(self.sh,j,self.train,rng) for j in self.b[i]];T=max(x[0].shape[1] for x in its)
        mel=np.zeros((len(its),80,T),np.float32);fr=[]
        for q,x in enumerate(its):
            t=x[0].shape[1];mel[q,:,:t]=x[0];mel[q,:,t:]=x[0].min();fr.append(t)
        return torch.from_numpy(mel),torch.tensor(fr),[x[1] for x in its],[x[2] for x in its],[x[3] for x in its]
def batches(sh,budget,shuffle,rng):
    order=sorted(range(len(sh.items)),key=lambda i:sh.items[i][1]['o'][1]-sh.items[i][1]['o'][0]);out=[];cur=[];mx=0
    for i in order:
        t=sh.items[i][1]['o'][1]-sh.items[i][1]['o'][0]+160
        if cur and max(mx,t)*(len(cur)+1)>budget:out.append(cur);cur=[];mx=0
        cur.append(i);mx=max(mx,t)
    if cur:out.append(cur)
    if shuffle:rng.shuffle(out)
    return out
def loader(sh,train,rng):
    b=batches(sh,A['frames'],train,rng)
    return torch.utils.data.DataLoader(DS(sh,b,train),batch_size=None,shuffle=False,num_workers=A['workers'],persistent_workers=False,prefetch_factor=4 if A['workers'] else None)
def greedy_ids(lo,n):
    ids=lo[:n].argmax(-1).tolist();o=[];prev=0
    for i in ids:
        if i!=prev and i!=0:o.append(PHONEMES[i-1])
        prev=i
    return ''.join(o)
@torch.no_grad()
def evaluate(model,sh,dev):
    model.eval();R=collections.defaultdict(lambda:[0,0,0,0]);rng=random.Random(0)
    for mel,fr,ids,labs,roles in loader(sh,False,rng):
        mel=mel.to(dev);fr=fr.to(dev)
        with torch.autocast('cuda',dtype=torch.float16,enabled=dev=='cuda'):
            lo=model(mel,frames=fr,riwaya=torch.zeros(len(fr),dtype=torch.long,device=dev))['phonemes']
        lo=lo.float().cpu();nf=((fr+1)//2).cpu().tolist()
        for q in range(len(labs)):
            h=greedy_ids(lo[q],nf[q]);_,d,n=uer(h,labs[q]);cd,cn=cer(h,labs[q]);r=R[roles[q]];r[0]+=d;r[1]+=n;r[2]+=cd;r[3]+=cn
    return {k:{'uer':round(100*v[0]/max(1,v[1]),3),'cer':round(100*v[2]/max(1,v[3]),3),'units':v[1]} for k,v in R.items()}
def main():
    torch.manual_seed(A['seed']);rng=random.Random(A['seed']);dev='cuda' if torch.cuda.is_available() else 'cpu'
    if A['threads']:torch.set_num_threads(A['threads'])
    tr=Shards('train');va={k:Shards(k) for k in ('valhadr','valslow','valstyle')};va={k:v for k,v in va.items() if v.items}
    hrs=sum(c['dur'] for _,c in tr.items)/3600;print(f'train clips {len(tr.items)} = {hrs:.1f} h | val',{k:len(v.items) for k,v in va.items()},'| args',A,flush=True)
    model=build(os.environ.get('MU_W',HERE+'/base/model.safetensors')).to(dev)
    for n,p in model.named_parameters():p.requires_grad=n.startswith('enc.') or n.startswith('heads.phonemes')
    opt=torch.optim.AdamW([{'params':[p for n,p in model.named_parameters() if n.startswith('enc.')],'lr':A['lr_enc']},{'params':list(model.heads['phonemes'].parameters()),'lr':A['lr_head']}],weight_decay=A['wd'])
    nb=len(batches(tr,A['frames'],False,rng));total=A['max_steps'] or nb*A['epochs'];base=[g['lr'] for g in opt.param_groups]
    def lr_at(s):return (s+1)/A['warm'] if s<A['warm'] else 0.1+0.9*0.5*(1+math.cos(math.pi*min(1.0,(s-A['warm'])/max(1,total-A['warm']))))
    scaler=torch.amp.GradScaler('cuda',enabled=dev=='cuda');log=open(RUN+'/train_log.jsonl','a')
    def score(ev):return sum(v['cer']*2+v['uer'] for v in ev.values())/max(1,len(ev))
    ev0={k:evaluate(model,v,dev) for k,v in va.items()};ev0f={k:list(v.values())[0] if len(v)==1 else v for k,v in ev0.items()}
    print('قبل التدريب:',json.dumps(ev0,ensure_ascii=False),flush=True);log.write(json.dumps({'epoch':0,'val':ev0})+'\n');log.flush()
    flat=lambda ev:{k+'/'+r:x for k,v in ev.items() for r,x in v.items()}
    best=score(flat(ev0));save_file(model.state_dict(),RUN+'/best.safetensors');json.dump({'epoch':0,'val':ev0},open(RUN+'/best.json','w'));step=0;t0=time.time();stop=False
    for ep in range(1,A['epochs']+1):
        model.train();ls=0;ln=0
        for mel,fr,ids,labs,roles in loader(tr,True,rng):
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
        ev={k:evaluate(model,v,dev) for k,v in va.items()};sc=score(flat(ev))
        print(f'بعد الدورة {ep}: loss {ls/max(1,ln):.4f} |',json.dumps(ev,ensure_ascii=False),f'| score {sc:.3f} (best {best:.3f}) | {time.time()-t0:.0f}s',flush=True)
        log.write(json.dumps({'epoch':ep,'loss':ls/max(1,ln),'val':ev,'score':sc})+'\n');log.flush()
        save_file(model.state_dict(),RUN+f'/ep{ep}.safetensors')
        if sc<best:best=sc;save_file(model.state_dict(),RUN+'/best.safetensors');json.dump({'epoch':ep,'val':ev},open(RUN+'/best.json','w'))
        if (A['max_steps'] and step>=A['max_steps']) or stop:break
    print('DONE best',best,flush=True)
if __name__=='__main__':main()
