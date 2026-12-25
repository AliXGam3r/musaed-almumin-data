#!/bin/bash
# تشخيص الحذف: bash diag.sh <model.onnx>
H=$(cd "$(dirname "$0")" && pwd)
export MU_GATE_HOME=$H MU_ONNX=$1 OMP_NUM_THREADS=2 MU_N=${MU_N:-10}
python -u $H/dbg_del.py hafs-12 67
python -u $H/dbg_del.py hafs-901 36
