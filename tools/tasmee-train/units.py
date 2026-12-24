# وحدات المقارنة: حرف / حركة قصيرة / مدّ، مع ضمّ المكرّر
import re,edlib
SKV='َُِ';SKX='ڇؙ۪ۜـ';SKM={'ۦ':'ي','ۥ':'و','ں':'ن','۾':'م','ٲ':'ا'};LONGV='اۦۥ'
def ustr(s):
    u=[]
    for ch in s:
        if ch in SKX or ch==' ':continue
        if ch=='ٲ':ch='ا'
        k='V' if ch in SKV else ('L' if ch in LONGV else 'C')
        c=SKM.get(ch,ch) if k=='C' else ch
        key=k+c
        if u and u[-1]==key and k!='V':continue
        u.append(key)
    # حرف واحد لكل وحدة
    return ''.join(chr(0x4E00+hash_(x)) for x in u)
_H={}
def hash_(x):
    if x not in _H:_H[x]=len(_H)
    return _H[x]
def uer(h,r):
    # نسبة خطأ الوحدات بين مسموع h ومطلوب r (نصّان بالرموز الصوتية)
    a=ustr(h);b=ustr(r)
    if not b:return 0.0,0,0
    d=edlib.align(a,b)['editDistance'];return d/len(b),d,len(b)

def cons(s):
    # هيكل الحروف فقط (بلا حركات ولا مدود)
    o=[]
    for ch in s:
        if ch in SKX or ch in SKV or ch in LONGV or ch==' ':continue
        c=SKM.get(ch,ch)
        if o and o[-1]==c:continue
        o.append(c)
    return ''.join(o)
def cer(h,r):
    a=cons(h);b=cons(r)
    if not b:return 0,0
    return edlib.align(a,b)['editDistance'],len(b)
