# متوسط أوزان عدة تدريبات انطلقت من النموذج نفسه (بذور مختلفة):  python soup.py <out.safetensors> <a.safetensors> <b.safetensors> ...
import sys,torch
from safetensors.torch import load_file,save_file
out=sys.argv[1];fs=sys.argv[2:];sd=None
for f in fs:
    d=load_file(f)
    if sd is None:sd={k:(v.double() if v.is_floating_point() else v) for k,v in d.items()}
    else:
        for k,v in d.items():
            if v.is_floating_point():sd[k]=sd[k]+v.double()
sd={k:((v/len(fs)).float() if v.is_floating_point() else v) for k,v in sd.items()};save_file(sd,out);print('soup of',len(fs),'->',out)
