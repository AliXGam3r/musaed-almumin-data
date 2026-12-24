# يجهّز خطة البيانات للتشغيل: الخطة الكاملة (مع نسبة تقليص لقرّاء التدريب غير الحدر) أو خطة صغيرة للتجربة
import sys,json
src,kind,scale,dst=sys.argv[1],sys.argv[2],float(sys.argv[3]),sys.argv[4]
if kind=='tiny':
    P=[{"rid":"hafs-901","surahs":[78],"role":"hadr","set":"valhadr"},{"rid":"hafs-20","surahs":[78],"role":"slow","set":"valslow"},{"rid":"hafs-902","surahs":[78],"role":"style","set":"valstyle"},
       {"rid":"hafs-901","surahs":[79,80,81,82],"role":"hadr","set":"train"},{"rid":"hafs-13","surahs":[79,80],"role":"fast","set":"train"},{"rid":"hafs-2","surahs":[80,81],"role":"slow","set":"train"},{"rid":"hafs-902","surahs":[81,82],"role":"style","set":"train"}]
else:
    P=json.load(open(src))
    for j in P:
        if j.get('set','train')=='train' and j['role']!='hadr' and scale<1:j['surahs']=j['surahs'][:max(1,int(len(j['surahs'])*scale+0.5))]
json.dump(P,open(dst,'w'));print('jobs',sum(len(j['surahs']) for j in P))
