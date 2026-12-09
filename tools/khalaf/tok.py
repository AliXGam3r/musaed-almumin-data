import json,gzip,collections,glob,re,pickle
D={}
for f in glob.glob('cc_*.json.gz'):D.update(json.load(gzip.open(f)))
H=json.load(open('/home/claude/rw/src/kf/hafs/data/hafsData_v18.json',encoding='utf-8-sig'))
HA=[(int(x.get('sura_no',x.get('sora'))),int(x['aya_no']),x['aya_text'].replace(' ',' ').split()[:-1]) for x in H]
print(len(HA),HA[7])
AY=[];cur=[];stat=collections.Counter()
LINES={}
for p in range(1,605):
    ch=D[str(p)]
    ch=[c+[i] for i,c in enumerate(ch)]
    q=[c for c in ch if (c[0].startswith('HQPB') or 'Quraan1' in c[0]) or c[1].isspace() or 'Kashidah' in c[0]]
    ys=sorted(set(round(c[3]) for c in q if (c[0].startswith('HQPB') or 'Quraan1' in c[0]) and c[5]>=13))
    # cluster y
    rows=[];
    for y in sorted(ys,reverse=True):
        if rows and abs(rows[-1]-y)<=9:continue
        rows.append(y)
    pl=[]
    for y in rows:
        l=[c for c in q if abs(c[3]-y)<=9 or (c[1].isspace() and abs(c[3]-y)<=14)]
        l.sort(key=lambda c:(-c[2], 0 if c[0] in('HQPB1','HQPB2','HQPB3') else 1))
        toks=[];w=[]
        for c in l:
            if not (c[0].startswith('HQPB') or 'Quraan1' in c[0]):
                if w:toks.append(w);w=[]
                continue
            w.append((('M' if 'Quraan1' in c[0] else c[0][-1]),c[1],c[2],c[8],tuple(c[7]) if c[7] else None))
        if w:toks.append(w)
        pl.append(toks)
    LINES[p]=pl
pickle.dump(LINES,open('lines.pkl','wb'))
# ayah split
n=0;wc=[]
cur=[]
for p in range(1,605):
    for toks in LINES[p]:
        for w in toks:
            s=''.join(c[1] for c in w if c[0]=='2')
            if '∩' in s and '∪' in s:
                # marker token; anything else in token?
                rest=[c for c in w if not (c[0]=='2' and (c[1] in '∩∪' or True) and False)]
                AY.append(cur);cur=[];stat['mk']+=1
                stat['mklen%d'%len(w)]+=1
            else:cur.append(w)
print(len(AY),stat.most_common(8),len(cur))
bad=0;diff=collections.Counter()
for i,(a,h) in enumerate(zip(AY,HA)):
    d=len(a)-len(h[2]);diff[d]+=1
    if d and bad<12:bad+=1;print(h[0],h[1],len(a),len(h[2]))
print(sorted(diff.items()))
pickle.dump(AY,open('ay.pkl','wb'))
