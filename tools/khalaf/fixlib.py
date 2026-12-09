import re
V=set('ًٌٍَُِٜٖۡٗٞ')
LET=set(chr(c) for c in range(0x621,0x64b))|set('ٱ')
WQ='ۖۗۘۙۚۛ'
def bad(w):
    cur=[]
    for ch in w+'ب':
        if ch in LET or ch in 'ۥۦ':
            if sum(1 for x in cur if x in V)>1:return 'multi'
            if cur.count('ّ')>1:return 'dblshadda'
            cur=[]
        else:cur.append(ch)
    core=w.rstrip(WQ+'۩۞')
    if any(c in WQ for c in core):return 'waqf-mid'
    if w and w[0] not in LET and w[0] not in '۞۩':return 'lead-mark'
    return ''
def split(w):
    out=[];
    for ch in w:
        if ch in LET or ch in 'ۥۦ۞۩' or not out:out.append([ch,''])
        else:out[-1][1]+=ch
    return out
def join(t):return ''.join(a+b for a,b in t)
def waqf_from(h,k):
    tail=''.join(c for c in h if c in WQ)
    k2=''.join(c for c in k if c not in WQ)
    return k2+tail if tail else k2
def clean(h,k):
    k=waqf_from(h,k);t=split(k)
    for i,(b,m) in enumerate(t):
        if 'ٜ' in m and 'ۡ' in m:m=m.replace('ٜ','')
        if 'ٜ' in m and 'َ' in m:m=m.replace('ٜ','')
        if i==len(t)-1 and b in 'ىا' and 'ۡ' in m and i>0:m=m.replace('ۡ','')
        if b=='ى' and 'ٰ' in m and 'َ' in m:m=m.replace('َ','')
        t[i][1]=m
    return join(t)
