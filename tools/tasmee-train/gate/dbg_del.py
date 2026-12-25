# أين تقع الحروف المحذوفة في التفريغ المتصل؟ (آخر الآية أم وسطها)  —  python dbg_del.py <rid> <surah>
import sys,os,collections
sys.path.insert(0,os.environ.get('MU_GATE_HOME') or '/home/claude/tasmee/bench')
from lib import *
import b1
rid=sys.argv[1];s=int(sys.argv[2]);x=audio(rid,s);dec=decode_long(x)
W=b1.surah_words(s);pre=PHON['1:1'].split('|') if s not in(1,9) else []
words=pre+[w for w,_,_ in W];fin=[False]*len(pre)+[l for _,_,l in W];ay=[0]*len(pre)+[a for _,a,_ in W]
H=units(''.join(c for c,_,_ in dec));R=ref_units(words);ops=galign(H,R)
heard=collections.defaultdict(list);dele=collections.defaultdict(list);last=0
for op,h,r in ops:
    if r is not None:last=r[3]
    if op in('=','S'):heard[r[3]].append(h[1]*h[2])
    elif op=='D':
        heard[r[3]].append('·')
        if r[0]=='C':dele[r[3]].append(r[1])
    else:heard[last].append('+'+h[1]*h[2])
nd=sum(len(v) for v in dele.values());nf=sum(len(v) for w,v in dele.items() if fin[w])
nb=sum(len(v) for w,v in dele.items() if w+1<len(words) and fin[w] is False and fin[w+1])
print(REC[rid]['name'],'س',s,'| حروف محذوفة',nd,'| منها في آخر كلمة من الآية',nf,'| في الكلمة قبل الأخيرة',nb,'| كلمات فيها حذف',len(dele))
print('أكثر المحذوف:',' '.join(f'{c}×{n}' for c,n in collections.Counter(ch for v in dele.values() for ch in v).most_common(12)))
print('— أواخر الآيات (المطلوب ← المسموع):');k=0
for w in range(len(words)):
    if fin[w] and k<int(os.environ.get('MU_N',14)):
        k+=1;print(f' {ay[w]}:',words[w-1] if w else '',words[w],'←',''.join(heard[w-1]) if w else '',''.join(heard[w]))
print('— حذف في غير آخر الآية:');k=0
for w in sorted(dele):
    if not fin[w] and k<10:k+=1;print(f' {ay[w]}:',words[w],'←',''.join(heard[w]),'| بعدها:',words[w+1] if w+1<len(words) else '')
