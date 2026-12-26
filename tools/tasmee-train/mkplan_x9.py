# خطة x9 (26 ديسمبر 2026): تغطية نص السور الطويلة بأصوات أكثر.
# القياس قبلها (كل الدفعات حتى x8): وسيط الأصوات لكل سورة 24، لكن السور الطويلة سمعها النموذج من 8–13 صوتاً فقط
#   (البقرة 8، الكهف 8، التوبة 9، آل عمران 10، الأعراف 10، الشعراء 11، الأنعام 11، النساء 11…) — ثلث كلمات المصحف في 8 سور بأقل من 12 صوتاً،
#   لأن خطط الدفعات الصغيرة كانت تستبعد السورة التي تزيد عن 45% من ميزانية القارئ.
# الخطة: لكل سورة قليلة الأصوات نضيف 4–5 أصوات جديدة عليها (3 مرتّل متوسط + 1–2 مرتّل سريع)، وكل صوت يأخذ سورة طويلة واحدة على الأكثر (تنويع الأصوات).
#   python3 mkplan_x9.py <surah_cov.json> <used.json>   → plan_x9.json     (surah_cov: {"س": {"v": عدد الأصوات, "rids": [...]}} من فهارس البيانات)
import sys,json,random,os
HERE=os.path.dirname(os.path.abspath(__file__));COV=json.load(open(sys.argv[1]));UU=json.load(open(sys.argv[2]));USED={}
for k,v in UU.items():USED.setdefault(k.split('|')[1],set()).update(v)
for pf in ('plan_x6.json','plan_x7.json','plan_x8.json'):
    for j in json.load(open(HERE+'/'+pf,encoding='utf8')):USED.setdefault(j['rid'],set()).update(j['surahs'])
PH=json.load(open(HERE+'/phon.json',encoding='utf8'));NW={}
for k,v in PH.items():
    s=int(k.split(':')[0]);NW[s]=NW.get(s,0)+len(v.split('|'))
refs=json.load(open(HERE+'/refs.json',encoding='utf8'))
pool={'slow':[],'fast':[]}
for r in refs:
    if not str(r.get('use','')).startswith('train') or r.get('role') not in pool or not isinstance(r.get('surahs'),list) or not r.get('wpm'):continue
    pool[r['role']].append(r)
rng=random.Random('x9');rng.shuffle(pool['slow']);rng.shuffle(pool['fast'])
target=sorted((int(s) for s,c in COV.items() if c['v']<14 and NW[int(s)]>=800),key=lambda s:COV[str(s)]['v'])
taken=set();P={};H=0;rows=[]
for s in target:
    need=5 if COV[str(s)]['v']<12 else 4;got=[]
    for role,k in (('slow',3),('fast',need-3)):
        for r in pool[role]:
            if k<=0:break
            rid=r['rid']
            if rid in taken or s not in r['surahs'] or s in USED.get(rid,set()) or rid in COV[str(s)]['rids']:continue
            taken.add(rid);got.append((rid,role,r['wpm'],r['name']));k-=1
    for rid,role,wpm,name in got:
        P.setdefault((rid,role),[]).append(s);H+=NW[s]/wpm/60
    rows.append((s,NW[s],COV[str(s)]['v'],[g[3][:14] for g in got]))
plan=[{'rid':rid,'role':role,'set':'train','surahs':sorted(ss)} for (rid,role),ss in P.items()]
json.dump(plan,open(HERE+'/plan_x9.json','w'),ensure_ascii=False)
for s,nw,v,names in rows:print(f'  سورة {s:3d} · {nw:5d} كلمة · كان {v:2d} صوتاً · +{len(names)}: {"، ".join(names)}')
print('x9 entries',len(plan),'| surah jobs',sum(len(j['surahs']) for j in plan),'| ساعات خام ≈',round(H,1))
