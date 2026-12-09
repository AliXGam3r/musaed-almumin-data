# Dabt-driven tajweed classifier for KFGQPC riwaya texts. codes per char: one of '.', 'L'(m6) 'W'(m4) 'J'(m2) 'T'(m1) 'G'(ghn) 'Q'(qal) 'F'(taf) 'S'(sil)
import re
FATHA,DAMMA,KASRA,SHADDA='َ','ُ','ِ','ّ'
MADDAH,DAGGER='ٓ','ٰ'
TAN_ST={'ً':'a','ٌ':'u','ٍ':'i'}          # stacked -> izhar
TAN_OP={'ٗ':'a','ٞ':'u','ٖ':'i'}          # sequential -> idgham/ikhfa
MEEM_IQ={'ۢ','ۭ'}
HAMZA_MARK={'ٔ','ٕ'}
LET=set(chr(c) for c in range(0x621,0x64b))|{'ٱ','ے','ی'}
SMALL={'ۥ','ۦ'}                                # small waw / small ya (spacing)
HAMZAS=set('ءأإؤئ')
QAL=set('قطبجد'); ISTILA=set('خصضغطقظ')
CFG={'mash':{'suk':'ۡ','sil':{'ْ','۠'}},'magh':{'suk':'ْ','sil':{'۟'}}}
FAM={'khalaf':'mash','hafs':'mash','shouba':'mash','doori':'mash','soosi':'mash','bazzi':'mash','qumbul':'mash','warsh':'magh','qaloon':'magh'}
OPT={'wasl_sil':1,'lamsh_sil':1,'qal_end':1,'arid':1,'leen':1,'idgh_next':0,'taf_istila':1,'taf_lam':0,'m1_plain':0}
def tokens(text):
    """-> list of dict(base,marks,start,end,word) ; text is the ayah text without the trailing number"""
    T=[];w=0;i=0;n=len(text)
    while i<n:
        ch=text[i]
        if ch==' ' or ch==' ': w+=1;i+=1;continue
        if ch in LET or ch in SMALL:
            j=i+1
            while j<n and not(text[j] in LET or text[j] in SMALL or text[j] in '  ' or text[j] in '۞۩' or '٠'<=text[j]<='٩'): j+=1
            T.append({'b':ch,'m':text[i+1:j],'s':i,'e':j,'w':w});i=j
        else: i+=1
    return T
