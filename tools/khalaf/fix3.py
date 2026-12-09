# إصلاح نص خلف (v1 -> v3 قبل التلوين): تصحيحات مقروءة من ملف PDF نفسه + تنظيف آلي للعلامات المتراكبة + توحيد علامات الوقف على حفص
import json,gzip,pickle,re,sys,difflib,collections,csv
sys.path.insert(0,'/home/claude/kh');from fixlib import *
H,K=pickle.load(open('qp/hk.pkl','rb'));S=pickle.load(open('qp/shouba.pkl','rb'))
ST={'a':'ً','u':'ٌ','i':'ٍ'};SQ={'a':'ٗ','u':'ٞ','i':'ٖ'};IQ={'a':'َۢ','u':'ُۢ','i':'ِۭ'}
def tw(h,kind):
    for tab in (IQ,ST,SQ):
        for v in tab.values():
            if v in h:return h.replace(v,tab[kind],1)
    raise ValueError(h)
MAN={}
def nz(x):return re.sub('([\u064b-\u0650\u0656\u0657\u065e\u065c])\u0651','\u0651\\1',x)
def m(s,a,i,new,src):MAN[(s,a,i)]=(nz(new),src)
def sh(s,a,i):
    assert len(S[(s,a)])==len(H[(s,a)]),(s,a);m(s,a,i,S[(s,a)][i],'نسخ من نص شعبة (المجمع) لاتفاق القراءة، مطابق لصورة PDF')
P='مقروء من صورة PDF'
ex=pickle.load(open('qp/tagsame.pkl','rb'))
for k,i,w in ex['M']:
    if 'رَءُوف' in w:sh(k[0],k[1],i)
sh(6,55,3);sh(20,133,7);sh(68,14,0);sh(2,98,7);sh(2,279,3);sh(7,81,0);sh(7,113,4);sh(24,35,16);sh(29,28,4);sh(12,1,0);sh(28,1,0)
for s,a,i,kind in [(2,282,98,'u'),(2,282,99,'u'),(9,61,15,'i'),(13,4,7,'i'),(13,4,8,'i'),(13,4,9,'i'),(22,25,12,'u'),(31,3,1,'u'),(34,5,10,'i'),(45,11,10,'i'),(45,4,6,'i'),(45,5,17,'i'),(56,22,0,'i'),(56,22,1,'i'),(70,16,0,'u'),(76,21,3,'i'),(76,21,4,'i')]:
    m(s,a,i,tw(H[(s,a)][i],kind),P+' (تغيير نوع التنوين)')
def rep(s,a,i,old,new,exp=None):
    h=H[(s,a)][i];old=nz(old);new=nz(new);assert old in h,(s,a,i,h,old);r=h.replace(old,new,1);m(s,a,i,r,P)
rep(30,19,13,'تُخۡرَجُونَ','تَخۡرُجُونَ');rep(43,11,11,'تُخۡرَجُونَ','تَخۡرُجُونَ');rep(45,35,11,'يُخۡرَجُونَ','يَخۡرُجُونَ')
rep(2,97,4,'جِبۡرِيلَ','جَبۡرَـِٔيلَ');rep(2,98,6,'جِبۡرِيلَ','جَبۡرَـِٔيلَ');rep(66,4,14,'جِبۡرِيلُ','جَبۡرَـِٔيلُ')
rep(2,148,1,'وِ','وِّ');rep(2,191,12,'تُقَٰتِلُوهُمۡ','تَقۡتُلُوهُمۡ')
for s,a,i in [(2,263,3),(2,274,6),(3,81,9),(4,77,41),(8,35,7)]:rep(s,a,i,'وَ','وَّ')
for s,a,i in [(2,215,0),(2,219,1),(4,153,0),(5,4,0),(7,187,23),(33,63,0),(47,37,1)]:rep(s,a,i,'يَ','يَّ')
for s,a,i in [(9,32,2),(46,33,14),(75,40,5),(66,5,5)]:rep(s,a,i,'يُ','يُّ')
for s,a,i in [(2,210,15),(8,44,17),(22,76,8),(35,4,9),(57,5,6)]:rep(s,a,i,'تُرۡجَعُ','تَرۡجِعُ')
rep(11,123,5,'يُرۡجَعُ','يَرۡجِعُ');rep(28,39,11,'يُرۡجَعُونَ','يَرۡجِعُونَ')
rep(3,130,5,'بَ','بٜ');rep(4,161,1,'بَ','بٜ');rep(70,16,1,'وَ','وٜ')
rep(3,179,10,'يَمِيزَ','يُمَيِّزَ');rep(8,37,0,'يَمِيزَ','يُمَيِّزَ');rep(7,40,7,'تُفَتَّحُ','يُفۡتَحُ')
rep(7,143,28,'دَكّٗا','دَكَّآءَ');rep(9,30,2,'ٌ','ُ')
for s,a,i in [(11,40,10),(23,27,15)]:rep(s,a,i,'لّٖ','لِّ')
for s,a,i in [(17,23,19),(21,67,0),(46,17,3)]:rep(s,a,i,'فّٖ','فِّ')
rep(18,25,4,'ةٖ','ةِ');rep(12,47,4,'دَأَبٗا','دَأۡبٗا');rep(13,39,4,'وَيُثۡبِتُ','وَيُثَبِّتُ');rep(14,19,4,'خَلَقَ','خَٰلِقُ')
rep(21,95,0,'وَحَرَٰمٌ','وَحِرۡمٌ');rep(37,47,6,'يُنزَفُونَ','يُنزِفُونَ');rep(39,36,3,'عَبۡدَهُ','عِبَٰدَهُ')
rep(40,26,14,'يُظۡهِرَ','يَّظۡهَرَ');rep(41,44,8,'ءَا۬عۡجَمِيّٞ','ءَأَعۡجَمِيّٞ');rep(55,24,2,'شَ','شِ')
for s,a,i in [(19,32,5),(4,19,20),(67,23,8)]:m(s,a,i,H[(s,a)][i],P+' (مطابق لحفص)')

