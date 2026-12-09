import pickle,collections,unicodedata as ud
pairs,BM=pickle.load(open('p1.pkl','rb'))
EQ={'ٱ':'ا','ى':'ي'}
nb=lambda c:EQ.get(c,c)
def uclus(w):
    o=[]
    for ch in w:
        if ud.category(ch)=='Lo' or ch=='ـ':o.append([ch,''])
        elif o:o[-1][1]+=ch
        else:o.append(['',ch])
    return o
SIG=pickle.load(open('sig.pkl','rb'))
GL={}
def gid(g):
    if LEVEL==0 or g in GL:return g
    return gid0(g)
def gid0(g):
    v=SIG.get('HQPB'+g[0],{}).get(g[1:])
    return ('S%x'%(v[0]&0xffffffffff)+('L' if v[2]+v[4]/2<450 else 'H')) if v and v[0]!='empty' else g
good=[]
for ai,wi,lc,uw in pairs:
    uc=uclus(uw)
    if len(lc)!=len(uc):continue
    if all(nb(BM.get(l[0],'?'))==nb(u[0]) for l,u in zip(lc,uc)):good.append((ai,wi,lc,uc))
print('good words',len(good))
for LEVEL in (0,1):
    MM={}
    SEED={'4_':'\u0651','5¡':'\u06db','51':'','4)':'\u06e9'}
    for g,v in SEED.items():
        MM[gid(g)]=''.join(sorted(v))
        for fn,sg in SIG.items():
            for u in sg:
                if gid0(fn[-1]+u)==gid0(g) and sg[u][0]!='empty':MM[fn[-1]+u]=''.join(sorted(v))
    MM.update(GL)
    FIX=set(MM)
    for it in range(8):
        C=collections.defaultdict(collections.Counter)
        for ai,wi,lc,uc in good:
            for l,u in zip(lc,uc):
                um=collections.Counter(u[1]);unk=[]
                ok=True
                for g in map(gid,l[1]):
                    if g in MM:
                        for ch in MM[g]:
                            um[ch]-=1
                            if um[ch]<0:ok=False
                    else:unk.append(g)
                if not ok:continue
                if len(unk)==1:
                    rem=''.join(sorted(ch*n for ch,n in um.items() if n>0))
                    C[unk[0]][rem]+=1
        new=0
        for g,c in C.items():
            t=sum(c.values());top,n=c.most_common(1)[0]
            if g in FIX:continue
            if n/t>=0.8 and n>=3:MM[g]=top;new+=1
        print('iter',it,'new',new,'total',len(MM))
        if not new:break
    if LEVEL==0:
        GL=dict(MM)
    else:
        MM.update(GL)
# evaluate
ok=bad=0;badc=collections.Counter();unkc=collections.Counter();UEX={}
for ai,wi,lc,uc in good:
    for l,u in zip(lc,uc):
        gl=list(dict.fromkeys(map(gid,l[1])))
        if any(g not in MM for g in gl):
            for g,g0 in zip(map(gid,l[1]),l[1]):
                if g not in MM:unkc[g]+=1;UEX.setdefault(g,g0)
            continue
        d=''.join(sorted(''.join(MM[g] for g in gl)));e=''.join(sorted(u[1]))
        if d==e:ok+=1
        else:bad+=1;badc[(d,e)]+=1
print('clusters ok',ok,'bad',bad)
names=lambda s:'+'.join(ud.name(c,'?').replace('ARABIC ','').lower()[:22] for c in s) or '-'
for (d,e),n in badc.most_common(40):print(n,'|',names(d),'=> hafs',names(e))
print('unknown marks',[(UEX[g],n) for g,n in unkc.most_common(40)])
print('maps',collections.Counter(names(v) for v in MM.values()).most_common(60))
pickle.dump((good,BM,MM,UEX),open('p2.pkl','wb'))