def classify(text,riw='hafs',opt=OPT,last_ayah_in_surah=False):
    cfg=CFG[FAM[riw]];SUK=cfg['suk'];SIL=cfg['sil']
    T=tokens(text);n=len(T);code=['.']*len(text);sec=[]
    PAUSE=set(opt.get('pause','\u06d6\u06d7\u06d8\u06da\u06dc'))
    def setc(t,c,force=False):
        for k in range(t['s'],t['e']):
            if code[k]=='.' or force: code[k]=c
    for t in T:
        m=t['m']
        t['sh']=SHADDA in m;t['suk']=SUK in m;t['sil']=any(x in m for x in SIL)
        t['v']='a' if FATHA in m else 'u' if DAMMA in m else 'i' if KASRA in m else None
        t['tn']=next((TAN_ST[x] for x in m if x in TAN_ST),None);t['to']=next((TAN_OP[x] for x in m if x in TAN_OP),None)
        t['md']=MADDAH in m or t['b']=='آ';t['wq']=any(x in PAUSE for x in m);t['dg']=DAGGER in m;t['iq']=any(x in MEEM_IQ for x in m);t['hz']=t['b'] in HAMZAS or any(x in HAMZA_MARK for x in m)
        t['wasl']=t['b']=='ٱ' or (t['b']=='ا' and '۬' in m)
        if t['wasl']: t['v']=None
        if SUK=='ْ' and t['b']=='ا' and t['suk']: t['suk']=False;t['sil']=True
        t['bare']=not(t['sh'] or t['suk'] or t['sil'] or t['v'] or t['tn'] or t['to'] or t['md'] or t['dg'])
        t['small']=t['b'] in SMALL
    def nxt(i):   # next pronounced-relevant token (skip silent-marked and wasl alif and lam shamsiyya handled separately)
        j=i+1
        while j<n and (T[j]['sil'] or ((T[j]['wasl'] or (T[j]['b'] in 'ٱا' and T[j]['bare'])) and T[j]['w']!=T[i]['w']) or (T[j]['b'] in 'اى' and T[j]['bare'] and j==i+1 and (T[i]['to'] or T[i]['tn'] or T[i]['iq']))): j+=1
        return T[j] if j<n else None
    if n: T[-1]['wq']=True
    for i in range(n-1):
        if T[i+1]['wq'] and T[i+1]['sil'] and T[i+1]['w']==T[i]['w']: T[i]['wq']=True
    words={}
    for t in T: words.setdefault(t['w'],[]).append(t)
    def muq(w):
        ts=words[w];return any(x['md'] for x in ts) and not any(x['v'] or x['suk'] or x['sh'] or x['tn'] or x['to'] for x in ts) and len(ts)<=5
    def jalala(t):
        ts=words[t['w']];s=''.join(x['b'] for x in ts)
        return ('لله' in s) and t['b']=='ل' and (s.endswith('لله') or s.endswith('للهم'))
    for i,t in enumerate(T):
        b=t['b'];p=T[i-1] if i else None;q=T[i+1] if i+1<n else None;nx=nxt(i)
        last=(i==n-1)
        # ---- silent
        if t['sil']: setc(t,'S');continue
        if t['wasl']:
            if opt['wasl_sil'] and i>0: setc(t,'S')
            continue
        if b=='ل' and t['sh'] and jalala(t) and q and q['b']=='ه':
            k=i-1
            while k>=0 and not (T[k]['v'] or T[k]['tn'] or T[k]['to']): k-=1
            if k<0 or T[k]['v'] in('a','u') or (T[k]['w']!=t['w'] and (T[k]['tn'] in('a','u') or T[k]['to'] in ('a','u'))) : setc(t,'F')
            continue
        if b=='ل' and jalala(t): 
            if not t['bare']: pass
            else: continue
        if b=='ل' and t['bare'] and p and (p['wasl'] or p['b'] in 'ٱا') and p['w']==t['w'] and q and q['sh'] and q['w']==t['w'] and opt['lamsh_sil']: setc(t,'S');continue
        # ---- madd with maddah sign
        if t['md']:
            same=q and q['w']==t['w']
            q2=T[i+2] if i+2<n and T[i+2]['w']==t['w'] else None
            hv=(b=='ر' and t['v'] in('a','u')) or b in ISTILA
            if hv: sec.append((t['w'],'F'))
            if muq(t['w']): setc(t,'L')
            elif same and (q['sh'] or q['suk'] or (q['b']=='ل' and q['bare'] and q2 and q2['sh'])): setc(t,'L')
            elif t['hz'] and b!='آ' and not (same and q['hz']): pass
            elif not same and t['wq']: setc(t,'T')
            elif same and q['hz']: setc(t,'W')
            else: setc(t,'W2')
            continue
        # ---- noon / tanween / meem
        if b in 'نم' and t['sh']:
            if i>0: setc(t,'G')
            continue
        if b=='ن' and (t['bare'] or t['iq']) and nx is not None and not (t['wq'] and not t['iq']):
            if t['iq'] or nx['b']=='ب': setc(t,'G'); sec.append((t['w'],'S'))
            elif nx['sh'] and nx['b'] in 'لر': setc(t,'S')
            elif riw=='khalaf' and nx['b'] in 'يو' and (nx['sh'] or nx['w']!=t['w']): setc(t,'S')   # خلف: إدغام بلا غنة في الواو والياء
            elif nx['b'] in 'ينمو' and (nx['sh'] or nx['w']!=t['w']): setc(t,'S'); setc(nx,'G',True); nx['lock']=1
            elif nx['sh']: setc(t,'S')
            else: setc(t,'G')
            continue
        if b=='م' and t['bare'] and nx is not None and nx['b']=='ب' and not t['wq']: setc(t,'G');continue
        if (t['to'] or t['iq']) and nx is not None:
            if nx['b'] in 'لر' and not t['iq']: sec.append((t['w'],'S'))
            elif riw=='khalaf' and nx['b'] in 'يو' and not t['iq']: sec.append((t['w'],'S'))
            elif nx['b'] in 'ينمو' and not t['iq']: sec.append((t['w'],'S')); setc(nx,'G',True); nx['lock']=1
            else:
                t['tg']=1
        # ---- idgham of other bare consonants into next shadda
        if t['bare'] and b not in 'اوىيٱ' and nx is not None and nx['sh'] and not t['small'] and nx['b']!=b: setc(t,'S');continue
        # ---- small letters / dagger: madd tabi'i (2)
        if t['small'] or b=='ۧ': setc(t,'T');continue
        # ---- qalqala
        if b in QAL and (t['suk'] or (t['wq'] and opt['qal_end'])):
            setc(t,'Q')
            if t.get('tg'): sec.append((t['w'],'G'))
            continue
        # ---- tafkhim
        if b=='ر':
            heavy=False
            stop=t['wq'] and not t['sh'] and not (t['tn']=='a' or t['to']=='a')
            if not stop and (t['v'] in('a','u') or t['tn'] in('a','u') or t['to'] in('a','u')): heavy=True
            elif not stop and (t['v']=='i' or t['tn']=='i' or t['to']=='i'): heavy=False
            elif t['suk'] or stop or t['bare']:
                # look back for vowel
                k=i-1
                while k>=0 and not (T[k]['v'] or T[k]['tn'] or T[k]['to']): k-=1
                pv=T[k]['v'] if k>=0 else 'a'
                if i>0 and T[i-1]['b'] in 'يى' and (T[i-1]['suk'] or T[i-1]['bare']) and k>=0 and (T[k]['v'] in('a','i')) and T[i-1]['w']==t['w']: heavy=False
                elif pv in('a','u'): heavy=True
                elif pv=='i': heavy= bool(q and q['b'] in ISTILA and q['w']==t['w'] and q['v']!='i')
            if heavy and riw=='warsh' and (t['v'] in('a','u') or t['tn'] in('a','u') or t['to'] in('a','u')):
                ws=words[t['w']];ix=ws.index(t);thin=False
                if ix>0:
                    a=ws[ix-1]
                    if a['v']=='i' and not (ix-1==0 and a['b'] in 'بل' and not a['sh']): thin=True
                    elif a['b'] in 'يى\u06d2' and (a['suk'] or a['bare']) and not a['v']: thin=True
                    elif a['suk'] and ix>1 and ws[ix-2]['v']=='i' and a['b'] not in 'صطظقضغ' and not (ix-2==0 and ws[0]['b'] in 'بل'): thin=True
                if thin:
                    after=[x for x in ws[ix+1:ix+3] if not (x['b'] in 'اى' and x['bare'])]
                    sk=''.join(x['b'] for x in ws)
                    if any(x['b'] in 'صطظقض' for x in ws[ix+1:ix+3]): thin=False
                    elif any(x['b']=='ر' for x in ws[ix+1:ix+3]): thin=False
                    elif any(nm in sk for nm in ('برهيم','برهم','عمرن')) or ('سر' in sk and sk.endswith('يل')) or sk in('إرم','ارم'): thin=False
                if thin: heavy=False
            if heavy:
                setc(t,'F')
                if t['dg']: sec.append((t['w'],'T'))
                if t.get('tg'): sec.append((t['w'],'G'))
                continue
        if riw=='warsh' and b=='ل' and t['v']=='a' and p is not None and p['w']==t['w'] and p['b'] in 'صطظ' and (p['v']=='a' or p['suk'] or (p['bare'] and not p['sil'])) and not jalala(t):
            setc(t,'F');continue
        if b in ISTILA and opt['taf_istila']:
            setc(t,'F')
            if t['dg']: sec.append((t['w'],'T'))
            if t.get('tg'): sec.append((t['w'],'G'))
            continue
        if t.get('tg'): setc(t,'G');continue
        if t['dg'] and not (b=='ى' and not t['v'] and not (q and q['w']==t['w'])):
            setc(t,'T')
            if b=='ى' and not t['v']: sec.append((t['w'],'S'))
            continue
    # ---- 'arid lissukun / leen before a stopping letter (ayah end or pause mark)
    if opt['arid']:
        for i,z in enumerate(T):
            if not z.get('wq') or i==0: continue
            if z['sil']:
                if '\u06e0' in z['m'] or i<2: continue
                continue
            y=T[i-1]
            if y['w']!=z['w'] or muq(z['w']) or y.get('lock'): continue
            if z['md'] or (z['bare'] and z['b'] in 'اوىي'): continue
            if y['dg'] and not y['md']: setc(y,'J',True)
            elif y['bare'] and y['b'] in 'اوىي\u06d2' : setc(y,'J',True)
            elif opt['leen'] and y['suk'] and y['b'] in 'وي' and i>=2 and T[i-2]['v']=='a': setc(y,'J',True)
    out=''.join('W' if c=='W2' else c for c in code)
    classify.sec=sec
    return out
