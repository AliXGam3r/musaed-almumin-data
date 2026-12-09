import json,pickle,collections,unicodedata as ud,re,os,sys
exec(open('learn.py').read().split("pairs=[]")[0])   # A2,HA,uclus,lclus
good,BM,MM,UEX=pickle.load(open('p2.pkl','rb'))
SIG=pickle.load(open('sig.pkl','rb'))
def gid0(g):
    v=SIG.get('HQPB'+g[0],{}).get(g[1:])
    return ('S%x'%(v[0]&0xffffffffff)+('L' if v[2]+v[4]/2<450 else 'H')) if v and v[0]!='empty' else g
MAN={'MΧ':'\u065c','4−':'َّ','4®':'َّ','4•':'ُّ','4–':'ُّ','4’':'ُّ','4—':'ُّ','4›':'ُّ','4\\':'ٞ','4º':'ٞ','4:':''}
ALT=collections.defaultdict(set)   # base glyph -> extra candidate letter strings
for g,v in {'2ω':'لا','1!':'لله','3T':'لله','2⊗':'','2≈':'','2⊕':'','2∑':'','2ℜ':'','2℘':''}.items():ALT[g].add(v)
for g,v in pickle.load(open('alt.pkl','rb')).items():ALT[g]|=set(v)
ALT['2⎯'].add('');ALT['3&'].add('')
MSHM={'MΗ':'\u0670','Mυ':'\u0670','Mλ':'\u0670','MΩ':'\u0670','M.':'\u0670','MΤ':'','M ':'','MΦ':'\u06e8','M&':'\u06da','M∃':'\u06d6','M;':'\u0653','M∫':'\u06dc'}
for g_ in MSHM:ALT[g_].add('')
ALT['MΚ'].add('ء');ALT['Mγ'].add('ء')
BASEMARK={**MSHM,'3&':'\u06e5','2⎯':'\u06e6','2≈':'ٰ','2⊕':'ٰ','2∑':'ٰ','2ℜ':'ٰٓ','2℘':'ٰٓ'}
PASS=int(sys.argv[1]) if len(sys.argv)>1 else 1
if PASS>1:
    A_,B_,M_=pickle.load(open('auto2.pkl','rb'))
    for g,v in A_.items():ALT[g]|=v
    for g,v in B_.items():BASEMARK.setdefault(g,v)
    for g,v in M_.items():MAN.setdefault(g,v)
def mm(g):
    if g in ('MΧ','51'):return '\u065c'
    if g in MM:return MM[g]
    if g in MAN:return MAN[g]
    return MM.get(gid0(g))
EQ={'ٱ':'ا','ى':'ي','ـ':''}
nb=lambda c:EQ.get(c,c)
nbs=lambda s:''.join(nb(c) for c in s)
def cands(g):
    c=set(nbs(x) for x in ALT.get(g,()))
    if g in BM:c.add(nbs(BM[g]))
    return c
KEEPBM=set()
def align(lc,uc):
    n,m=len(lc),len(uc);INF=1e9
    D=[[INF]*(m+1) for _ in range(n+1)];B=[[0]*(m+1) for _ in range(n+1)];D[0][0]=0
    C=[cands(l[0]) for l in lc]
    for i in range(n):
        for j in range(m+1):
            if D[i][j]>=INF:continue
            for k in range(0,4):
                if j+k>m:break
                seg=nbs(''.join(u[0] for u in uc[j:j+k]))
                c=0 if seg in C[i] else 1.4
                if D[i][j]+c<D[i+1][j+k]:D[i+1][j+k]=D[i][j]+c;B[i+1][j+k]=k
    if D[n][m]>=INF:return None,INF
    out=[];j=m
    for i in range(n,0,-1):
        k=B[i][j];out.append((i-1,j-k,k));j-=k
    return out[::-1],D[n][m]
rank=collections.defaultdict(list)
for _,_,hw in HA:
    for w in hw:
        for u in uclus(w):
            for i,ch in enumerate(u[1]):rank[ch].append(i)
