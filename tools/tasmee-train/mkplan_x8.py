# خطة x8 (26 ديسمبر 2026): دفعة ثانية من المجوّد/المعلّم — نسبة القبول في المجوّد ≈40% (أنفاس طويلة ومواضع وقف غير محسومة)، فنضاعف الخام.
#   python3 mkplan_x8.py <used.json>   (يستبعد أيضاً سور plan_x7.json)   → plan_x8.json
import sys,json,random,os
HERE=os.path.dirname(os.path.abspath(__file__));UU=json.load(open(sys.argv[1]));USED={}
for k,v in UU.items():USED.setdefault(k.split('|')[1],set()).update(v)
for j in json.load(open(HERE+'/plan_x7.json',encoding='utf8')):USED.setdefault(j['rid'],set()).update(j['surahs'])
PH=json.load(open(HERE+'/phon.json',encoding='utf8'));NW={}
for k,v in PH.items():
    s=int(k.split(':')[0]);NW[s]=NW.get(s,0)+len(v.split('|'))
TEST={18,36,67,78};ALL=list(range(1,115));byr={r['rid']:r for r in json.load(open(HERE+'/refs.json',encoding='utf8'))};P=[];H=0
STYLE=[('mq-51','عبدالباسط عبدالصمد','مجوّد',23.8,6.0),('mq-119','محمود خليل الحصري','مجوّد',22.2,6.0),('mq-113','محمد صديق المنشاوي','مجوّد',21.3,6.0),('hafs-907','محمود علي البنا','مجوّد',21.1,6.0),
       ('hafs-906','محمد الطبلاوي','مجوّد',18.7,6.0),('mq-332','محمود خليل الحصري','معلّم',33.3,5.0),('hafs-902','أيمن رشدي سويد','معلّم',33.9,5.0),('hafs-909','صابر عبدالحكم (بالتوسط)','مجوّد',41.3,3.0)]
for rid,name,style,wpm,hours in STYLE:
    av=byr[rid]['surahs'] if rid in byr and isinstance(byr[rid].get('surahs'),list) else ALL
    av=[s for s in av if s not in TEST and s not in USED.get(rid,set())];budget=wpm*60*hours;rng=random.Random(rid+':x8');rng.shuffle(av);out=[];tot=0
    for s in av:
        if NW[s]>0.45*budget or tot+NW[s]>budget*1.1:continue
        out.append(s);tot+=NW[s]
        if tot>=budget*0.95:break
    P.append({'rid':rid,'role':'style','set':'train','surahs':sorted(out)});h=tot/wpm/60;H+=h
    print(f'  {rid:10s} {name[:22]:22s} {style:6s} {wpm:5.1f} ك/د · {len(out):3d} سورة ≈ {h:4.1f} ساعة')
json.dump(P,open(HERE+'/plan_x8.json','w'),ensure_ascii=False);print('x8 entries',len(P),'| surah jobs',sum(len(j['surahs']) for j in P),'| ساعات خام',round(H,1))
