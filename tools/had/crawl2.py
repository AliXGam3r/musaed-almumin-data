import re,html,json,gzip,time,subprocess,sys,os
bid=sys.argv[1];S=int(sys.argv[2]);E=int(sys.argv[3]);tag=sys.argv[4];delay=float(sys.argv[5])
out=f'raw_{bid}_{tag}.jsonl';done=set()
if os.path.exists(out):
    for l in open(out,encoding='utf8'):
        try:done.add(json.loads(l)['id'])
        except Exception:pass
def get(u):
    for a in range(4):
        r=subprocess.run(['curl','-s','-m','40','-A','Mozilla/5.0',u],capture_output=True)
        if r.returncode==0 and len(r.stdout)>2000:return r.stdout.decode('utf8','ignore')
        time.sleep(3+a*5)
    return ''
if not os.path.exists(f'toc_{bid}.html'):open(f'toc_{bid}.html','w',encoding='utf8').write(get(f'https://shamela.ws/book/{bid}'))
f=open(out,'a',encoding='utf8');pid=max(done)+1 if done else S;miss=0
while miss<6 and pid<=E:
    t=get(f'https://shamela.ws/book/{bid}/{pid}');time.sleep(delay)
    m=re.search(r'<div class="nass"[^>]*data-page-id="(\d+)"[^>]*data-page-num="([^"]*)"[^>]*>(.*?)</div>\s*<div',t,flags=re.S)
    if not m or int(m.group(1))!=pid:miss+=1;pid+=1;continue
    miss=0;main=[];foot=[];cur=main
    for p in re.findall(r'<p>(.*?)</p>',m.group(3),flags=re.S):
        p=re.sub(r'<a [^>]*class="btn_tag.*?</a>','',p,flags=re.S)
        x=html.unescape(re.sub('<[^>]+>','',re.sub(r'<span class="c(\d)">',lambda g:'\x01' if g.group(1)=='1' else '',p))).strip()
        if re.fullmatch(r'[ـ_\s]+',x):cur=foot;continue
        if x:cur.append(x)
    vol=re.search(r'id="fld_part_top"[^>]*value="([^"]*)"',t) or re.search(r'الجزء[^<]{0,40}',t)
    f.write(json.dumps({'id':pid,'pg':m.group(2),'p':main},ensure_ascii=False)+'\n');f.flush();pid+=1
open(f'done_{bid}_{tag}','w').write(str(pid))
