import pickle,collections
exec(open('learn.py').read().split("pairs=[]")[0])
good,BM,MM,UEX=pickle.load(open('p2.pkl','rb'))
EQ={'ٱ':'ا','ى':'ي','ـ':''}
nbs=lambda s:''.join(EQ.get(c,c) for c in s)
SKIP={'2⊗'}
N=collections.Counter();CR=collections.defaultdict(collections.Counter);fail=0;multi=0
W=[]
for ai,(a,h) in enumerate(zip(A2,HA)):
    hw=h[2]
    if h[1]==1 and len(a)>len(hw):a=a[len(a)-len(hw):]
    if len(a)!=len(hw):continue
    for lw,uw in zip(a,hw):
        gs=[l[0] for l in lclus(lw) if l[0] not in SKIP and l[0]];hf=[nbs(u[0]) for u in uclus(uw)];hf=[x for x in hf if x!='' or True]
        hf=[x for x in hf if x]  # drop tatweel
        for g in gs:N[g]+=1
        d=[nbs(BM.get(g,'?')) for g in gs]
        if d==hf:continue
        fail+=1;W.append((gs,d,hf))
def explain(gs,d,hf,ALT):
    # allow ALT; return list of single-glyph candidates
    n=len(gs);m=len(hf);out=[]
    def ok(g,dd,seg):return seg==dd or seg in ALT.get(g,())
    # prefix match lengths via DP over ALT (variable length)
    pre={0:{0}};
    for i in range(n):
        pre[i+1]=set()
        for j in pre[i]:
            for k in range(0,4):
                if j+k<=m and ok(gs[i],d[i],''.join(hf[j:j+k])):pre[i+1].add(j+k)
    suf={n:{m}}
    for i in range(n-1,-1,-1):
        suf[i]=set()
        for j2 in suf[i+1]:
            for k in range(0,4):
                if j2-k>=0 and ok(gs[i],d[i],''.join(hf[j2-k:j2])):suf[i].add(j2-k)
    if m in pre[n]:return None
    for i in range(n):
        for j in pre[i]:
            for j2 in suf[i+1]:
                if 0<=j2-j<=3:out.append((gs[i],''.join(hf[j:j2])))
    return out
ALT=collections.defaultdict(set)
for it in range(4):
    CR=collections.defaultdict(collections.Counter);un=0
    for gs,d,hf in W:
        c=explain(gs,d,hf,ALT)
        if c is None:continue
        if not c:un+=1;continue
        for g,seg in set(c):CR[g][seg]+=1/len(set(c))
    new=0
    for g,cc in CR.items():
        for seg,v in cc.items():
            if v>=4 and v/N[g]>=0.25 and seg not in ALT[g]:ALT[g].add(seg);new+=1
    print('iter',it,'new',new,'unexplained',un)
    if not new:break
print({g:(sorted(v),N[g],nbs(BM.get(g,'?'))) for g,v in ALT.items()})
pickle.dump(dict(ALT),open('alt.pkl','wb'))
