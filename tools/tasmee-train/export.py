# تصدير النموذج المدرَّب بصيغة التطبيق: ONNX (mel + riwaya → logprobs) ثم نسخة مضغوطة int8، مع قياس الفرق بينهما
import os,sys,json,time,collections,random,numpy as np,torch
HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
from common import build,PHONEMES
from units import uer,cer
class Wrap(torch.nn.Module):
    def __init__(self,m):super().__init__();self.m=m
    def forward(self,mel,riwaya):
        return self.m.heads['phonemes'](self.m.encode(mel,None,riwaya)).log_softmax(-1)
def export(weights,fp32,int8):
    w=Wrap(build(weights).eval());mel=torch.randn(1,80,600);rw=torch.zeros(1,dtype=torch.long)
    kw=dict(input_names=['mel','riwaya'],output_names=['logprobs'],dynamic_axes={'mel':{0:'b',2:'t'},'riwaya':{0:'b'},'logprobs':{0:'b',1:'f'}},opset_version=17)
    with torch.no_grad():
        try:torch.onnx.export(w,(mel,rw),fp32,dynamo=False,**kw)
        except TypeError:torch.onnx.export(w,(mel,rw),fp32,**kw)
    info={'fp32_bytes':os.path.getsize(fp32)}
    try:
        from onnxruntime.quantization import quantize_dynamic,QuantType
        quantize_dynamic(fp32,int8,weight_type=QuantType.QUInt8);info['int8_bytes']=os.path.getsize(int8)
        import onnx;c=collections.Counter(n.op_type for n in onnx.load(int8).graph.node);info['int8_ops']={k:c[k] for k in ('MatMulInteger','ConvInteger','DynamicQuantizeLinear','MatMul','Conv')}
    except Exception as e:info['int8_error']=repr(e)[:300]
    return info
def greedy(lo):
    ids=lo.argmax(-1).tolist();o=[];prev=0
    for i in ids:
        if i!=prev and i!=0:o.append(PHONEMES[i-1])
        prev=i
    return ''.join(o)
def eval_onnx(path,sets,limit=400):
    # نفس مقاطع التحقق، مقطعاً مقطعاً كما يعمل التطبيق (بلا دفعات)
    import onnxruntime as ort
    from train import Shards,make
    so=ort.SessionOptions();so.intra_op_num_threads=4;S=ort.InferenceSession(path,so,providers=['CPUExecutionProvider']);out={}
    for name in sets:
        sh=Shards(name)
        if not sh.items:continue
        idx=list(range(len(sh.items)));random.Random(1).shuffle(idx);idx=idx[:limit];R=[0,0,0,0];rng=random.Random(0);t0=time.time();sec=0
        for i in idx:
            m,ids,lab,role=make(sh,i,False,rng);lo=S.run(None,{'mel':m[None],'riwaya':np.zeros(1,np.int64)})[0][0];h=greedy(lo)
            _,d,n=uer(h,lab);cd,cn=cer(h,lab);R[0]+=d;R[1]+=n;R[2]+=cd;R[3]+=cn;sec+=m.shape[1]/100
        out[name]={'uer':round(100*R[0]/max(1,R[1]),3),'cer':round(100*R[2]/max(1,R[3]),3),'clips':len(idx),'rtf':round((time.time()-t0)/max(1,sec),4)}
    return out
if __name__=='__main__':
    run=sys.argv[1];tag=sys.argv[2];outd=sys.argv[3];os.makedirs(outd,exist_ok=True)
    fp=f'{run}/{tag}-fp32.onnx';i8=f'{outd}/{tag}-int8.onnx';info=export(f'{run}/best.safetensors',fp,i8)
    sets=('valhadr','valslow','valstyle');info['fp32']=eval_onnx(fp,sets)
    if os.path.exists(i8):info['int8']=eval_onnx(i8,sets)
    try:info['base_int8']=eval_onnx(HERE+'/base/model-int8.onnx',sets) if os.path.exists(HERE+'/base/model-int8.onnx') else None
    except Exception as e:info['base_int8']=repr(e)[:200]
    info['best']=json.load(open(f'{run}/best.json'));json.dump(info,open(f'{outd}/{tag}-report.json','w'),ensure_ascii=False,indent=1);print(json.dumps(info,ensure_ascii=False)[:3000])
