# خطة x5: موازنة الأساليب — مجوّد ومعلّم (بطيء) وسريع من أصوات جديدة، وساعات إضافية لأصوات مجوّدة/معلّمة موجودة.
#   python3 mkplan_x5.py <mp3q_reciters.json> <hafs_reads_wpm.json> <used.json>     → يحدّث refs.json ويكتب plan_x5.json
#   used.json: {rid: [سور موجودة في البيانات]} (من فهارس d/train/data/<tag>/index.json) حتى لا تتكرر سورة لقارئ.
import sys,json,random,os
HERE=os.path.dirname(os.path.abspath(__file__))
MQ=json.load(open(sys.argv[1],encoding='utf8'))['reciters'];W={w['id']:w.get('wpm') for w in json.load(open(sys.argv[2],encoding='utf8'))};USED={k:set(v) for k,v in json.load(open(sys.argv[3])).items()}
mos={}
for r in MQ:
    for m in r['moshaf']:mos[m['id']]=(r['name'],m['name'],m['server'],[int(x) for x in m['surah_list'].split(',') if x])
PH=json.load(open(HERE+'/phon.json',encoding='utf8'));NW={}
for k,v in PH.items():
    s=int(k.split(':')[0]);NW[s]=NW.get(s,0)+len(v.split('|'))
TEST={18,36,67,78}
WHY_ST='تلاوة مجوّدة لقارئ مشهور معتمد — لتنويع أساليب التدريب (المجوّد) في السماع؛ كل مقطع يُتحقق من مطابقته للنص آلياً'
WHY_TC='مصحف معلّم (قراءة متأنّية للتعليم) — لتنويع أساليب التدريب (البطيء)؛ كل مقطع يُتحقق من مطابقته للنص آلياً'
WHY_FA='من أسرع المصاحف المرتّلة الكاملة برواية حفص على mp3quran — لتنويع أساليب التدريب (السريع)؛ كل مقطع يُتحقق من مطابقته للنص آلياً'
# (معرّف المصحف، الدور، الأسلوب، الساعات، سرعة تقديرية إن لم تُقَس، السبب)
NEW=[(122,'style','مجوّد',2.0,21,WHY_ST+' (محمود علي البنا: من كبار قرّاء مصر)'),(10912,'style','مجوّد',2.0,19,WHY_ST+' (محمد محمود الطبلاوي: نقيب قرّاء مصر سابقاً)'),(133,'style','مجوّد',2.0,25,WHY_ST+' (ماهر المعيقلي: إمام المسجد الحرام)'),
     (11,'slow','معلّم',2.0,19,WHY_TC+' (الحسيني العزازي)'),(103,'slow','معلّم',1.5,30,WHY_TC+' (ماهر المعيقلي: إمام المسجد الحرام)'),
     (31,'fast','مرتل سريع',1.5,74,WHY_FA+' (سعود الشريم: إمام المسجد الحرام سابقاً)'),(61,'fast','مرتل سريع',1.5,72,WHY_FA+' (عبدالله خياط: إمام المسجد الحرام سابقاً)'),(182,'fast','مرتل سريع',1.0,68,WHY_FA),(240,'fast','مرتل',1.0,63,WHY_FA),(84,'fast','مرتل',1.0,63,WHY_FA),(43,'fast','مرتل',1.0,61,WHY_FA+' (صلاح البدير: إمام المسجد النبوي)')]
MORE=[('mq-51',1.5),('mq-119',1.5),('mq-113',1.5),('mq-332',1.5)]      # عبدالباسط/الحصري/المنشاوي المجوّد، الحصري المعلّم: سور إضافية
refs=json.load(open(HERE+'/refs.json',encoding='utf8'));byr={r['rid']:r for r in refs};P=[]
def pick(rid,avail,wpm,hours):
    av=[s for s in avail if s not in TEST and s not in USED.get(rid,set())];budget=wpm*60*hours;rng=random.Random(rid+':x5');rng.shuffle(av);out=[];tot=0
    for s in av:
        if NW[s]>0.45*budget or tot+NW[s]>budget*1.1:continue
        out.append(s);tot+=NW[s]
        if tot>=budget*0.95:break
    return sorted(out),tot
for mid,role,style,hours,wdef,why in NEW:
    rid=f'mq-{mid}';name,mname,server,sl=mos[mid];wpm=W.get(mid) or wdef
    if rid not in byr:
        e={'rid':rid,'name':name,'style':style,'src':'mp3quran.net','base':server,'read':mid,'wpm':wpm,'role':role,'use':'train5','why':why,'surahs':sl};refs.append(e);byr[rid]=e
    su,tot=pick(rid,sl,wpm,hours);P.append({'rid':rid,'role':role,'set':'train','surahs':su});print(f'  {rid:9s} {name[:20]:20s} {style:10s} {role:5s} {wpm:5.1f} ك/د · {len(su):3d} سورة ≈ {tot/wpm/60:.1f} ساعة')
for rid,hours in MORE:
    r=byr[rid];su,tot=pick(rid,r['surahs'],r['wpm'],hours);P.append({'rid':rid,'role':r['role'],'set':'train','surahs':su});print(f'  {rid:9s} {r["name"][:20]:20s} {r["style"]:10s} {r["role"]:5s} {r["wpm"]:5.1f} ك/د · {len(su):3d} سورة ≈ {tot/r["wpm"]/60:.1f} ساعة (إضافية)')
json.dump(refs,open(HERE+'/refs.json','w',encoding='utf8'),ensure_ascii=False,indent=1);json.dump(P,open(HERE+'/plan_x5.json','w'))
print('entries',len(P),'surah jobs',sum(len(j['surahs']) for j in P))
