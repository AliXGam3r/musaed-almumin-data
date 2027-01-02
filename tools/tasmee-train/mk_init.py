# أوزان بداية لنموذج أكبر: مشفّر Whisper الأصلي (رخصة Apache-2.0/MIT) + رؤوس جديدة؛ الرأس الصوتي يُدرَّب من الصفر.  mk_init.py openai/whisper-small out.safetensors
import sys,torch
from transformers import WhisperModel
from safetensors.torch import save_file
from modeling import HifzStudent
torch.manual_seed(7);m=HifzStudent(WhisperModel.from_pretrained(sys.argv[1]).encoder)
save_file({k:v.contiguous().float() for k,v in m.state_dict().items()},sys.argv[2]);print(sum(p.numel() for p in m.parameters())/1e6,'M')