RK={c:sum(v)/len(v) for c,v in rank.items()}
order=lambda s:''.join(sorted(s,key=lambda c:RK.get(c,9)))
TANW='\u064b\u064c\u064d\u0657\u065e\u0656\u08f0\u08f1\u08f2'
WAQF=set('ۖۗۘۙۚۛ')
stats=collections.Counter();OUT=[];DIFF=[];unk=collections.Counter();REV=[]
CA=collections.defaultdict(collections.Counter);CB=collections.defaultdict(collections.Counter);CM=collections.defaultdict(collections.Counter)
for ai,(a,h) in enumerate(zip(A2,HA)):
    hw=h[2];pre=0
    if h[1]==1 and len(a)>len(hw):pre=len(a)-len(hw)
    body=a[pre:]
    hmap=list(range(len(hw)))   # output slot -> hafs word index
    if len(body)!=len(hw):
        def tot(bb,hh):
            t=0
            for lw_,uw_ in zip(bb,hh):
                al_,c_=align(lclus(lw_),uclus(uw_));t+=min(c_,9)
            return t
        best=None
        if len(body)==len(hw)+1:
            for i in range(len(body)-1):
                bb=body[:i]+[body[i]+body[i+1]]+body[i+2:];c_=tot(bb,hw)
                if best is None or c_<best[0]:best=(c_,bb,hw,hmap)
        elif len(body)==len(hw)-1:
            for i in range(len(hw)-1):
                hh=hw[:i]+[hw[i]+hw[i+1]]+hw[i+2:];c_=tot(body,hh)
                if best is None or c_<best[0]:best=(c_,body,hh,list(range(i+1))+list(range(i+2,len(hw))))
        if best is None or best[0]>=6:
            stats['ayah_wc_mismatch']+=1;OUT.append((h[0],h[1],None,a,pre,None));DIFF.append((h[0],h[1],-1,' '.join(hw),'؟','WC'));continue
        stats['ayah_wc_fixed']+=1;body,hw2,hmap=best[1],best[2],best[3]
        DIFF.append((h[0],h[1],-1,' '.join(hw),'(دمج/فصل كلمة)','WCfix'));hw=hw2
    res=[]
    for wi,(lw,uw) in enumerate(zip(body,hw)):
        lc=lclus(lw);uc=uclus(uw);al,cost=align(lc,uc)
        if al is None or cost>=3:
            # تفكيك مباشر من الرموز (فرق حروف حقيقي): يحتاج مراجعة
            t_='';
            for l in lc:
                g0=l[0];b=BM.get(g0)
                alt=[x for x in ALT.get(g0,()) if x]
                ms=''.join(mm(g) or '' for g in l[1])
                if g0 in BASEMARK and (b is None or '' in ALT.get(g0,())):t_+=BASEMARK[g0]+order(ms)
                else:t_+=(alt[0] if alt else (b or '؟'))+order(ms)
            stats['word_unaligned']+=1;res.append([t_,'U',None,[(len(t_),(1.0,0.0,1.0))]]);DIFF.append((h[0],h[1],wi,uw,t_,'U'));continue
        groups=[];letterdiff=[]
        for (i,j,k) in al:
            l=lc[i];g0=l[0];seg=''.join(u[0] for u in uc[j:j+k])
            known=nbs(seg) in cands(g0)
            if not known:
                CA[g0][seg]+=1
                if not(g0 in BM or g0 in ALT):pass
                else:letterdiff.append((i,j,k))
            dm=[];un=[]
            if k==0:
                if g0 in BASEMARK:dm.append(BASEMARK[g0])
                elif g0:un.append('B'+g0)
            for g in l[1]:
                v=mm(g)
                if v is None:unk[g]+=1;un.append(g);v=''
                dm.append(v)
            d=collections.Counter(''.join(dm))
            if k==0 and groups:groups[-1][2].update(d);groups[-1][3]+=un;groups[-1][4].append(l)
            else:groups.append([j,k,d,un,[l],(not known) and (g0 in BM)])
        new=[];changed=[];tags=[];G2=[]
        for gi,(j,k,d,un,ls,ld) in enumerate(groups):
            col=None
            for l in ls:
                if l[3] and len(l[3])==3:col=tuple(l[3])
            if k==0:
                if gi+1<len(groups):groups[gi+1][2].update(d);groups[gi+1][3]+=un
                continue
            e=collections.Counter(''.join(u[1] for u in uc[j:j+k]))
            if len(un)==1:
                r=''.join(sorted((e-d).elements()))
                (CB if un[0][0]=='B' else CM)[un[0].lstrip('B') if un[0][0]=='B' else un[0]][r]+=1
            for art in 'ٕٔٓ':
                if e[art] and not d[art]:d[art]=e[art]
            if e['ٓ'] and d['َ']>e['َ']:d['َ']=e['َ']
            if k==1 and d['ّ'] and d['َ'] and (d['ِ'] or d['ُ']):d['َ']=0
            if any(e[t_] for t_ in TANW):
                for t_ in TANW:d[t_]=e[t_]
            if d['ٜ']>1:d['ٜ']=1
            if k==1:
                for v_ in 'َُِّٰۡ':
                    if d[v_]>1:d[v_]=1
            G2.append([j,k,+d,e,col,ld,ls])
        if any(any(g_[3][t_] for t_ in TANW) for g_ in G2):
            for g_ in G2:
                if not any(g_[3][t_] for t_ in TANW):
                    for t_ in TANW:g_[2][t_]=0
                    g_[2]=+g_[2]
        ta=collections.Counter();tr=collections.Counter()
        for j,k,d,e,col,ld,ls in G2:ta.update(d-e);tr.update(e-d)
        net_a=ta-tr;net_r=tr-ta
        if net_a['ٜ'] and set(net_a)<={'ٜ'} and set(net_r)<={'َ','ٰ'}:
            for g in G2:
                nd=collections.Counter(g[3])
                if g[2]['ٜ']:
                    nd['َ']=0;nd['ٜ']=1
                if net_r['ٰ'] and not g[2]['ٰ']:nd['ٰ']=0
                g[2]=+nd
        for j,k,d,e,col,ld,ls in G2:
            if ld and PASS>1 and k==1:
                b=BM[ls[0][0]];s_=b+order(''.join(d.elements()));new.append(s_);tags.append((len(s_),col))
                changed.append(('حرف:'+b,uc[j][0]));continue
            if d==e:
                s_=''.join(u[0]+u[1] for u in uc[j:j+k])
            else:
                if k==1:s_=uc[j][0]+order(''.join(d.elements()))
                else:
                    parts=[[u[0],collections.Counter(u[1])] for u in uc[j:j+k]]
                    add=d-e;rem=e-d;tgt=None
                    for ch,n in rem.items():
                        for p_ in parts:
                            if p_[1][ch]:p_[1][ch]-=1;tgt=tgt or p_;break
                    (tgt or parts[0])[1].update(add)
                    s_=''.join(p_[0]+order(''.join((+p_[1]).elements())) for p_ in parts);stats['lig_markdiff']+=1
                changed.append((''.join(sorted((d-e).elements())),''.join(sorted((e-d).elements()))))
            new.append(s_);tags.append((len(s_),col))
        if changed and not any(x.startswith('حرف') for x,y in changed):
            tot_d=collections.Counter();tot_e=collections.Counter()
            for x,y in changed:tot_d.update(x);tot_e.update(y)
            if tot_d==tot_e:changed=[];new=[uw];tags=[(len(uw),tags[0][1] if tags else None)];stats['shift_fixed']+=1
        if changed and not any(x.startswith('حرف') for x,y in changed) and not any(c_ and len(c_)==3 for _,c_ in tags) and not all(x=='' and y=='ۜ' for x,y in changed):
            REV.append((h[0],h[1],wi,uw,''.join(new)));changed=[];new=[uw];tags=[(len(uw),None)];stats['reverted_uncolored']+=1
        kw=''.join(new)
        if not changed:res.append([uw,'=',None,tags])
        else:
            onlyw=all(set(x)<=WAQF and set(y)<=WAQF for x,y in changed)
            kind='W' if onlyw else 'D'
            res.append([kw,kind,None,tags]);stats['word_'+kind]+=1
            if kind=='D':DIFF.append((h[0],h[1],wi,uw,kw,';'.join('+%s-%s'%(x,y) for x,y in changed)))
        stats['words']+=1
    OUT.append((h[0],h[1],res,a,pre,hmap))
