import json,gzip,pickle,collections,hashlib
OUT,DIFF=pickle.load(open('dec.pkl','rb'))
R=json.load(gzip.open('/home/claude/musaed-almumin-data/riw/hafs.v4.json.gz'))
COL={(1.0,0.0,0.0):'I',(0.0,0.8,1.0):'K',(1.0,0.4,0.0):'Z',(0.0,0.0,1.0):'D',(1.0,0.0,1.0):'M'}
ay=R['ay'];assert len(ay)==6236
# per ayah: list by hafs word index -> (text,tags)
KW=[]
for (s,a,res,toks,pre,hmap) in OUT:
    n=None;d={}
    for slot,r in enumerate(res):
        t=r[0];tg=''.join((COL.get(c,'.') if c else '.')*ln for ln,c in r[3])
        if len(tg)!=len(t):
            cs=[COL.get(c) for ln,c in r[3] if c and COL.get(c)]
            tg=(cs[0] if cs and r[1]!='=' else '.')*len(t)
        # الحركات تتبع لون حرفها؛ العلامات المضافة (نقطة الإمالة) حمراء
        tg=''.join('I' if ch=='ٜ' else x for ch,x in zip(t,tg))
        d[hmap[slot]]=(t,tg)
    KW.append(d)
OVR={(6,124,17):'رِسَٰلَٰتِهِۦۗ',(28,6,4):'وَيَرٜىٰ',(39,61,4):'بِمَفَازَٰتِهِمۡ',(12,110,10):'فَنُـۨجِي',(7,123,2):'ءَأَٰمَنتُم',(20,71,1):'ءَأَٰمَنتُمۡ',(26,49,1):'ءَأَٰمَنتُمۡ'}
for (s_,a_,w_),t_ in OVR.items():
    ai_=next(i for i,x in enumerate(ay) if x[0]==s_ and x[1]==a_)
    KW[ai_][w_]=(t_,''.join('I' if c=='\u065c' else 'M' for c in t_))
ptr=collections.Counter();bad=0;changed=0
P=R['P']
for p in range(1,605):
    for L in P[p]['L']:
        if L[0]!='t':continue
        for seg in L[1]:
            ai=seg[0];ws=seg[1].split(' ');tags=seg[2];assert len(tags)==len(seg[1])
            ow=[];ot=[];pos=0
            for w in ws:
                tg=tags[pos:pos+len(w)];pos+=len(w)+1
                if w and all('٠'<=c<='٩' for c in w):ow.append(w);ot.append(tg);continue
                k=ptr[ai];ptr[ai]+=1
                if k in KW[ai]:
                    t,g=KW[ai][k]
                    if t!=w:changed+=1
                    ow.append(t);ot.append(g)
                else:
                    ow.append('');ot.append('')   # كلمة دُمجت مع سابقتها
            pairs=[(w,g) for w,g in zip(ow,ot) if w]
            seg[1]=' '.join(w for w,g in pairs);seg[2]='.'.join(g for w,g in pairs)
            assert len(seg[1])==len(seg[2])
# checks
import json as J
H=J.load(open('/home/claude/rw/src/kf/hafs/data/hafsData_v18.json',encoding='utf-8-sig'))
mis=[i for i in range(6236) if ptr[i]!=len(H[i]['aya_text'].replace(' ',' ').split())-1]
print('changed words',changed,'ayah word-count mismatches vs layout',len(mis),mis[:8])
R['id']='khalaf';R['tj']=1
raw=J.dumps(R,ensure_ascii=False,separators=(',',':')).encode()
import io
buf=io.BytesIO()
with gzip.GzipFile(fileobj=buf,mode='wb',compresslevel=9,mtime=0) as g:g.write(raw)
open('/home/claude/musaed-almumin-data/riw/khalaf.v1.json.gz','wb').write(buf.getvalue())
print(len(buf.getvalue()),hashlib.sha256(buf.getvalue()).hexdigest()[:16])
chars=collections.Counter()
for p in range(1,605):
    for L in P[p]['L']:
        if L[0]=='t':
            for seg in L[1]:chars.update(seg[1])
pickle.dump(set(chars),open('chars.pkl','wb'))
tg=collections.Counter()
for p in range(1,605):
    for L in P[p]['L']:
        if L[0]=='t':
            for seg in L[1]:tg.update(seg[2])
print(tg)
print(P[1]['L'][:5]);print(P[3]['L'][0])
