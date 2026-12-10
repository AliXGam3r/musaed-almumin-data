# يحلّل صفحات «سلسلة الأحاديث الصحيحة» (الشاملة 9442) إلى: رقم، نص الحديث، أول التخريج
import json,glob,re,collections
AD=str.maketrans('٠١٢٣٤٥٦٧٨٩','0123456789')
ids={}
for f in sorted(glob.glob('/home/claude/had/alb/raw_9442_*.jsonl')):
    for l in open(f,encoding='utf8'):
        r=json.loads(l);ids[r['id']]=r
P=[(i,p.strip()) for i in sorted(ids) for p in ids[i]['p']]
H=re.compile(r'^([٠-٩]{1,4})\s*[-–ـ]+\s*\x01?\s*(["“«(\[])')
CL={'"':'"','“':'”','«':'»','(':')','[':']'}
# أطول سلسلة أرقام متصاعدة (خطوة ≤3) بين الرؤوس المرشحة — لتجاهل القوائم المرقّمة في المقدمات
C=[]
for j,(pid,x) in enumerate(P):
    m=H.match(x)
    if m:C.append((j,int(m.group(1).translate(AD))))
best={};dp=[];pv=[]
for i,(j,n) in enumerate(C):
    b=0;p=-1
    for v in range(n-1,max(0,n-321),-1):
        if v in best and (best[v][0]>b or (best[v][0]==b and best[v][1]>p)):b,p=best[v]
    if n>3 and b==0:dp.append(-10**6);pv.append(-1);continue
    dp.append(b+1);pv.append(p)
    if n not in best or best[n][0]<=b+1:best[n]=(b+1,i)
i=max(range(len(C)),key=lambda k:(dp[k],k));keep=set()
while i>=0:keep.add(C[i][0]);i=pv[i]
E=[];j=0
while j<len(P):
    pid,x=P[j];m=H.match(x) if j in keep else None
    if m:
            n=int(m.group(1).translate(AD))
            op=m.group(2);cl=CL[op];t=x[m.end():];k=j
            while cl not in t and (op!='“' or '"' not in t) and k+1<len(P) and k-j<60 and (k+1) not in keep:
                k+=1;t+=' '+P[k][1]
            c=t.rfind(cl) if op in '([' else t.find(cl)
            if c<0 and op=='“':c=t.find('"')
            closed=c>=0
            text=(t[:c] if closed else t).replace('\x01','').strip();rest=(t[c+1:] if closed else '')
            tk=rest+' '+' '.join(p for _,p in P[k+1:k+5]);tk=tk.replace('\x01','')
            E.append({'n':n,'pid':pid,'t':text,'tk':tk[:900],'ok':closed});j=k+1;continue
    j+=1
ns=[e['n'] for e in E];print('entries',len(E),'max',max(ns));miss=sorted(set(range(1,max(ns)+1))-set(ns));print('missing',len(miss),miss[:80])
print('unclosed',sum(1 for e in E if not e['ok']))
L=[len(e['t']) for e in E];print('len avg',sum(L)//len(L),'max',max(L),'>2500:',sum(1 for l in L if l>2500))
import random;random.seed(2)
for e in random.sample(E,8):print(e['n'],'|',e['t'][:110],'…',e['t'][-40:],'||',e['tk'][:90])
json.dump(E,open('/home/claude/had/albx/silsila.json','w',encoding='utf8'),ensure_ascii=False)
