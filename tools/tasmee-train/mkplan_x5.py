# خطة x5: موازنة أساليب التلاوة في التدريب (مجوّد/معلّم = بطيء، حدر = سريع، مرتل سريع) + استرجاع ما كان يُهمَل من الأنفاس الطويلة.
#   python3 mkplan_x5.py <mp3q_reciters.json> <hafs_reads_wpm.json> <used.json>     → يحدّث refs.json ويكتب plan_x5.json
#   used.json: {"<set>|<rid>": [سور موجودة في البيانات]} من فهارس d/train/data/<tag>/index.json (حتى لا تتكرر سورة لقارئ، ولا تدخل سور التحقق).
# ما وُزن قبلها (166 ساعة): مرتل 86% · حدر 7% · معلّم 4% · مجوّد 3%.
import sys,json,random,os
HERE=os.path.dirname(os.path.abspath(__file__))
MQ=json.load(open(sys.argv[1],encoding='utf8'))['reciters'];W={w['id']:w.get('wpm') for w in json.load(open(sys.argv[2],encoding='utf8'))};UU=json.load(open(sys.argv[3]))
USED={};TRAIN={}
for k,v in UU.items():
    st,rid=k.split('|');USED.setdefault(rid,set()).update(v)
    if st=='train':TRAIN.setdefault(rid,set()).update(v)
mos={}
for r in MQ:
    for m in r['moshaf']:mos[m['id']]=(r['name'],m['name'],m['server'],[int(x) for x in m['surah_list'].split(',') if x])
PH=json.load(open(HERE+'/phon.json',encoding='utf8'));NW={}
for k,v in PH.items():
    s=int(k.split(':')[0]);NW[s]=NW.get(s,0)+len(v.split('|'))
TEST={18,36,67,78};ALL=list(range(1,115))
WHY_FA='من أسرع المصاحف المرتّلة برواية حفص على mp3quran — لتنويع أساليب التدريب (المرتل السريع)؛ كل مقطع يُتحقق من مطابقته للنص آلياً'
refs=json.load(open(HERE+'/refs.json',encoding='utf8'));byr={r['rid']:r for r in refs};P=[];H={}
def pick(rid,avail,wpm,hours):
    av=[s for s in avail if s not in TEST and s not in USED.get(rid,set())];budget=wpm*60*hours;rng=random.Random(rid+':x5');rng.shuffle(av);out=[];tot=0
    for s in av:
        if NW[s]>0.45*budget or tot+NW[s]>budget*1.1:continue
        out.append(s);tot+=NW[s]
        if tot>=budget*0.95:break
    return sorted(out),tot
def add(rid,role,surahs,name,style,wpm,note,cfg=None,sfx=None):
    j={'rid':rid,'role':role,'set':'train','surahs':surahs}
    if cfg:j['cfg']=cfg
    if sfx:j['sfx']=sfx
    P.append(j);h=sum(NW[s] for s in surahs)/wpm/60;H[style]=H.get(style,0)+h
    print(f'  {rid:15s} {name[:18]:18s} {style:9s} {role:5s} {wpm:5.1f} ك/د · {len(surahs):3d} سورة ≈ {h:4.1f} ساعة صوت · {note}')
# (أ) مجوّد ومعلّم: تسجيلان جديدان (قارئان معروفان، ومرتّلهما في بياناتنا) + سور جديدة لأصوات موجودة. role=style يفعّل تقسيم الأنفاس الطويلة.
STYLE=[('hafs-907','محمود علي البنا','مجوّد',21.1,3.0),('hafs-906','محمد الطبلاوي','مجوّد',18.7,3.0),('hafs-902','أيمن رشدي سويد','معلّم',33.9,3.0),('mq-51','عبدالباسط عبدالصمد','مجوّد',23.8,2.5),
       ('mq-119','محمود خليل الحصري','مجوّد',22.2,2.5),('mq-113','محمد صديق المنشاوي','مجوّد',21.3,2.5),('mq-332','محمود خليل الحصري','معلّم',33.3,2.5),('hafs-904','صابر عبدالحكم (بالقصر)','معلّم',30.0,2.0),('hafs-909','صابر عبدالحكم (بالتوسط)','مجوّد',41.3,2.0)]
