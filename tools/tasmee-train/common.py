# مشترك بين التجهيز والتدريب والتصدير: بناء النموذج، الميل، وأبجدية الرموز
import json,numpy as np,torch
from transformers import WhisperConfig,WhisperModel
from safetensors.torch import load_file,save_file
from modeling import HifzStudent,PHONEMES
SYM={c:i+1 for i,c in enumerate(PHONEMES)}
def build(weights=None):
    # حجم النموذج يُستنتج من ملف الأوزان (base: 6 طبقات×512، small: 12×768 …)
    d,n=512,6;sd=load_file(weights) if weights else None
    if sd:d=sd['enc.conv1.weight'].shape[0];n=1+max(int(k.split('.')[2]) for k in sd if k.startswith('enc.layers.'))
    cfg=WhisperConfig(vocab_size=51865,num_mel_bins=80,d_model=d,encoder_layers=n,encoder_attention_heads=d//64,encoder_ffn_dim=4*d,
                      decoder_layers=1,decoder_attention_heads=d//64,decoder_ffn_dim=4*d,max_source_positions=1500,max_target_positions=448)
    m=HifzStudent(WhisperModel(cfg).encoder)
    if weights:
        miss=m.load_state_dict(sd,strict=True)
    return m
_fe=None
def mel_of(audio,lead=0.4):
    # نفس تجهيز التطبيق: 0.4 ث صمت قبل وبعد، ثم log-mel على طريقة Whisper بلا حشو إلى 30 ث
    global _fe
    if _fe is None:
        from faster_whisper.feature_extractor import FeatureExtractor
        _fe=FeatureExtractor(feature_size=80)
    L=int(16000*lead);a=np.concatenate([np.zeros(L,np.float32),audio.astype(np.float32),np.zeros(L,np.float32)])
    mel=_fe(a,padding=0);return mel[:,:min(3000,mel.shape[1]//2*2)].astype(np.float32)
