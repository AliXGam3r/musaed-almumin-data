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
def eval_onnx(path,sets,limit=300):
    # نفس مقاطع التحقق، مثالاً مثالاً كما يعمل التطبيق (بلا دفعات): مفردة، ومضمومة متصلة (+J)، وبأخطاء طول مصنوعة (+P)
    import onnxruntime as ort
    from train import Shards,make,plan,Meter
    so=ort.SessionOptions();so.intra_op_num_threads=4;S=ort.InferenceSession(path,so,providers=['CPUExecutionProvider']);out={}
    for name in sets:
        sh=Shards(name)
        if not sh.items:continue
        for mode,suf in (('single',''),('join','+J'),('pert','+P')):
            if mode=='pert' and not any(c.get('tk') for _,c in sh.items):continue
            its,_=plan(sh,mode,random.Random(0))
            if not its:continue
            random.Random(1).shuffle(its);its=its[:limit if mode!='join' else max(40,limit//3)];M=Meter();t0=time.time();sec=0
            for it in its:
                m,ids,lab,role,lab0=make(sh,it,mode,random.Random(it[0]*13+5));lo=S.run(None,{'mel':m[None],'riwaya':np.zeros(1,np.int64)})[0][0]
                M.add(greedy(lo),lab,lab0);sec+=m.shape[1]/100
            o=M.out();o['clips']=len(its);o['rtf']=round((time.time()-t0)/max(1,sec),4);out[name+suf]=o
    return out
if __name__=='__main__':
    run=sys.argv[1];tag=sys.argv[2];outd=sys.argv[3];os.makedirs(outd,exist_ok=True);LIMN=int(os.environ.get('MU_EVAL_LIMIT','120'))
    fp=f'{run}/{tag}-fp32.onnx';i8=f'{outd}/{tag}-int8.onnx';info=export(f'{run}/best.safetensors',fp,i8)
    sets=('valhadr','valslow','valstyle')
    if os.environ.get('MU_EVAL_FP32')=='1':info['fp32']=eval_onnx(fp,sets,LIMN)
    if os.path.exists(i8):info['int8']=eval_onnx(i8,sets,LIMN)
    # قياس النموذج الأساس على البيانات نفسها مرة واحدة (يُحفظ)
    bc='/tmp/base_eval_%s_%d.json'%(os.path.basename(os.environ.get('MU_OUT','data').rstrip('/')),LIMN)
    try:
        if os.path.exists(bc):info['base_int8']=json.load(open(bc))
        elif os.path.exists(HERE+'/base/model-int8.onnx'):info['base_int8']=eval_onnx(HERE+'/base/model-int8.onnx',sets,LIMN);json.dump(info['base_int8'],open(bc,'w'))
    except Exception as e:info['base_int8']=repr(e)[:200]
    info['best']=json.load(open(f'{run}/best.json'));json.dump(info,open(f'{outd}/{tag}-report.json','w'),ensure_ascii=False,indent=1)
    def brief(ev):
        return ' | '.join(f"{k} x{x['xer']:.2f} c{x['cer']:.2f}"+(f" أمانة{x['faith']:.0f}/تصحيح{x['auto']:.0f}" if 'faith' in x else '') for k,x in ev.items())
    print('حجم int8:',info.get('int8_bytes'),'· عمليات:',info.get('int8_ops'),info.get('int8_error',''))
    for k in ('fp32','int8','base_int8'):
        if isinstance(info.get(k),dict):print(k+':',brief(info[k]))
    print('أفضل دورة:',info['best'].get('epoch'))
