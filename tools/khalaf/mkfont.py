# خط خلف = خط حفص (مجمع الملك فهد) + علامة الإمالة U+065C نقطة مطموسة تحت الحرف (بدل الشكل الكبير غير المركّب)
import sys,copy
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
src,dst=sys.argv[1],sys.argv[2]
f=TTFont(src);gs=f.getGlyphSet();SRC='uni06EA';NEW='uni065C'
rec=DecomposingRecordingPen(gs);gs[SRC].draw(rec)
# keep only the outer (largest) contour -> filled
conts=[];cur=[]
for op,args in rec.value:
    cur.append((op,args))
    if op in('closePath','endPath'):conts.append(cur);cur=[]
def area(c):
    xs=[p[0] for op,a in c for p in a];ys=[p[1] for op,a in c for p in a];return (max(xs)-min(xs))*(max(ys)-min(ys))
print('contours',len(conts),[round(area(c)) for c in conts])
outer=max(conts,key=area)
pen=TTGlyphPen(None)
for op,args in outer:getattr(pen,op)(*args)
f['glyf'][NEW]=pen.glyph();f['hmtx'][NEW]=f['hmtx'][SRC]
f['GDEF'].table.GlyphClassDef.classDefs[NEW]=3
gid=f.getGlyphID
n=0
for lk in f['GPOS'].table.LookupList.Lookup:
    for st in lk.SubTable:
        st=getattr(st,'ExtSubTable',st)
        for cov,arr in (('MarkCoverage','MarkArray'),('Mark1Coverage','Mark1Array')):
            c=getattr(st,cov,None)
            if c is None or SRC not in c.glyphs or NEW in c.glyphs:continue
            A=getattr(st,arr);r=copy.deepcopy(A.MarkRecord[c.glyphs.index(SRC)])
            pos=sum(1 for g in c.glyphs if gid(g)<gid(NEW))
            c.glyphs.insert(pos,NEW);A.MarkRecord.insert(pos,r);A.MarkCount=len(A.MarkRecord);n+=1
        # mark-to-mark: NEW as base mark (Mark2) like SRC
        c2=getattr(st,'Mark2Coverage',None)
        if c2 is not None and SRC in c2.glyphs and NEW not in c2.glyphs:
            A=st.Mark2Array;r=copy.deepcopy(A.Mark2Record[c2.glyphs.index(SRC)])
            pos=sum(1 for g in c2.glyphs if gid(g)<gid(NEW))
            c2.glyphs.insert(pos,NEW);A.Mark2Record.insert(pos,r);A.Mark2Count=len(A.Mark2Record);n+=1
print('gpos subtables patched',n)
f.flavor='woff2';f.save(dst)
