#!/bin/bash
# بوابة القبول على جهاز بعيد: bash run.sh <model.onnx> <tag> [all|model|qdat]
set -e
H=$(cd "$(dirname "$0")" && pwd); M=$1; TAG=$2; WHAT=${3:-all}
if [ "$WHAT" != "model" ]; then
  mkdir -p /tmp/qdat
  for f in train-00000-of-00002.parquet train-00001-of-00002.parquet; do
    [ -s /tmp/qdat/$f ] || wget -q "https://huggingface.co/datasets/obadx/qdat/resolve/main/data/$f" -O /tmp/qdat/$f
  done
fi
export MU_GATE_HOME=$H MU_QDAT=/tmp/qdat MU_ONNX=$M OMP_NUM_THREADS=2
python -u $H/gate.py $TAG $WHAT | cut -c1-118
python - <<PY
import json
B=json.load(open('$H/gate_base.json'));N=json.load(open('$H/gate_$TAG.json'))
if N.get('model'):
    print('CASE | cons base>new | vowel | madd_miss | sub del ins')
    for k,b in B['model'].items():
        n=N['model'].get(k)
        if n:print(k.replace('hafs-','h').replace('/1.0',''),'|',b['cons_err%'],'>',n['cons_err%'],'|',b['vowel_err%'],'>',n['vowel_err%'],'|',b['madd_miss%'],'>',n['madd_miss%'],'| s',b['C_sub'],'>',n['C_sub'],'d',b['C_del'],'>',n['C_del'],'i',b['C_ins'],'>',n['C_ins'])
    print('CASE | قصر مدّ (متصل/لازم) | غنّة ناقصة | شدّة ساقطة | شدّة زائدة   — إنذار كاذب متوقَّع في تلاوة صحيحة، أساس>جديد')
    for k,b in B['model'].items():
        n=N['model'].get(k)
        if n and 'ghunna_short%' in n:print(k,'|',b['madd_short%'],'>',n['madd_short%'],'|',b['ghunna_short%'],'>',n['ghunna_short%'],'|',b['shadda_miss%'],'>',n['shadda_miss%'],'|',b['shadda_extra%'],'>',n['shadda_extra%'])
if N.get('qdat'):
    for r in ('noon','ikhfa','madd'):print('QDAT',r,'caught',B['qdat'][r]['caught%'],'>',N['qdat'][r]['caught%'],'false',B['qdat'][r]['false%'],'>',N['qdat'][r]['false%'])
    print('QDAT avg_dist',B['qdat']['avg_dist'],'>',N['qdat']['avg_dist'],'unaligned',B['qdat']['unaligned'],'>',N['qdat']['unaligned'])
PY
