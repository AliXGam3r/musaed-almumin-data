# يربط مداخل صحيح الجامع بأحاديث كتبنا الأساسية: تطابق المتن + الصحابي + (رمز المصدر إن وُجد)
import json,re,sys,collections
sys.path.insert(0,'/home/claude/had/albx')
from core import *
E=json.load(open('/home/claude/had/albx/jami.json',encoding='utf8'))
SYM={'خ':['bukhari'],'م':['muslim'],'ق':['bukhari','muslim'],'د':['abudawud'],'ت':['tirmidhi'],'ن':['nasai'],'هـ':['ibnmajah'],'ه':['ibnmajah'],'٤':['abudawud','tirmidhi','nasai','ibnmajah'],'٣':['abudawud','tirmidhi','nasai'],'مالك':['malik']}
NST={'ابن','بن','ابي','ابو','ابا','ام','عبد','الله','بنت','رضي','عنه','عنها','عنهما','مرسلا','معضلا','بلاغا','رجل','بعض','اصحاب','نبي','صحابه','ازواج','مرفوعا','موقوفا'}
def narrs(tk):
    out=[]
    for m in re.finditer(r'عن\s+([^\.\[\]\(\):،,]{2,40})',tk):
        t=[w for w in toks(m.group(1)) if w not in NST and not w.isdigit()]
        if t:out.append(frozenset(t[:3]))
    return out
def srcs(tk):
    b=set();head=tk.split('عن')[0] if 'عن' in tk else tk[:80]
    seg=' '.join(re.findall(r'\[([^\]]*)\]',tk))+' '+head
    for w in re.split(r'[\s,،\.]+',seg):
        w=w.strip('()"«»')
        if w in SYM:b.update(SYM[w])
    return b
UN=[];OUT={};ST=collections.Counter();AMB=[]
for e in E:
    if e['v'] not in('صحيح','حسن'):ST['skip_noverdict']+=1;continue
    q=toks(e['t'])
    if len(q)<4:ST['skip_short']+=1;continue
    N=narrs(e['tk']);S=srcs(e['tk']);hit=False;ST['has6']+=bool(S)
    for i in cands(q):
        d=D[i];c=cov(q,i)
        if c<0.85:continue
        k=DK[i];t=d[2];g=set(zip(q,q[1:],q[2:]));pos=[j for j in range(len(t)-2) if (t[j],t[j+1],t[j+2]) in g]
        pre=pos[0];suf=len(t)-(pos[-1]+3)
        if suf>25 and k not in('tirmidhi','malik'):ST['rej_long']+=1;continue
        if k in('he','nawawi') and pre>30:ST['rej_long']+=1;continue
        # تحقق مستقل: حكم الألباني المسجّل عندنا على هذا الحديث (في السنن) لا يكون ضعيفاً
        ag=' '.join(x[1] for x in (d[5][3] or []) if 'لباني' in x[0]) if isinstance(d[5][3],list) else ''
        if 'ضعيف' in ag or 'منكر' in ag or 'شاذ' in ag or 'موضوع' in ag:ST['rej_albani_daif']+=1;continue
        X=d[5][9] if len(d[5])>9 and isinstance(d[5][9],dict) else None
        if X and X.get('g') and re.search('ضعيف|منكر|موضوع|شاذ',X['g']):ST['rej_he_daif']+=1;continue
        nar=any(n<=d[3] for n in N) if N else None
        if N and not nar:ST['rej_narr']+=1;continue
        if not N:ST['rej_nonarr']+=1;continue
        src=(k in S)
        if k in('he','nawawi'):
            if c<0.9:continue
            tier='B'
        else:
            if not src:ST['rej_src']+=1;continue
            tier='A'
        old=OUT.get(d[0])
        if old and old[0]!=e['n']:
            # حديثنا يطابق مدخلين: نبقي الأعلى تطابقاً، وإن اختلف الحكم وتقارب التطابق نحذف
            if abs(old[2]-c)<0.03 and old[1]!=e['v']:AMB.append(d[0])
            if old[2]>=c:continue
        OUT[d[0]]=(e['n'],e['v'],round(c,3),tier,k);hit=True
    ST['entries_linked' if hit else 'entries_unlinked']+=1
    if S and not hit:ST['has6_unlinked']+=1;UN.append(e)
for a in set(AMB):OUT.pop(a,None)
print(ST);print('docs linked',len(OUT),'ambiguous dropped',len(set(AMB)))
print(collections.Counter((v[4],v[1]) for v in OUT.values()))
json.dump({str(k):v for k,v in OUT.items()},open('/home/claude/had/albx/jami_links.json','w'),ensure_ascii=False)


import random;random.seed(3)
ks=random.sample(sorted(OUT),14)
for k in ks:
    v=OUT[k];d=[x for x in D if x[0]==k][0];e=[x for x in E if x['n']==v[0]][0]
    print(v,'\n   J:',e['t'][:150],'|',e['tk'][:70],'\n   D:',d[5][2][-230:].replace('\n',' '))
