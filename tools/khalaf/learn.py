import json,pickle,collections,unicodedata as ud,sys
A2=pickle.load(open('ay2.pkl','rb'))
H=json.load(open('/home/claude/rw/src/kf/hafs/data/hafsData_v18.json',encoding='utf-8-sig'))
HA=[(int(x['sora']),int(x['aya_no']),x['aya_text'].replace(' ',' ').split()[:-1]) for x in H]
def uclus(w):
    o=[]
    for ch in w:
        if ud.category(ch)=='Lo' or ch=='ـ':o.append([ch,''])
        elif o:o[-1][1]+=ch
        else:o.append(['',ch])
    return o
def lclus(w):
    ws=sorted(w,key=lambda t:t[3])
    isb=lambda t:t[0] in '123' or (t[0]=='M' and t[1]!='Χ')
    bases=[]
    for t in ws:
        if isb(t) and not any(b[0]==t[0] and b[1]==t[1] and abs(b[2]-t[2])<0.3 for b in bases):bases.append(t)
    o=[[t[0]+t[1],[],t[2],t[3],t[4]] for t in bases]
    loose=[]
    for f,c,x,i,col in ws:
        if isb((f,c)):continue
        g=f+c
        nx=[b for b in o if b[3]>i]
        if nx and nx[0][3]-i<=4:t=nx[0]
        else:
            k=[b for b in o if abs(b[2]-x)<0.35]
            t=min(k,key=lambda b:abs(b[3]-i)) if k else (nx[0] if nx else (o[-1] if o else None))
        if t is None:loose.append(g);continue
        if g not in t[1]:t[1].append(g)
    o=[[b[0],b[1][::-1],b[2],b[4]] for b in sorted(o,key=lambda b:(-b[2],-b[3]))]
    if loose:o.append(['',loose,0,None])
    return o
pairs=[]  # (ayah idx, word idx, lclus, uword)
for ai,(a,h) in enumerate(zip(A2,HA)):
    hw=h[2]
    if h[1]==1 and len(a)>len(hw) and h[0]!=1:a=a[len(a)-len(hw):]
    elif h[1]==1 and h[0]==1:a=a[len(a)-len(hw):]
    if len(a)!=len(hw):continue
    for wi,(lw,uw) in enumerate(zip(a,hw)):pairs.append((ai,wi,lclus(lw),uw))
print('pairs',len(pairs))
eq=0;B=collections.defaultdict(collections.Counter)
for ai,wi,lc,uw in pairs:
    uc=uclus(uw)
    if len(lc)==len(uc):
        eq+=1
        for l,u in zip(lc,uc):B[l[0]][u[0]]+=1
print('eqlen',eq)
amb=0
BM={}
for g,c in B.items():
    t=sum(c.values());top,n=c.most_common(1)[0];BM[g]=top
    if n/t<0.9 and t>20:amb+=1;print('amb',repr(g),t,c.most_common(4))
print(len(BM),'base glyphs mapped; ambiguous',amb)
# glyphs never seen in eqlen pairs
allg=collections.Counter()
for ai,wi,lc,uw in pairs:
    for l in lc:allg[l[0]]+=1
miss=[(g,n) for g,n in allg.items() if g not in BM]
print('unmapped base glyphs',len(miss),sorted(miss,key=lambda x:-x[1])[:40])
pickle.dump((pairs,BM),open('p1.pkl','wb'))
