# مشترك بين التجهيز والتدريب والتصدير: بناء النموذج، الميل، وأبجدية الرموز
import json,numpy as np,torch
from transformers import WhisperConfig,WhisperModel
from safetensors.torch import load_file,save_file
from modeling import HifzStudent,PHONEMES
SYM={c:i+1 for i,c in enumerate(PHONEMES)}
def build(weights=None):
    cfg=WhisperConfig(vocab_size=51865,num_mel_bins=80,d_model=512,encoder_layers=6,encoder_attention_heads=8,encoder_ffn_dim=2048,
                      decoder_layers=1,decoder_attention_heads=8,decoder_ffn_dim=2048,max_source_positions=1500,max_target_positions=448)
    m=HifzStudent(WhisperModel(cfg).encoder)
    if weights:
        sd=load_file(weights);miss=m.load_state_dict(sd,strict=True)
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
