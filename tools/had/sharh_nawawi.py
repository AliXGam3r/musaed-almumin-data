import re,html,json,gzip,time,subprocess,os
h=open('toc.html',encoding='utf8',errors='ignore').read()
L=[(int(m.group(1)),html.unescape(re.sub('<[^>]+>','',m.group(2))).strip()) for m in re.finditer(r'href="https://shamela.ws/book/11244/(\d+)(?:#[^"]*)?"[^>]*>(.*?)</a>',h,flags=re.S)]
ch=[x for x in L if x[1]!='مقدمة'];assert len(ch)==42,len(ch)
os.makedirs('pg',exist_ok=True);last=None;out={};pid=ch[0][0];cur=0;empty=0
while empty<2 and pid<400:
    f=f'pg/{pid}.html'
    if not os.path.exists(f):
        subprocess.run(['curl','-s','-m','30','-A','Mozilla/5.0',f'https://shamela.ws/book/11244/{pid}','-o',f]);time.sleep(0.5)
    t=open(f,encoding='utf8',errors='ignore').read();m=re.search(r'<div class="nass"[^>]*data-page-id="(\d+)"[^>]*>(.*?)</div>\s*<div',t,flags=re.S)
    if not m or int(m.group(1))!=pid:empty+=1;pid+=1;continue
    empty=0
    while cur<41 and pid>=ch[cur+1][0]:cur+=1
    paras=[]
    for p in re.findall(r'<p>(.*?)</p>',m.group(2),flags=re.S):
        p=re.sub(r'<a [^>]*class="btn_tag.*?</a>','',p,flags=re.S);x=html.unescape(re.sub('<[^>]+>','',p)).strip()
        if re.fullmatch(r'[ـ_\s]+',x):break   # ما بعد الخط حواشي المحقق: لا تؤخذ
        if x:paras.append(x)
    out.setdefault(cur+1,{'t':ch[cur][1],'p':[]})['p']+=paras
    pid+=1
print('pages to',pid,'hadiths',len(out),[len(v['p']) for v in out.values()][:12],sum(len(' '.join(v['p'])) for v in out.values()))
pack={'v':1,'k':'nawawi','n':'شرح الأربعين النووية','a':'المنسوب إلى ابن دقيق العيد (ت 702هـ)','s':out}
z=gzip.compress(json.dumps(pack,ensure_ascii=False,separators=(',',':')).encode('utf8'),9,mtime=0);open('/home/claude/musaed-almumin-data/had/sharh.nawawi.v1.json.gz','wb').write(z);print('gz K',len(z)//1024)
print(out[1]['t'],'|',out[1]['p'][:3]);print(out[42]['t'],'|',out[42]['p'][-2:])
