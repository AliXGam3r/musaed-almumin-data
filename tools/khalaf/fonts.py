import pypdf,re,io,pickle,collections
from fontTools.ttLib import TTFont
P='/mnt/user-data/uploads/f61e896f-_______________________.pdf'
r=pypdf.PdfReader(P)
seen={};out={}
for pi in list(range(0,604,7))+[603]:
    res=r.pages[pi]['/Resources']
    for k,f in (res.get('/Font') or {}).items():
        f=f.get_object();name=str(f['/BaseFont']).split('+')[-1]
        if not name.startswith('HQPB') or name in out:continue
        d=f['/DescendantFonts'][0].get_object();fd=d['/FontDescriptor'].get_object()
        ttf=fd['/FontFile2'].get_object().get_data()
        tu=f['/ToUnicode'].get_object().get_data().decode('latin1')
        m={}
        for blk in re.findall(r'beginbfchar(.*?)endbfchar',tu,flags=re.S):
            for a,b in re.findall(r'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>',blk):m[int(a,16)]=bytes.fromhex(b).decode('utf-16-be')
        for blk in re.findall(r'beginbfrange(.*?)endbfrange',tu,flags=re.S):
            for a,b,c in re.findall(r'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>',blk):
                for i in range(int(a,16),int(b,16)+1):m[i]=chr(int(c,16)+i-int(a,16))
        tt=TTFont(io.BytesIO(ttf));gs=tt.getGlyphSet();order=tt.getGlyphOrder();glyf=tt['glyf']
        sig={}
        for cid,u in m.items():
            if cid>=len(order):continue
            g=glyf[order[cid]]
            if g.numberOfContours<=0:sig[u]=('empty',0,0);continue
            co,_,_=g.getCoordinates(glyf)
            pts=[(x-g.xMin,y-g.yMin) for x,y in co]
            sig[u]=(hash(tuple(pts)),g.xMin,g.yMin,g.xMax-g.xMin,g.yMax-g.yMin,len(pts))
        out[name]=sig;print(name,len(m),len(sig),'cidtogid',d.get('/CIDToGIDMap'))
pickle.dump(out,open('sig.pkl','wb'))
# group identical shapes across fonts
G=collections.defaultdict(list)
for n,s in out.items():
    for u,v in s.items():G[v[0]].append((n[-1]+u,v[1:]))
multi=[v for v in G.values() if len(v)>1]
print('shape groups',len(G),'with variants',len(multi));print(multi[:5])