# ---- تدقيق الألوان (audit.py): كلمات تغيّرت على حرف غير ملوّن — قُرئت من صورة PDF
def hf(s,a,i):m(s,a,i,H[(s,a)][i],P+' (مطابق لحفص)')
for x in [(2,265,15),(3,20,12),(3,75,29),(7,157,4),(17,1,10),(17,107,16),(28,30,4),(38,25,8),(38,40,5),(56,23,1),(62,2,4),(71,25,1),(78,39,8)]:hf(*x)
def sh1(s,a,i):
    h=H[(s,a)][i];m(s,a,i,h[0]+'\u0651'+h[1:],P+' (شدة الإدغام على أول الكلمة)')
for x in [(4,95,22),(4,163,8),(5,54,12),(6,86,4),(6,125,11),(10,59,11),(10,88,8),(13,15,0),(17,8,3),(20,40,8),(21,72,5),(22,40,30),(25,39,0),(65,4,0),(65,4,11),(66,10,7)]:sh1(*x)
rep(2,271,3,'نِ','نَ');rep(18,63,10,'هُ','هِ');rep(18,74,12,'دۡ','د');rep(19,30,4,'نِيَ','نِي');rep(19,58,28,'بُ','بِ');rep(24,29,5,'بُ','بِ');rep(42,16,13,'هِ','هُ')
# ---------- apply
src,dst=sys.argv[1],sys.argv[2]
PREV=[''];TWN=set('\u064b\u064c\u064d\u0657\u065e\u0656')
d=json.load(gzip.open(src));ay=d['ay'];cnt=collections.Counter();log=[];idx=collections.Counter()
def retag(old,new,ot,rev=False):
    sm=difflib.SequenceMatcher(None,old,new,autojunk=False);nt=[]
    for t,i1,i2,j1,j2 in sm.get_opcodes():
        if t=='equal':nt+=list(ot[i1:i2])
        else:
            prev=[c for c in ot[i1:i2] if c!='.']
            for ch in new[j1:j2]:
                nt.append('.' if rev else 'I' if ch=='ٜ' else '.' if ch in WQ else (prev[0] if prev else ('D' if ch=='ّ' and j1<=2 else 'M')))
    return ''.join(nt)
for pg in d['P'][1:]:
    for L in pg['L']:
        if L[0]!='t':continue
        for sg in L[1]:
            key=tuple(ay[sg[0]]);ws=sg[1].split(' ');pos=0;nw=[];nt=[]
            for w in ws:
                t=sg[2][pos:pos+len(w)];pos+=len(w)+1
                if re.fullmatch('[٠-٩]+',w):nw.append(w);nt.append(t);continue
                i=idx[key];idx[key]+=1;h=H[key][i];assert K[key][i]==w
                new=w;why=''
                if (key[0],key[1],i) in MAN:new,why=MAN[(key[0],key[1],i)]
                elif w!=h:
                    c=clean(h,w)
                    if c!=w and not bad(c):new=c;why='تنظيف آلي (علامة مكررة/وقف)' if bad(w) else 'توحيد علامة الوقف على حفص'
                    elif bad(w):new=h;why='تعذّر — أُرجعت لحفص للمراجعة'
                if new[0] in 'وي' and t[0]=='D' and '\u0651' not in new[1:3] and PREV[0]:
                    pc=PREV[0].rstrip(WQ+'\u06de\u06e9')
                    if pc.endswith(('ن','نۡ')) or any(c in TWN for c in pc[-3:]):
                        new=new[0]+'\u0651'+new[1:];why=why or 'شدة الإدغام بلا غنة (الحرف أزرق في PDF)'
                PREV[0]=new
                if new!=w:
                    t=retag(w,new,t,new==h);cnt[why.split(' (')[0][:28]]+=1;log.append((key[0],key[1],i+1,h,w,new,why))
                assert len(t)==len(new);nw.append(new);nt.append(t)
            sg[1]=' '.join(nw);sg[2]='.'.join(nt) if False else ' '.join(nt).replace(' ','.')
            assert len(sg[1])==len(sg[2])
left=[k for k in MAN if not any(l[0]==k[0] and l[1]==k[1] and l[2]==k[2]+1 for l in log)]
print(cnt,'manual not applied (already equal?):',left)
gzip.open(dst,'wt',encoding='utf8',compresslevel=9).write(json.dumps(d,ensure_ascii=False,separators=(',',':')))
w=csv.writer(open('fix3-log.csv','w',encoding='utf-8-sig',newline=''));w.writerow(['سورة','آية','رقم الكلمة','حفص','قبل','بعد','السبب']);w.writerows(log)
