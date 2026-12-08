import json,re,gzip,collections,os,sys
OUT='/home/claude/musaed-almumin-data/had';os.makedirs(OUT,exist_ok=True)
GR={'Al-Albani':'الألباني','Zubair Ali Zai':'زبير علي زئي','Muhammad Muhyi Al-Din Abdul Hamid':'محمد محيي الدين عبد الحميد','Shuaib Al Arnaut':'شعيب الأرناؤوط','Ahmad Muhammad Shakir':'أحمد محمد شاكر','Bashar Awad Maarouf':'بشار عواد معروف','Abu Ghuddah':'عبد الفتاح أبو غدة','Muhammad Fouad Abd al-Baqi':'محمد فؤاد عبد الباقي','Salim al-Hilali':'سليم الهلالي'}
BK=[('bukhari','صحيح البخاري','محمد بن إسماعيل البخاري'),('muslim','صحيح مسلم','مسلم بن الحجاج'),('abudawud','سنن أبي داود','أبو داود السجستاني'),('tirmidhi','جامع الترمذي','أبو عيسى الترمذي'),('nasai','سنن النسائي (المجتبى)','النسائي'),('ibnmajah','سنن ابن ماجه','ابن ماجه القزويني'),('malik','موطأ مالك','مالك بن أنس')]
def cls(g):
    s=g.lower()
    if 'mawdu' in s or 'batil' in s or 'fabricat' in s:return 'm'
    if 'very daif' in s or 'munkar' in s or 'matruk' in s or 'daif jiddan' in s:return 'v'
    if 'daif' in s or 'shadh' in s or 'mursal' in s or 'munqati' in s or 'mudtarib' in s:return 'd'
    if 'agreed' in s or ('bukhari' in s and 'muslim' in s):return 'a'
    if s.startswith('hasan') or (('hasan' in s) and 'sahih' not in s):return 'h'
    if 'sahih' in s or 'mutawatir' in s:return 's'
    if 'hasan' in s:return 'h'
    return ''
REP=[('Sahih - Agreed Upon','صحيح، متفق عليه'),('Sahih - Bukhari And Muslim','صحيح، أخرجه البخاري ومسلم'),('Sahih Bukhari','أخرجه البخاري'),('Sahih Muslim','أخرجه مسلم'),('Very Daif','ضعيف جداً'),('Isnaad Sahih','إسناده صحيح'),('Sahih Isnaad','إسناده صحيح'),('Isnaad Hasan','إسناده حسن'),('Hasan Isnaad','إسناده حسن'),('Isnaad Daif','إسناده ضعيف'),('Daif Isnaad','إسناده ضعيف'),('Hasan Sahih','حسن صحيح'),('Sahih Lighairihi','صحيح لغيره'),('Hasan Lighairihi','حسن لغيره'),('Lighairihi','لغيره'),('Mauquf','موقوف'),('Muquf','موقوف'),('Maqtu','مقطوع'),('Marfu','مرفوع'),('Mutawatir','متواتر'),('Mursal','مرسل'),('Munkar','منكر'),('Shadh','شاذ'),('Mawdu','موضوع'),('Batil','باطل'),('Sahih','صحيح'),('Hasan','حسن'),('Daif','ضعيف'),('Isnaad','الإسناد'),('Sanad','السند'),('Matn','المتن'),('Hadith','الحديث'),('And','و'),('After','بعد')]
CL={'a':'صحيح (متفق عليه)','s':'صحيح','h':'حسن','d':'ضعيف','v':'ضعيف جداً','m':'موضوع'}
def ar(g):
    t=g
    for a,b in REP:t=re.sub(r'\b'+re.escape(a)+r'\b',b,t)
    t=re.sub(r'\s+',' ',t).strip(' -')
    if re.search('[A-Za-z]',t):
        c=cls(g);nums=' '.join(re.findall(r'\([^)]*\)',g))
        return (CL.get(c,'')+' '+nums).strip() or None
    return t
