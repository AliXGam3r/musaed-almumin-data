# يحلّل صفحات «صحيح الجامع الصغير وزيادته» (الشاملة 10757) إلى: رقم، نص، حكم، سطر التخريج
import json,re,sys,collections
AD=str.maketrans('٠١٢٣٤٥٦٧٨٩','0123456789')
R='/home/claude/had/alb/'
P=[]
for t in 'ab':
    for l in open(R+f'raw_10757_{t}.jsonl',encoding='utf8'):
        r=json.loads(l)
        for x in r['p']:P.append((r['id'],x.replace('\x01','').strip()))
HEAD=re.compile(r'^([٠-٩]{1,4})\s*[-–]\s*(?:\[?[٠-٩]{1,4}\]?\s*[-–]\s*){0,2}\[?\s*[«"“\[]?')
E=[];cur=None;last=0
for pid,x in P:
    m=HEAD.match(x)
    if m:
        n=int(m.group(1).translate(AD))
        if last<n<=last+4 or (not E and n==1):
            cur={'n':n,'pid':pid,'b':[x[len(re.match(r'^([٠-٩]{1,4})\s*[-–]\s*(?:\[?[٠-٩]{1,4}\]?\s*[-–]\s*){0,2}',x).group(0)):]]};E.append(cur);last=n;continue
    if cur:cur['b'].append(x)
VER=re.compile(r'[»"”\]]\s*[٠-٩]{0,2}\s*\.?\s*\(?\s*(صحيح|حسن|ضعيف)\s*[٠-٩]{0,2}\s*\)?(?=\s*[\.…\[،]|\s+[\[\(]|\s*$|\s+[ء-ي]{1,3}\s)')
NOV=re.compile(r'[»"”\]]\s*[٠-٩]{0,2}\s*\.?\s*(?:\.\.\.|…)\s*\[')
bad=[]
for e in E:
    b=' '.join(e['b']);m=VER.search(b)
    if m:e['v']=m.group(1);cut=m.start()+1;e['tk']=b[m.start()+1:].strip()
    else:
        m=NOV.search(b)
        if m:e['v']='';cut=m.start()+1;e['tk']=b[cut:].strip()
        else:
            m=re.search(r'\(\s*(صحيح|حسن)\s*[٠-٩]{0,2}\s*\)\s*[٠-٩]{0,2}\s*(?:\.|…|\[)',b)
            if m:e['v']=m.group(1);cut=m.start();e['tk']=b[cut:].strip()
            else:
                m=re.search(r'\(\s*(صحيح|حسن)\s*\)',b)
                if m:
                    cut=m.start();k=b.find('[ ...')
                    if 0<k<cut:cut=k
                    e['v']=m.group(1);e['tk']=b[cut:].strip()
                else:e['v']=None;cut=len(b);e['tk']='';bad.append(e)
    t=b[:cut].strip();t=re.sub(r'^[«"“\[]\s*','',t);t=re.sub(r'\s*[»"”\]]$','',t)
    if '»' in t:t=t[:t.rfind('»')]
    t=re.sub(r'[\s\.\*؟!٠-٩"”]+$','',t)
    e['t']=t;del e['b']
ns=[e['n'] for e in E];print('entries',len(E),'max',max(ns),'uniq',len(set(ns)))
miss=sorted(set(range(1,max(ns)+1))-set(ns));print('missing',len(miss),miss)
print(collections.Counter(e['v'] for e in E))
print('unparsed',len(bad))
for e in bad[:40]:print('  ',e['n'],e['pid'],e['t'][:230])
json.dump(E,open('jami.json','w',encoding='utf8'),ensure_ascii=False)