for rid,name,style,wpm,hours in STYLE:
    su,_=pick(rid,byr[rid]['surahs'] if rid in byr else ALL,wpm,hours);add(rid,'style',su,name,style,wpm,'سور جديدة')
# (ب) ما كان يُهمَل من سور سبق تجهيزها (أنفاس أطول من 27ث أو فيها موضع وقف غير محسوم): الأجزاء فقط، في ملفات باسم ‎-sub
SUB=[('mq-51','عبدالباسط عبدالصمد','مجوّد','style',23.8),('mq-119','محمود خليل الحصري','مجوّد','style',22.2),('mq-113','محمد صديق المنشاوي','مجوّد','style',21.3),('mq-332','محمود خليل الحصري','معلّم','style',33.3),
     ('hafs-902','أيمن رشدي سويد','معلّم','style',33.9),('hafs-904','صابر عبدالحكم (بالقصر)','معلّم','style',30.0),('hafs-909','صابر عبدالحكم (بالتوسط)','مجوّد','style',41.3),
     ('hafs-901','ماهر علوان','حدر','hadr',110.0),('mq-257','سعد المقرن','حدر','hadr',83.2),('ia-deeban-hadr','أحمد ديبان','حدر','xhadr',190.0)]
for rid,name,style,role,wpm in SUB:
    su=sorted(TRAIN.get(rid,set())-TEST);add(rid,role,su,name,style,wpm,'الأجزاء المهملة سابقاً فقط',cfg={'sub':1,'only_sub':1},sfx='-sub')
# (ج) حدر: سور جديدة للقارئ السريع الذي لم يُستعمل إلا ربعه
su,_=pick('mq-257',byr['mq-257']['surahs'],83.2,4.0);add('mq-257','hadr',su,'سعد المقرن','حدر',83.2,'سور جديدة',cfg={'sub':1})
# (د) مرتل سريع: سور جديدة لأسرع قارئين عندنا + ثلاثة أصوات جديدة
for rid,name,wpm,hours in [('hafs-13','سعود الشريم',74.1,2.0),('hafs-22','عبدالله خياط',72.5,2.0)]:
    su,_=pick(rid,ALL,wpm,hours);add(rid,'fast',su,name,'مرتل سريع',wpm,'سور جديدة')
for mid,hours in [(182,1.5),(240,1.0),(84,1.0)]:
    rid=f'mq-{mid}';name,mname,server,sl=mos[mid];wpm=W[mid]
    if rid not in byr:
        e={'rid':rid,'name':name,'style':'مرتل سريع','src':'mp3quran.net','base':server,'read':mid,'wpm':wpm,'role':'fast','use':'train5','why':WHY_FA,'surahs':sl};refs.append(e);byr[rid]=e
    su,_=pick(rid,sl,wpm,hours);add(rid,'fast',su,name,'مرتل سريع',wpm,'صوت جديد')
# مستبعدان (للتوثيق): مصحف معلّم فيه ترديد بعد كل آية — يدخل في المقطع كلام غير مكتوب، فلا يصلح للتدريب بهذه الطريقة
for mid,why in [(11,'مصحف معلّم فيه ترديد بعد كل آية: جرّبناه (سورتا 87 و89) فدخل أول الترديد في آخر المقاطع بلا كتابة — مستبعد'),(114,'مصحف معلّم بترديد الأطفال (سرعته المقيسة نصف سرعة مرتّله) — مستبعد للسبب نفسه دون تجربة')]:
    rid=f'mq-{mid}';name,mname,server,sl=mos[mid]
    if rid not in byr:
        e={'rid':rid,'name':name,'style':'معلّم','src':'mp3quran.net','base':server,'read':mid,'wpm':W.get(mid),'role':'style','use':'excluded','why':why,'surahs':sl};refs.append(e);byr[rid]=e
json.dump(refs,open(HERE+'/refs.json','w',encoding='utf8'),ensure_ascii=False,indent=1);json.dump(P,open(HERE+'/plan_x5.json','w'),ensure_ascii=False)
print('entries',len(P),'| surah jobs',sum(len(j['surahs']) for j in P),'| ساعات الصوت المعالَج:',{k:round(v,1) for k,v in H.items()},'المجموع',round(sum(H.values()),1))