def level(cs):
    cs=[c for c in cs if c]
    if not cs:return 'u'
    acc=[c for c in cs if c in 'ash'];rej=[c for c in cs if c in 'dvm']
    if acc and rej:return 'x'
    if acc:
        if 'a' in acc:return 'a'
        return 's' if all(c=='s' for c in acc) else 'h'
    n=collections.Counter(rej);top=max(n.values());c=[k for k in 'dvm' if n.get(k,0)==top][0];return c
rep={};unk=collections.Counter()
for k,name,auth in BK:
    r=json.load(open(f'raw/{k}.json'));hj=json.load(open(f'hj/{k}.json'))
    byE={c['english'].strip():c['arabic'] for c in hj['chapters']};byI={c['id']:c['arabic'] for c in hj['chapters']}
    secs={};
    for sk,sv in r['metadata']['sections'].items():
        i=int(sk)
        if not sv:continue
        a=byE.get(sv.strip()) or byI.get(i)
        secs[i]=re.sub(r'\s+',' ',a).strip() if a else sv
    order=sorted(secs);sidx={s:j for j,s in enumerate(order)}
    G=[];gs=[];gsi={};H=[];lv=collections.Counter()
    for h in r['hadiths']:
        t=(h.get('text') or '').strip()
        if not t:continue
        t=t.replace('‏','').replace('‎','').strip()
        gl=[];cs=[]
        for x in h.get('grades',[]):
            nm=GR.get(x['name']);
            if not nm:unk[x['name']]+=1;continue
            a=ar(x['grade'].strip())
            if not a:unk['G:'+x['grade']]+=1;continue
            if nm not in G:G.append(nm)
            if a not in gsi:gsi[a]=len(gs);gs.append(a)
            gl.append([G.index(nm),gsi[a]]);cs.append(cls(x['grade']))
        L={'bukhari':'B','muslim':'M'}.get(k) or level(cs)
        lv[L]+=1
        b=h.get('reference',{}).get('book',0)
        H.append([h['hadithnumber'],sidx.get(b,-1),t,gl,L])
    pack={'k':k,'n':name,'a':auth,'v':1,'src':'fawazahmed0/hadith-api (Unlicense) · أسماء الكتب من hadith-json','sec':[secs[s] for s in order],'G':G,'gs':gs,'h':H}
    raw=json.dumps(pack,ensure_ascii=False,separators=(',',':')).encode('utf8')
    z=gzip.compress(raw,9,mtime=0);open(f'{OUT}/{k}.v1.json.gz','wb').write(z)
    rep[k]={'n':name,'a':auth,'c':len(H),'z':len(z),'lv':dict(lv),'f':f'had/{k}.v1.json.gz'}
    print(k,len(H),'secs',len(order),'gz',len(z)//1024,'K raw',len(raw)//1024,'K',dict(lv),'gstrings',len(gs))
# الأربعون النووية
r=json.load(open('raw/nawawi.json'));H=[];NW=[]
def strip(t):return re.sub('[ً-ْٰـ]','',t)
for h in r['hadiths']:
    t=h['text'].strip();s=strip(t);ii=[x for x in (s.find('حديث حسن'),s.find('حديث صحيح')) if x>0];i=min(ii) if ii else s.rfind('رواه');tail=s[i:] if i>0 else ''
    if ('البخاري' in tail and 'مسلم' in tail) or 'متفق عليه' in tail:L='a'
    elif 'حديث حسن صحيح' in tail or 'حديث صحيح' in tail:L='s'
    elif 'حديث حسن' in tail or 'بأسانيد حسنة' in tail:L='h'
    elif 'البخاري' in tail or 'مسلم' in tail:L='s'
    else:L='u'
    H.append([h['hadithnumber'],0,t,[],L]);NW.append(str(h['hadithnumber'])+L)
pack={'k':'nawawi','n':'الأربعون النووية','a':'يحيى بن شرف النووي','v':1,'src':'fawazahmed0/hadith-api (Unlicense)','sec':['الأربعون النووية'],'G':[],'gs':[],'h':H,'note':'الدرجة هنا من عبارة الإمام النووي نفسه في آخر كل حديث.'}
z=gzip.compress(json.dumps(pack,ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);open(f'{OUT}/nawawi.v1.json.gz','wb').write(z)
rep['nawawi']={'n':pack['n'],'a':pack['a'],'c':len(H),'z':len(z),'lv':dict(collections.Counter(x[4] for x in H)),'f':'had/nawawi.v1.json.gz'}
json.dump({'v':1,'books':rep,'order':['nawawi']+[b[0] for b in BK]},open(f'{OUT}/index.v1.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
print('unknown',unk.most_common(12))

print(' '.join(NW))

# ربط أحاديث الأربعين النووية بمواضعها في الكتب (بالرقم المذكور في نص النووي، مع التحقق من تطابق المتن)
def nrm(s):
    s=re.sub('[ً-ْٰـ]','',s);s=re.sub('[أإآٱ]','ا',s).replace('ى','ي').replace('ة','ه');return re.sub('[^ء-ي ]',' ',s)
NAMES=[('البخاري','bukhari'),('مسلم','muslim'),('الترمذي','tirmidhi'),('ابن ماجه','ibnmajah'),('أبو داود','abudawud'),('النسائي','nasai')]
packs={k:json.load(gzip.open(f'{OUT}/{k}.v1.json.gz')) for k,_,_ in BK}
byn={k:{h[0]:h for h in p['h']} for k,p in packs.items()}
nw={};ok=0;bad=0
for h in json.load(open('raw/nawawi.json'))['hadiths']:
    s=strip(h['text']);toks=set(w for w in nrm(s).split() if len(w)>3)
    for nm,k in NAMES:
        for m in re.finditer(nm+r'\s*\[رقم:\s*(\d+)\]',s):
            n=int(m.group(1));t=byn[k].get(n)
            if not t:bad+=1;continue
            tt=set(w for w in nrm(t[2]).split() if len(w)>3);ov=len(toks&tt)/max(1,min(len(toks),len(tt)))
            if ov>=0.45:nw.setdefault(k,{})[str(n)]=h['hadithnumber'];ok+=1
            else:bad+=1
idx=json.load(open(f'{OUT}/index.v1.json'));idx['nw']=nw;json.dump(idx,open(f'{OUT}/index.v1.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
print('nawawi links ok',ok,'rejected',bad,{k:len(v) for k,v in nw.items()})

# مطابقة بالمتن لما لم يُذكر رقمه: أعلى تطابق في الكتب التي سمّاها النووي
tok={k:[(h[0],set(w for w in nrm(h[2]).split() if len(w)>3)) for h in p['h']] for k,p in packs.items()}
add=0
for h in json.load(open('raw/nawawi.json'))['hadiths']:
    s=strip(h['text']);i=s.rfind('رواه');ii=[x for x in (s.find('حديث حسن'),s.find('حديث صحيح')) if x>0];cut=min(ii+[i]) if (ii or i>0) and min(ii+[i])>0 else len(s)
    matn=set(w for w in nrm(s[:cut]).split() if len(w)>3);tail=s[cut:]
    if len(matn)<6:continue
    for nm,k in NAMES:
        if nm not in tail or any(v==h['hadithnumber'] for v in nw.get(k,{}).values()):continue
        best=(0,None)
        for n,tt in tok[k]:
            ov=len(matn&tt)/len(matn)
            if ov>best[0]:best=(ov,n)
        if best[0]>=0.72:nw.setdefault(k,{})[str(best[1])]=h['hadithnumber'];add+=1
idx['nw']=nw;json.dump(idx,open(f'{OUT}/index.v1.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
print('text-matched',add,{k:len(v) for k,v in nw.items()})
