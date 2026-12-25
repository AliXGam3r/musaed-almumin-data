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
def diag_join(path,name='valslow',limit=60):
    # أين يخطئ النموذج في التلاوة المتصلة؟ عند الوقفات (± بضعة رموز حول نهاية كل نفَس) أم داخل الكلام، وأشهر ما يسمعه عند الوقفة
    import onnxruntime as ort,edlib,re
    from train import Shards,make,plan,raw
    so=ort.SessionOptions();so.intra_op_num_threads=4;S=ort.InferenceSession(path,so,providers=['CPUExecutionProvider']);sh=Shards(name)
    its,_=plan(sh,'join',random.Random(0));random.Random(1).shuffle(its);its=its[:limit];C=collections.Counter();pairs=collections.Counter()
    for it in its:
        m,ids,lab,role,lab0=make(sh,it,'join',random.Random(it[0]*13+5));h=raw(greedy(S.run(None,{'mel':m[None],'riwaya':np.zeros(1,np.int64)})[0][0]));r=raw(lab)
        pos=[];acc=0
        for i in it[:-1]:acc+=len(raw(sh.items[i][1]['lab']));pos.append(acc)
        near=[any(-8<=j-q<4 for q in pos) for j in range(len(r)+1)];al=edlib.align(h,r,task='path');hi=0;ri=0;r2h=[0]*(len(r)+1)
        for n,op in re.findall(r'(\d+)([=XID])',al['cigar'] or ''):
            for _ in range(int(n)):
                if op=='=':r2h[ri]=hi;hi+=1;ri+=1
                elif op=='X':C['near_X' if near[ri] else 'far_X']+=1;r2h[ri]=hi;hi+=1;ri+=1
                elif op=='I':C['near_I' if near[min(ri,len(r))] else 'far_I']+=1;hi+=1
                else:C['near_D' if near[ri] else 'far_D']+=1;r2h[ri]=hi;ri+=1
        r2h[len(r)]=len(h);C['n_near']+=sum(near[:len(r)]);C['n_far']+=len(r)-sum(near[:len(r)]);C['junctions']+=len(pos)
        for q in pos:
            a_=max(0,q-8);rs=r[a_:q];hs=h[r2h[a_]:r2h[q]]
            if rs!=hs:pairs[(rs,hs)]+=1;C['junc_bad']+=1
    en=C['near_X']+C['near_I']+C['near_D'];ef=C['far_X']+C['far_I']+C['far_D']
    return {'set':name,'items':len(its),'junctions':C['junctions'],'junc_bad%':round(100*C['junc_bad']/max(1,C['junctions']),1),'near_err%':round(100*en/max(1,C['n_near']),2),'far_err%':round(100*ef/max(1,C['n_far']),2),
            'near':{k:C['near_'+k] for k in 'XID'},'far':{k:C['far_'+k] for k in 'XID'},'top':[f'{a}→{b}×{n}' for (a,b),n in pairs.most_common(6)]}
if __name__=='__main__':
    run=sys.argv[1];tag=sys.argv[2];outd=sys.argv[3];os.makedirs(outd,exist_ok=True);LIMN=int(os.environ.get('MU_EVAL_LIMIT','120'))
    fp=f'{run}/{tag}-fp32.onnx';i8=f'{outd}/{tag}-int8.onnx';info=export(f'{run}/best.safetensors',fp,i8)
    import glob;sets=tuple(sorted({os.path.basename(f).split('_')[0] for f in glob.glob(os.environ.get('MU_OUT',HERE+'/data')+'/val*_*.json')}))
    if os.environ.get('MU_EVAL_FP32')=='1':info['fp32']=eval_onnx(fp,sets,LIMN)
    if os.path.exists(i8):info['int8']=eval_onnx(i8,sets,LIMN)
    # قياس النموذج الأساس على البيانات نفسها مرة واحدة (يُحفظ)
    bc='/tmp/base_eval_%s_%d.json'%(os.path.basename(os.environ.get('MU_OUT','data').rstrip('/')),LIMN)
    try:
        if os.path.exists(bc):info['base_int8']=json.load(open(bc))
        elif os.path.exists(HERE+'/base/model-int8.onnx'):info['base_int8']=eval_onnx(HERE+'/base/model-int8.onnx',sets,LIMN);json.dump(info['base_int8'],open(bc,'w'))
    except Exception as e:info['base_int8']=repr(e)[:200]
    try:
        if os.path.exists(i8):info['diag']=[diag_join(i8,n) for n in ('valslow','valhadr')]
        bd=bc.replace('base_eval','base_diag')
        if os.path.exists(bd):info['base_diag']=json.load(open(bd))
        elif os.path.exists(HERE+'/base/model-int8.onnx'):info['base_diag']=[diag_join(HERE+'/base/model-int8.onnx',n) for n in ('valslow','valhadr')];json.dump(info['base_diag'],open(bd,'w'),ensure_ascii=False)
    except Exception as e:info['diag_error']=repr(e)[:300]
    info['best']=json.load(open(f'{run}/best.json'));json.dump(info,open(f'{outd}/{tag}-report.json','w'),ensure_ascii=False,indent=1)
    def brief(ev):
        return ' | '.join(f"{k} x{x['xer']:.2f} c{x['cer']:.2f}"+(f" أمانة{x['faith']:.0f}/تصحيح{x['auto']:.0f}" if 'faith' in x else '') for k,x in ev.items())
    print('حجم int8:',info.get('int8_bytes'),'· عمليات:',info.get('int8_ops'),info.get('int8_error',''))
    for k in ('fp32','int8','base_int8'):
        if isinstance(info.get(k),dict):print(k+':',brief(info[k]))
    for k in ('diag','base_diag'):
        for d in info.get(k) or []:print(k,d['set'],'· وقفات',d['junctions'],'· وقفات فيها خطأ',d['junc_bad%'],'% · خطأ قرب الوقفة',d['near_err%'],'% (X/I/D',d['near'],') · بعيداً',d['far_err%'],'% ·',' '.join(d['top']))
    if info.get('diag_error'):print('diag_error',info['diag_error'])
    print('أفضل دورة:',info['best'].get('epoch'))
