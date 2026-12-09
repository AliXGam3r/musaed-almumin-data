import json,pickle,collections
AY=pickle.load(open('ay.pkl','rb'))
H=json.load(open('/home/claude/rw/src/kf/hafs/data/hafsData_v18.json',encoding='utf-8-sig'))
HA=[(int(x['sora']),int(x['aya_no']),x['aya_text'].replace(' ',' ').split()[:-1]) for x in H]
def merge(a):
    o=[]
    for w in a:
        if o and not any((c[0] in '123' or (c[0]=='M' and c[1]!='Χ')) for c in w):o[-1]=o[-1]+w
        else:o.append(w)
    return o
A2=[merge(a) for a in AY]
diff=collections.Counter();ex=[]
for a,h in zip(A2,HA):
    d=len(a)-len(h[2]);
    if h[1]==1:diff['first%d'%d]+=1
    else:
        diff[d]+=1
        if d and len(ex)<10:ex.append((h[0],h[1],len(a),len(h[2])))
print(sorted(diff.items(),key=lambda x:str(x[0])));print(ex)
pickle.dump(A2,open('ay2.pkl','wb'))

for s,a in ((2,2),(2,5),(2,7)):
    i=[k for k,h in enumerate(HA) if h[0]==s and h[1]==a][0]
    print(s,a);print(HA[i][2]);print([''.join(c[1] for c in w if c[0] in '123')+'|'+''.join(c[1] for c in w if c[0] in '45') for w in A2[i]])
