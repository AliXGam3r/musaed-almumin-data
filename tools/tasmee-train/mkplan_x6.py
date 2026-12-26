# خطتا x6 و x7 (26 ديسمبر 2026): توسيع الأسلوبين الأضعف في القياس — السريع (حدر + أسرع المرتّلين) والبطيء (مجوّد/معلّم).
#   python3 mkplan_x6.py <hafs_reads_wpm.json> <used.json>     → plan_x6.json (سريع) و plan_x7.json (بطيء)
#   used.json: {"<set>|<rid>": [سور موجودة في البيانات]} من فهارس d/train/data/<tag>/index.json (لا تتكرر سورة لقارئ، ولا تدخل سور التحقق 18/36/67/78).
# قبلها (207 ساعات): مرتل متوسط 97 (116 صوتاً) · مرتل سريع 51 (39) · حدر ≈22 (3 أصوات) · مجوّد/معلّم ≈24 (9) · أصوات عادية 11.
# المبدأ: تنويع الأصوات أهم من الساعات — في السريع نزيد ساعة ونصفاً لكل صوت من أسرع 24 صوتاً (كان لأكثرها 0.4 ساعة)، وباقي مصحف سعد المقرن (حدر طبيعي).
#          خالد الشريمي (أسرع صوت طبيعي على mp3quran، 102 ك/د) يبقى خارج التدريب: هو اختبار التعميم على سريع لم يُسمع، وباقيه 2.3 ساعة فقط.
# في البطيء: خمس ساعات جديدة لكل صوت مجوّد/معلّم موجود (استُعمل من كل مصحف أقل من عُشره). أصوات التحقق (مصطفى إسماعيل، المعيقلي المجوّد) تبقى خارجاً.
import sys,json,random,os
HERE=os.path.dirname(os.path.abspath(__file__))
W={w['id']:w.get('wpm') for w in json.load(open(sys.argv[1],encoding='utf8'))};UU=json.load(open(sys.argv[2]))
USED={}
for k,v in UU.items():USED.setdefault(k.split('|')[1],set()).update(v)
PH=json.load(open(HERE+'/phon.json',encoding='utf8'));NW={}
for k,v in PH.items():
    s=int(k.split(':')[0]);NW[s]=NW.get(s,0)+len(v.split('|'))
TEST={18,36,67,78};ALL=list(range(1,115))
refs=json.load(open(HERE+'/refs.json',encoding='utf8'));byr={r['rid']:r for r in refs};H={}
def pick(rid,avail,wpm,hours,tag):
    av=[s for s in avail if s not in TEST and s not in USED.get(rid,set())];budget=wpm*60*hours;rng=random.Random(rid+':'+tag);rng.shuffle(av);out=[];tot=0
    for s in av:
        if NW[s]>0.45*budget or tot+NW[s]>budget*1.1:continue
        out.append(s);tot+=NW[s]
        if tot>=budget*0.95:break
    return sorted(out),tot
def add(P,rid,role,surahs,name,style,wpm,cfg=None):
    j={'rid':rid,'role':role,'set':'train','surahs':surahs}
    if cfg:j['cfg']=cfg
    P.append(j);h=sum(NW[s] for s in surahs)/wpm/60;H[style]=H.get(style,0)+h
    print(f'  {rid:15s} {name[:20]:20s} {style:10s} {role:5s} {wpm:5.1f} ك/د · {len(surahs):3d} سورة ≈ {h:4.1f} ساعة')
# ---- x6: السريع
P6=[]
su,_=pick('mq-257',byr['mq-257']['surahs'],83.2,7.0,'x6');add(P6,'mq-257','hadr',su,'سعد المقرن','حدر',83.2,cfg={'sub':1})
EXTRA={'hafs-13':('سعود الشريم',74.1),'hafs-22':('عبدالله خياط',72.5)}
fast=[(r['wpm'],r['rid'],r['name']) for r in refs if r.get('role')=='fast' and str(r.get('use','')).startswith('train') and (r.get('wpm') or 0)>=62.0]
fast+=[(w,rid,nm) for rid,(nm,w) in EXTRA.items()];fast.sort(reverse=True)
for wpm,rid,name in fast:
    av=byr[rid]['surahs'] if rid in byr and isinstance(byr[rid].get('surahs'),list) else ALL
    su,_=pick(rid,av,wpm,1.4,'x6')
    if su:add(P6,rid,'fast',su,name,'مرتل سريع',wpm)
# ---- x7: البطيء
P7=[]
STYLE=[('mq-51','عبدالباسط عبدالصمد','مجوّد',23.8,5.0),('mq-119','محمود خليل الحصري','مجوّد',22.2,5.0),('mq-113','محمد صديق المنشاوي','مجوّد',21.3,5.0),('hafs-907','محمود علي البنا','مجوّد',21.1,5.0),
       ('hafs-906','محمد الطبلاوي','مجوّد',18.7,5.0),('mq-332','محمود خليل الحصري','معلّم',33.3,4.0),('hafs-902','أيمن رشدي سويد','معلّم',33.9,4.0),('hafs-909','صابر عبدالحكم (بالتوسط)','مجوّد',41.3,2.0)]
for rid,name,style,wpm,hours in STYLE:
    av=byr[rid]['surahs'] if rid in byr and isinstance(byr[rid].get('surahs'),list) else ALL
    su,_=pick(rid,av,wpm,hours,'x7');add(P7,rid,'style',su,name,style,wpm)
json.dump(P6,open(HERE+'/plan_x6.json','w'),ensure_ascii=False);json.dump(P7,open(HERE+'/plan_x7.json','w'),ensure_ascii=False)
for nm,P in (('x6',P6),('x7',P7)):print(nm,'entries',len(P),'| surah jobs',sum(len(j['surahs']) for j in P))
print('ساعات الصوت المعالَج:',{k:round(v,1) for k,v in H.items()},'المجموع',round(sum(H.values()),1))