print(stats);print('unknown marks',unk.most_common(10))
if PASS==1:
    A_={};B_={};M_={}
    for g,c in CA.items():
        for seg,n in c.items():
            if n>=10**9:A_.setdefault(g,set()).add(seg)
    for g,c in CB.items():
        top,n=c.most_common(1)[0]
        if n>=5 and n/sum(c.values())>=.7:B_[g]=top
    for g,c in CM.items():
        top,n=c.most_common(1)[0]
        if n>=3 and n/sum(c.values())>=.8:M_[g]=top
    pickle.dump((A_,B_,M_),open('auto2.pkl','wb'))
    print('ALT learned',{g:v for g,v in A_.items()});print('BASEMARK',B_);print('marks',len(M_))
else:
    pickle.dump((OUT,DIFF),open('dec.pkl','wb'));pickle.dump(REV,open('rev.pkl','wb'))
    kinds=collections.Counter(d[5] for d in DIFF)
    f=lambda k:re.sub(r'[؀-ۿࢠ-ࣿ]',lambda m:'['+ud.name(m.group(0),'?').replace('ARABIC ','').lower()[:13]+']',k)
    print(len(DIFF),[(f(k),n) for k,n in kinds.most_common(30)])
    with open('diff.tsv','w',encoding='utf-8') as fo:
        for d in DIFF:fo.write('\t'.join(map(str,d))+'\n')
