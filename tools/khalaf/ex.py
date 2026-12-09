import sys,json,gzip
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTChar,LTTextContainer,LAParams
P='/mnt/user-data/uploads/f61e896f-_______________________.pdf'
a,b=int(sys.argv[1]),int(sys.argv[2])
out={}
for pi,page in enumerate(extract_pages(P,page_numbers=list(range(a-1,b)),laparams=None)):
    ch=[]
    def walk(o):
        if isinstance(o,LTChar):
            gs=getattr(o,'graphicstate',None);col=getattr(gs,'ncolor',None) if gs else None
            if isinstance(col,(list,tuple)):col=[round(float(v),2) for v in col]
            elif col is not None:
                try:col=[round(float(col),2)]
                except Exception:col=None
            ch.append([o.fontname.split('+')[-1],o.get_text(),round(o.x0,2),round(o.y0,2),round(o.x1,2),round(o.size,1),getattr(o,'cid',None),col])
        elif hasattr(o,'__iter__'):
            for x in o:walk(x)
    walk(page);out[a+pi]=ch
json.dump(out,gzip.open(f'cc_{a}_{b}.json.gz','wt'),ensure_ascii=False)
print(a,b,sum(len(v) for v in out.values()))
