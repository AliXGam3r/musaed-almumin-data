# خطة تجهيز المراجع الإضافية (refs.json): لكل قارئ تدريب مجموعة سور بمقدار ساعات محدد، بلا سور الاختبار (18، 36، 67، 78)
#   python mkplan_refs.py <use: train|train2|test> <hours> <out.json>
import sys,json,random,os
HERE=os.path.dirname(os.path.abspath(__file__));use,hours,out=sys.argv[1],float(sys.argv[2]),sys.argv[3]
PH=json.load(open(HERE+'/phon.json',encoding='utf8'));NW={}
for k,v in PH.items():
    s=int(k.split(':')[0]);NW[s]=NW.get(s,0)+len(v.split('|'))
TEST={18,36,67,78};P=[]
for r in json.load(open(HERE+'/refs.json',encoding='utf8')):
    if r['use']!=use:continue
    av=[s for s in r['surahs'] if s not in TEST]
    if use=='test':
        P.append({'rid':r['rid'],'role':r['role'],'set':{'hadr':'valhadr2','xhadr':'valhadr2','fast':'valfast','slow':'valslow','style':'valstyle'}[r['role']],'surahs':[s for s in (67,78,36) if s in r['surahs']]});continue
    if r['role']=='xhadr':
        P.append({'rid':r['rid'],'role':r['role'],'set':'train','surahs':av});P.append({'rid':r['rid'],'role':r['role'],'set':'valhadr2','surahs':[67,78,36]});continue
    budget=r['wpm']*60*hours;rng=random.Random(r['rid']);rng.shuffle(av);pick=[];tot=0
    for s in av:
        if NW[s]>0.4*budget:continue
        if tot+NW[s]>budget*1.1:continue
        pick.append(s);tot+=NW[s]
        if tot>=budget*0.95:break
    P.append({'rid':r['rid'],'role':r['role'],'set':'train','surahs':sorted(pick)})
json.dump(P,open(out,'w'));print('entries',len(P),'surah jobs',sum(len(j['surahs']) for j in P))
for j in P:print(' ',j['rid'],j['role'],j['set'],len(j['surahs']),'سورة')
