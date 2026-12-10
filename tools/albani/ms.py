# يربط السلسلة الصحيحة بأحاديث كتبنا: تطابق المتن + ذكر كتابنا في تخريج الألباني، أو إحالة صحيح الجامع نفسه إلى «الصحيحة رقم»
import json,re,sys,collections,gzip
sys.path.insert(0,'/home/claude/had/albx')
from core import *
S=json.load(open('silsila.json',encoding='utf8'));J=json.load(open('jami.json',encoding='utf8'));JL=json.load(open('jami_links.json'))
AD=str.maketrans('٠١٢٣٤٥٦٧٨٩','0123456789')
def books(tk):
    h=re.split(r'قلت\s*:|إسناد|سند',tk)[0];h=norm(h);b=set()
    if re.search(r'(?<!شرط )(?<!شرط ال)\bالبخاري(?! في)',h):b.add('bukhari')
    if re.search(r'(?<!شرط )\bمسلم\b(?! بن)(?! في)',h) and 'شرط مسلم' not in h:b.add('muslim')
    if re.search(r'\bابو داود(?! الطيالسي)(?! في)',h):b.add('abudawud')
    if re.search(r'\bالترمذي(?! في الشمايل)',h):b.add('tirmidhi')
    if re.search(r'\bالنسايي(?! في)',h):b.add('nasai')
    if re.search(r'\bابن ماجه',h):b.add('ibnmajah')
    if re.search(r'(اخرجه|رواه|و)\s*مالك\s*(في الموطا|\d|$)',h) or 'موطا' in h:b.add('malik')
    return b
def albd(d):
    g=d[5][3];ag=' '.join(x[1] for x in g if 'لباني' in x[0]) if isinstance(g,list) else ''
    if re.search('ضعيف|منكر|شاذ|موضوع',ag):return True
    X=d[5][9] if len(d[5])>9 and isinstance(d[5][9],dict) else None
    return bool(X and X.get('g') and re.search('ضعيف|منكر|موضوع|شاذ',X['g']))
OUT={};ST=collections.Counter();GA={}
for e in S:
    q=toks(e['t'])
    if len(q)<4:ST['skip_short']+=1;continue
    B=books(e['tk']);hit=False
    for i in cands(q):
        d=D[i];c=cov(q,i)
        if c<0.85:continue
        k=DK[i];t=d[2];g=set(zip(q,q[1:],q[2:]));pos=[j for j in range(len(t)-2) if (t[j],t[j+1],t[j+2]) in g]
        suf=len(t)-(pos[-1]+3)
        if suf>25 and k not in('tirmidhi','malik'):ST['rej_long']+=1;continue
        if albd(d):ST['rej_daif']+=1;continue
        if k in('he','nawawi'):
            if not(c>=0.95 and len(q)>=8 and pos[0]<=30):ST['he_wait']+=1;GA.setdefault(d[0],(e['n'],c,d[1]));continue
        elif k not in B:ST['rej_book']+=1;continue
        old=OUT.get(d[0])
        if old and old[1]>=c:continue
        OUT[d[0]]=(e['n'],round(c,3),'T');hit=True
    ST['linked' if hit else 'unlinked']+=1
# أحاديث الشروح: تُقبل إن كانت في مجموعة روايات حديث مربوط بنفس الرقم
gl=collections.defaultdict(set)
by={d[0]:d for d in D}
for k,v in OUT.items():
    if by[k][1]:gl[by[k][1]].add(v[0])
for k,(n,c,g) in GA.items():
    if k not in OUT and g and n in gl[g]:OUT[k]=(n,round(c,3),'G');ST['he_by_group']+=1
# إحالات صحيح الجامع: «الصحيحة رقم»
SB={e['n']:e for e in S};JB={e['n']:e for e in J}
for k,v in JL.items():
    k=int(k)
    if k in OUT:continue
    e=JB[v[0]];m=re.search(r'الصحيحة\s*([٠-٩]{1,4})',e['tk'])
    if not m:continue
    n=int(m.group(1).translate(AD));s=SB.get(n)
    if not s:ST['jref_nosil']+=1;continue
    a=toks(e['t']);b=toks(s['t']);ga=set(zip(a,a[1:]));gb=set(zip(b,b[1:]))
    if not ga or not gb:continue
    o=len(ga&gb)/min(len(ga),len(gb))
    if o>=0.6:OUT[k]=(n,round(o,3),'J');ST['by_jami_ref']+=1
    else:ST['jref_mismatch']+=1
print(ST);print('docs',len(OUT),collections.Counter(v[2] for v in OUT.values()),collections.Counter(DK[[x[0] for x in D].index(k)] for k in list(OUT)[:0]))
json.dump({str(k):v for k,v in OUT.items()},open('sil_links.json','w'))
import random;random.seed(5)
for k in random.sample(sorted(OUT),10):
    v=OUT[k];d=by[k];e=SB[v[0]]
    print(v,d[5][0],'\n   S:',e['t'][:140],'|',e['tk'][:80],'\n   D:',d[5][2][-200:].replace('\n',' '))
