# تدقيق آلي: كل اختلاف حرفي/شكلي عن حفص يجب أن يقع على حرف ملوّن في مصحف خلف، وكل حرف ملوّن بلون الفرش يجب أن يحمل اختلافاً
import gzip,json,re,collections,sys,difflib
sys.path.insert(0,'/home/claude/kh');from fixlib import split,LET,WQ
R='/home/claude/musaed-almumin-data/'
def load(p):
    j=json.load(gzip.open(p));A=collections.defaultdict(list);T=collections.defaultdict(list)
    for pg in j['P'][1:]:
        for L in pg['L']:
            if L[0]!='t':continue
            for sg in L[1]:
                pos=0
                for w in sg[1].split(' '):
                    t=sg[2][pos:pos+len(w)];pos+=len(w)+1
                    if re.fullmatch('[٠-٩]+',w):continue
                    A[tuple(j['ay'][sg[0]])].append(w);T[tuple(j['ay'][sg[0]])].append(t)
    return A,T
H,_=load(R+'riw/hafs.v4.json.gz');K,T=load(R+sys.argv[1])
def units(w,t=None):
    out=[];i=0
    for ch in w:
        if ch in LET or ch in 'ۥۦ۞۩' or not out:out.append([ch,'',set()])
        else:out[-1][1]+=ch
        if t:out[-1][2].add(t[i])
        i+=1
    return out
IG=set(WQ)|{'ۜ','۞','۩'}
def ms(m):return frozenset(c for c in m if c not in IG)
flags=[];stat=collections.Counter()
for k in sorted(K):
    if len(H[k])!=len(K[k]):continue
    for i,(h,q) in enumerate(zip(H[k],K[k])):
        t=T[k][i];uh=units(h);uq=units(q,t)
        col=set(t)&set('IKZDM')
        if h==q:
            if 'M' in t:flags.append((k,i,h,q,'ملوّن فرش بلا اختلاف'));stat['M-same']+=1
            continue
        lh=[u[0] for u in uh];lq=[u[0] for u in uq]
        sm=difflib.SequenceMatcher(None,lh,lq,autojunk=False);why=None
        for op,i1,i2,j1,j2 in sm.get_opcodes():
            if op=='equal':
                for a,b in zip(uh[i1:i2],uq[j1:j2]):
                    ma,mb=ms(a[1]),ms(b[1])
                    if ma==mb:continue
                    c=b[2]&set('IKZDM')
                    add,rem=mb-ma,ma-mb
                    idx=uq.index(b)
                    if add=={'ٜ'} and rem<={'َ','ٰ'}:
                        if 'I' not in c:why='إمالة على حرف غير ملوّن'
                        continue
                    if add=={'ّ'} and not rem and idx==0:continue      # إدغام في أول الكلمة
                    if not c:
                        # neighbour coloured? (colour may sit on adjacent glyph)
                        nb=set()
                        for u in uq[max(0,idx-1):idx+2]:nb|=u[2]&set('IKZDM')
                        if nb:stat['nb-colour']+=1;continue
                        why='تغيير على حرف غير ملوّن: -%s +%s'%(''.join(sorted(rem)),''.join(sorted(add)));break
            else:
                c=set()
                for u in uq[max(0,j1-1):j2+1]:c|=u[2]&set('IKZDM')
                if not c:why='تغيير حروف بلا لون';break
        if why:flags.append((k,i,h,q,why));stat[why[:24]]+=1
        else:stat['ok']+=1
print(stat)
json.dump([(f[0][0],f[0][1],f[1],f[2],f[3],f[4]) for f in flags],open('qp/audit.json','w'),ensure_ascii=False)
for f in flags[:60]:print(f[0],f[1],f[2],f[3],'|',f[4].replace('َ','فتحة').replace('ُ','ضمة').replace('ِ','كسرة').replace('ۡ','سكون').replace('ّ','شدة').replace('ٰ','خنجرية').replace('ٓ','مد'))
