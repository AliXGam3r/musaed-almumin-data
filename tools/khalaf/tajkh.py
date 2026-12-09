# يدمج تلوين التجويد المحسوب (نظامنا) مع ألوان مصحف خلف (I K Z D M). ألوان المصحف لها الأولوية على الحرف نفسه.
import gzip,json,sys,collections
sys.path.insert(0,'/home/claude/rw');import taj
src,dst=sys.argv[1],sys.argv[2]
d=json.load(gzip.open(src));per=collections.defaultdict(list)
for pg in d['P'][1:]:
    for l in pg['L']:
        if l[0]=='t':
            for sg in l[1]:per[sg[0]].append(sg)
c=collections.Counter();ov=collections.Counter()
for ai,segs in per.items():
    words=' '.join(sg[1] for sg in segs).split(' ')
    num=words[-1] if all('٠'<=ch<='٩' for ch in words[-1]) else None
    body=' '.join(words[:-1] if num else words)
    codes=taj.classify(body.replace('ٜ','َ'),'khalaf')
    assert len(codes)==len(body)
    full=codes+('.'*(1+len(num)) if num else '')
    if not body:full='.'*len(num)
    pos=0
    for sg in segs:
        n=len(sg[1]);cc=full[pos:pos+n];old=sg[2];assert len(cc)==n==len(old)
        m=''.join(o if o!='.' else x for o,x in zip(old,cc))
        for o,x in zip(old,cc):
            if o!='.' and x!='.':ov[o+x]+=1
        sg[2]=m;c.update(m);pos+=n+1
d['tj']=2
gzip.open(dst,'wt',encoding='utf8',compresslevel=9).write(json.dumps(d,ensure_ascii=False,separators=(',',':')))
print({k:c[k] for k in 'LWJTGQFSIKZDM'});print('overridden',dict(ov))
