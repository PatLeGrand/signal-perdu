"""Station Sylve. Blender 5.2, centimetres. Run with blender -b -P Art/Radio/radio.py."""
import bpy, os, random, math
from math import sin,cos,pi,hypot,sqrt
from mathutils import Vector
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
root=os.path.dirname(os.path.abspath(__file__))
# Local Blender 5.2 bundles OCIO 2.5 data with an OCIO 2.4 runtime.
# Retry in background with the same transforms and an older profile header.
if bpy.context.scene.view_settings.view_transform=='Standard' and not os.getenv('RADIO_OCIO_RETRY'):
    from pathlib import Path
    import tempfile, subprocess
    data=Path(bpy.utils.system_resource('DATAFILES'))/'colormanagement'
    if (data/'config.ocio').exists() and 'ocio_profile_version: 2.5' in (data/'config.ocio').read_text():
        with tempfile.TemporaryDirectory() as work:
            cfg=Path(work)/'config.ocio'
            paths=':'.join(str(data/k) for k in ('icc','luts','filmic'))
            cfg.write_text((data/'config.ocio').read_text().replace('ocio_profile_version: 2.5','ocio_profile_version: 2.4').replace('icc:luts:filmic',paths))
            subprocess.run([bpy.app.binary_path,'-b','--factory-startup','-t','3','--python-exit-code','1','-P',os.path.abspath(__file__)],check=True,env=dict(os.environ,OCIO=str(cfg),RADIO_OCIO_RETRY='1',ALSOFT_DRIVERS='null'))
        raise SystemExit(0)
os.chdir(root)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=.01
sc.render.threads_mode='FIXED'
sc.render.threads=3
V=[]; F=[]; U=[]; tiles=[]
# pigment, roughness, metallic
pal={'case':('717961',154,26),'lip':('899077',151,24),'panel':('414f48',165,17),'dark':('232b29',166,14),'rubber':('1c2020',190,0),'hole':('090d0e',215,0),'knob':('303536',134,8),'steel':('aba99c',103,232),'rim':('6e7168',123,206),'brass':('ad8652',115,194),'red':('ac3821',102,12),'amber':('ee922c',79,4),'green':('57b88a',75,6),'paper':('e3d6aa',139,0),'ivory':('e4dec2',130,12),'wire':('222425',119,0)}
def tile(w,h,c,art='',q=1):
    tiles.append((w,h,c,art,q))
    return len(tiles)-1
def face(ids,t,uv,s=False):
    F.append(ids); U.append((t,uv,s))
def strip(a,b,t,u,y,z,s):
    n=len(a)
    for i in range(n):
        j=(i+1)%n
        face((a[i],a[j],b[j],b[i]),t,[(u[i],y),(u[i+1],y),(u[i+1],z),(u[i],z)],s)
def basis(x,d,z,axis):
    return [(x,-d,z),(x,z,d),(d,x,z),(-d,-x,z),(-x,d,z)][axis]
# local plane x,y and depth along outward normal. Ordered profiles include bevels.
def solid(x,z,d,rings,c,art='',axis=0,q=1,s=True,loop=False,angle=0):
    loops=[]; dist=[0]; paths=[]
    for dep,pts in rings:
        ids=[]
        for a,b in pts:
            ids.append(len(V)); V.append(basis(x+a*cos(angle)-b*sin(angle),d+dep,z+b*cos(angle)+a*sin(angle),axis))
        if loops:dist.append(dist[-1]+(Vector(V[ids[0]])-Vector(V[loops[-1][0]])).length)
        loops.append(ids)
        paths.append([hypot(a-e,b-f) for (a,b),(e,f) in zip(pts,pts[1:]+pts[:1])])
    if loop:
        dist.append(dist[-1]+(Vector(V[loops[-1][0]])-Vector(V[loops[0][0]])).length);loops.append(loops[0])
    path=max(paths,key=sum); length=sum(path)
    u=[0]
    for v in path:u.append(u[-1]+v/length)
    t=tile(length,dist[-1],c,'edge' if c in ('case','panel','lip','dark') else '',.63)
    for i in range(len(loops)-1):strip(loops[i],loops[i+1],t,u,1-dist[i]/dist[-1],1-dist[i+1]/dist[-1],s)
    if not loop:
        for i in [0,-1]:
            pts=rings[i][1]; w=2*max(a for a,b in pts);h=2*max(b for a,b in pts)
            uv=[(.5+a/w,.5-b/h) for a,b in pts]
            t=tile(w,h,c,art if i else '',q if i else .35)
            face(loops[i] if i else loops[i][::-1],t,uv if i else uv[::-1])
def rect(w,h,r,n=3):
    r=min(r,w*.499,h*.499)
    return [(a*(w/2-r)+r*cos((j+i/n)*pi/2),b*(h/2-r)+r*sin((j+i/n)*pi/2)) for j,(a,b) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]) for i in range(n+1)]
def box(x,z,d,w,h,l,c,r=.12,b=.045,art='',axis=0,q=1,angle=0,n=3):
    b=min(l*.45,b,r*.93)
    profile=[(-l,b),(-l+b,0),(-b,0),(0,b)] if b else [(-l,0),(0,0)]
    solid(x,z,d,[(y,rect(w-2*k,h-2*k,r-k,n)) for y,k in profile],c,art,axis,q,angle=angle)
def frame(x,z,d,w,h,l,r,k,c,axis=0):
    b=min(.12,l*.28,k*.28)
    solid(x,z,d,[(y,rect(w-2*t,h-2*t,r-t if r>t else .06,5)) for y,t in [(-l,0),(-b,0),(0,b),(0,k-b),(-b,k),(-l,k)]],c,axis=axis,loop=True)
def disk(x,z,d,r,l,c,art='',axis=0,n=24,b=.04,bore=0,flute=0,q=1):
    b=min(b,l*.44,(r-bore)*.4)
    p=[(-l,r),(-b,r),(0,r-b)]
    if bore:p.extend([(0,bore+b),(-b,bore),(-l,bore)])
    def circ(rad):
        return [((rad-(flute if i%2 and rad>r*.72 else 0))*cos(2*pi*i/n),(rad-(flute if i%2 and rad>r*.72 else 0))*sin(2*pi*i/n)) for i in range(n)]
    solid(x,z,d,[(y,circ(t)) for y,t in p],c,art,axis,q,n>8 and not flute,bool(bore))
def tube(points,r,c,n=10):
    ps=list(map(Vector,points)); ds=[0];loops=[]
    for i,p in enumerate(ps):
        t=(ps[min(i+1,len(ps)-1)]-ps[max(0,i-1)]).normalized()
        if not i:a=t.orthogonal().normalized()
        else:ds.append(ds[-1]+(p-ps[i-1]).length)
        b=t.cross(a).normalized();a=b.cross(t)
        loops.append(list(range(len(V),len(V)+n)))
        for j in range(n):V.append(tuple(p+r*(a*cos(2*pi*j/n)+b*sin(2*pi*j/n))))
    ti=tile(ds[-1],2*pi*r,c,'',.6)
    for i in range(len(ps)-1):
        for j in range(n):
            k=(j+1)%n
            face((loops[i][j],loops[i][k],loops[i+1][k],loops[i+1][j]),ti,[(ds[i]/ds[-1],j/n),(ds[i]/ds[-1],(j+1)/n),(ds[i+1]/ds[-1],(j+1)/n),(ds[i+1]/ds[-1],j/n)],True)
def screw(x,z,d,axis=0,r=.36):
    disk(x,z,d+.05,r*1.24,.09,'dark',axis=axis,n=12)
    disk(x,z,d+.16,r,.14,'steel','cross',axis,n=12,q=2)
# Chassis, isolation feet, ventilation covers
for x in [-16,16]:
    for y in [-11,11]:
        disk(x,y,1.7,2,1.7,'rubber',axis=1)
        disk(x,y,1.85,2.14,.45,'rim',axis=1)
box(0,28,15,43,52.6,31,'case',1.45,.48,n=6)
box(0,28,15.35,42.6,52,.55,'rubber',1,.13)
box(0,28,16,43.3,52.6,1,'lip',1.32,.19,'rim',q=1.05)
for side in (2,3):
    box(0,30,21.62,26,41,.2,'dark',.6,.06,axis=side)
    box(0,30,21.8,25.7,40.7,.24,'case',.53,.08,'side',side,1.15)
    for y in [-11.6,11.6]:
        for z in [11,30,49]:screw(y,z,21.8,side)
    for z in (16,18,20,40,42,44,46):
        box(0,z,21.86,17,.94,.12,'hole',.46,.03,axis=side)
        box(0,z+.31,22.11,17.25,.65,.44,'lip',.31,.15,axis=side)
box(0,0,54.42,39,27,.25,'case',.6,.11,'top',1)
for x in [-18,18]:
    for y in [-12,12]:screw(x,y,54.42,1)
# CRT surround and perfectly flat display
box(0,42,16.29,36,21,.38,'panel',.7,.12,'upper',q=1.65)
frame(0,42,17.29,32.7,18.7,1.08,.85,1.13,'dark')
frame(0,42,16.86,30.53,16.53,.6,.29,.265,'rim')
i=len(V);V.extend([(-15,-16.56,34),(15,-16.56,34),(15,-16.56,50),(-15,-16.56,50)])
face([i,i+1,i+2,i+3],-1,[(0,1),(1,1),(1,0),(0,0)])
for x in [-17.1,17.1]:
    for z in [32.55,51.45]:screw(x,z,16.29)
for x in [-19.62,19.62]:
    for z in [4,29,52]:screw(x,z,16,r=.42)
    for z in [33,48]:
        disk(x,z,16.56,1.02,.65,'rim')
    tube([(x,-16,33),(x,-19,33)]+[(x,-19-1.4*sin(i*pi/12),34.4-1.4*cos(i*pi/12)) for i in range(1,7)]+[(x,-19-1.4*cos(i*pi/12),46.6+1.4*sin(i*pi/12)) for i in range(7)]+[(x,-16,48)],.57,'dark',16)
# instrument bay
box(0,21.82,16.36,36,18.42,.47,'panel',.52,.1,'controls',q=2.65)
for x in [-17,17]:
    for z in [13.5,30.1]:screw(x,z,16.36)
box(-10.65,25,17,11.62,7.15,.7,'knob',.59,.15)
box(-10.65,25,17.06,10.5,6,.1,'paper',.34,.04,'meter',q=4)
frame(-10.65,25,17.34,11.2,6.7,.4,.5,.42,'rim')
def hand(x,z,d,theta,l,w,c):
    box(x+sin(theta)*l/2,z+cos(theta)*l/2,d,w,l,.072,c,w*.4,.015,angle=-theta,n=1)
hand(-10.65,22.69,17.12,-.43,4.03,.095,'red')
disk(-10.65,22.69,17.24,.42,.17,'dark')
for x,z,r,a in [(2.2,23.05,4.52,.46),(12.45,25.7,2.44,-.7),(12.45,17.45,2.44,1.12)]:
    disk(x,z,16.67,r+.18,.35,'hole',n=60)
    disk(x,z,16.94,r,.31,'rim',n=60)
    disk(x,z,19.37,r*.92,2.49,'knob',n=96 if r>3 else 64,flute=.13,b=.17)
    disk(x,z,19.52,r*.79,.25,'dark',n=48,b=.1)
    disk(x,z,19.6,r*.65,.12,'knob','dial',n=48,b=.05,q=1.5)
    hand(x+sin(a)*r*.51,z+cos(a)*r*.51,19.66,a,r*.32,.18,'ivory')
    if r>3:
        disk(x-1.6,z-1.52,19.7,.85,.13,'hole',n=32)
        disk(x-1.6,z-1.52,19.88,.88,.25,'rim',bore=.7)
        disk(x-1.6,z-1.52,20.55,.57,.92,'rubber')
for j,x in enumerate([-14.6,-10.7,-6.8]):
    disk(x,17,16.73,1,.39,'rim',n=6)
    disk(x,17,16.95,.68,.3,'steel',bore=.42)
    disk(x,17,16.86,.43,.32,'hole')
    k=1 if j!=1 else -1
    tube([(x,-16.78,17),(x,-18.52,17+k*.98)],.23,'steel',12)
    tube([(x,-18.27,17+k*.84),(x,-19.24,17+k*1.38)],.38,'red' if not j else 'ivory',12)
    disk(x,17+k*1.38,19.33,.355,.2,'red' if not j else 'ivory',n=12)
for x,c in [(-1,'green'),(2.1,'red'),(5.2,'amber')]:
    disk(x,14.7,16.71,.64,.4,'rim')
    disk(x,14.7,16.96,.47,.32,c,b=.14)
# Lower deck
box(0,7.72,16.31,36,8.96,.37,'case',.52,.11,'lower',q=2.35)
box(10.3,7.7,16.51,13.4,7.7,.3,'hole',.55,.1,'mesh',q=2)
frame(10.3,7.7,16.83,13.7,7.96,.58,.6,.38,'dark')
for j in range(9):box(10.3,4.64+j*.765,16.92,12.95,.34,.52,'panel',.16,.075,n=2)
for x in [-5.8,.2]:
    disk(x,7.48,16.61,1.35,.38,'dark')
    disk(x,7.48,16.99,1.09,.43,'steel',n=6,bore=.66)
    disk(x,7.48,17.12,.71,.59,'brass',bore=.47)
    disk(x,7.48,16.65,.48,.4,'hole')
disk(-5.8,7.48,19.26,.92,2.25,'rubber',flute=.09,n=40)
disk(-5.8,7.48,19.65,.66,.51,'rim')
# Hook and palm microphone
mic_start=len(V)
box(-12.9,12.1,18.35,6.8,4.8,2.2,'rim',.6,.17)
box(-12.9,10.6,20.82,8.5,1,3.2,'dark',.48,.15)
for x in [-16.77,-9.03]:box(x,11.23,21.1,.8,2.18,2.45,'rim',.38,.16)
box(-12.9,12.52,22.13,6.85,14.42,3.95,'rubber',1.55,.65,n=6)
box(-12.9,12.62,22.46,6.31,13.49,1.03,'knob',1.26,.34,'mic',q=2.5,n=6)
box(-12.9,15.66,22.52,5.39,5.67,.2,'hole',1,.08,'mesh',q=2)
for j in range(7):box(-12.9,13.4+j*.747,22.83,5.46-.55*max(0,abs(j-3)-2),.43,.45,'knob',.21,.11)
box(-16.38,13.94,21.18,.87,4.61,1.78,'red',.42,.21)
# Keep the rocker bank accessible above the handset.
for j in range(mic_start,len(V)):
    x,y,z=V[j];V[j]=(x,y,5.31+(z-5.31)*.695)
for j in range(5):disk(-12.9,-20.48,5.71-j*.39,.68-j*.058,.47,'rubber',axis=1,n=16)
# hanging spiral, axis curved into a U
pts=[(-12.9,-20.48,4.02),(-12.9,-20.48,3.27)]
for i in range(321):
    a=pi*i/320;t=2*pi*20*i/320; r=.73*min(1,i/9,(320-i)/9)
    pts.append((-9.35-(3.55+r*cos(t))*cos(a),-20.48+r*sin(t),3.1-(2.12+r*cos(t))*sin(a)))
pts.extend([(-5.8,-20.48,4.6),(-5.8,-20.48,6.7),(-5.8,-20.34,7.24),(-5.8,-19.52,7.48)])
tube(pts,.173,'wire',8)
# Back, empty SO-239 socket
box(0,28,16.28,40,49,.45,'panel',.83,.11,'rear',4,1.4)
for x in [-18.7,18.7]:
    for z in [5,28,51]:screw(x,z,16.28,4)
box(-10,41,16.62,7,7,.47,'rim',.42,.1,axis=4)
for x in [-12.63,-7.37]:
    for z in [38.37,43.63]:screw(x,z,16.62,4)
disk(-10,41,17.11,2.36,.56,'steel',axis=4,n=6,bore=1.47)
disk(-10,41,19.63,1.72,2.96,'brass',axis=4,bore=1.34)
for j in range(6):disk(-10,41,17.66+j*.32,1.85,.16,'steel',axis=4,bore=1.68)
disk(-10,41,18.64,1.36,2,'ivory',axis=4,bore=.46)
disk(-10,41,18.69,.49,2,'brass',axis=4,bore=.31)
disk(-10,41,17.25,.32,1,'hole',axis=4)
for j in range(11):box(7,24+j*1.72,16.4,18,.78,.19,'hole',.37,.05,axis=4)
for x,c in [(-12,'red'),(-6,'rubber')]:
    disk(x,12,17,1.67,.84,'dark',axis=4)
    disk(x,12,18.6,1.24,1.7,c,axis=4,n=32,flute=.12,bore=.4)
# Each cap and developed strip occupies its own padded atlas rectangle.
S=2048; pad=4
def pack(scale):
    sizes=[(max(6,round(w*scale*q)),max(6,round(h*scale*q))) for w,h,c,a,q in tiles]
    sizes=[(h,w,True) if w>h else (w,h,False) for w,h in sizes]
    # Long edges horizontal for shelves
    sizes=[(h,w,not rot) for w,h,rot in sizes]
    shelves=[]; places={}; end=0
    for i in sorted(range(len(sizes)),key=lambda i:sizes[i][1],reverse=True):
        w,h,rot=sizes[i]; W=w+2*pad;H=h+2*pad
        if W>S:return
        for row in shelves:
            if row[0]+W<=S:break
        else:
            row=[0,end];shelves.append(row);end+=H
            if end>S:return
        places[i]=(row[0]+pad,row[1]+pad,w,h,rot);row[0]+=W
    return places
for step in range(200,10,-1):
    places=pack(step/10)
    if places:break
print('Density',step/10,'tiles',len(tiles),'triangles',sum(len(f)-2 for f in F),flush=True)
random.seed(32);rng=np.random.default_rng(13)
maps=[Image.new('RGB',(S,S),col) for col in ['#242727','#8080ff','#ff9900']]
cream='#e9e4c9';yellow='#efb053';ink='#262b26'
def paint(i):
    w,h,c,art,q=tiles[i];X,Y,W,H,rot=places[i]
    if rot:W,H=H,W
    hexcol,rough,metal=pal[c]
    im=Image.new('RGB',(W,H),'#'+hexcol);draw=ImageDraw.Draw(im)
    sx=W/w;sy=H/h
    def pt(x,z):return (round(W/2+x*sx),round(H/2-z*sy))
    def line(a,b,col=cream,t=.06):draw.line([pt(*a),pt(*b)],col,max(1,round(t*sx)))
    def label(x,z,size,msg,col=cream):
        font=ImageFont.truetype('/usr/share/fonts/google-noto/NotoSans-CondensedBold.ttf',max(5,round(size*sy*1.32)))
        draw.text(pt(x,z),msg,font=font,anchor='mm',fill=col)
    def plate(x,z,a,b,col):draw.rectangle([pt(x-a/2,z+b/2),pt(x+a/2,z-b/2)],col)
    def arc(x,z,r,a):return (x+r*sin(a),z+r*cos(a))
    def scale(x,z,r,st,en,count,m,vals,col=cream):
        for j in range(count+1):
            a=math.radians(st+(en-st)*j/count)
            line(arc(x,z,r,a),arc(x,z,r+(.46 if j%m==0 else .21),a),col,.095 if j%m==0 else .045)
            if j%m==0 and vals:label(*arc(x,z,r+.89,a),.43,str(vals[j//m]),col)
    if art=='controls':
        scale(2.2,1.23,4.97,-133,133,50,5,range(11))
        label(2.2,7.83,.72,'FRÉQUENCE',yellow)
        label(2.2,-3.89,.48,'kHz   /   MHz')
        scale(12.45,3.88,2.79,-118,118,4,1,['CW','AM','FM','USB','LSB'])
        label(12.45,.94,.62,'MODE',yellow)
        scale(12.45,-4.37,2.78,-124,124,20,5,['0','2','5','8','10'])
        label(12.45,-7.67,.63,'GAIN',yellow)
        line((8.19,-8.3),(8.19,8.4),'#95a28d')
        line((-4,-8.3),(-4,8.4),'#95a28d')
        for x,t in [(-14.6,'ALIM.'),(-10.7,'FILTRE'),(-6.8,'ÉCOUTE')]:
            label(x,-2.73,.52,t);label(x,-7.31,.44,'ARRÊT') if x>-9 else None
        for x,t in [(-1,'RX'),(2.1,'TX'),(5.2,'VEILLE')]:label(x,-5.86,.46,t)
        label(-10.65,7.71,.57,'NIVEAU   •   SIGNAL')
    elif art=='upper':
        label(-10.5,9.79,.64,'SYLVE    /    ÉMETTEUR-RÉCEPTEUR')
        label(12.6,9.79,.64,'SR–83     HF / VHF',yellow)
        label(0,-9.84,.56,'R E L A I S    0 3      —      S T A T I O N    S Y L V E')
    elif art=='meter':
        scale(0,-4.8,5.76,-46,46,40,5,['1','3','5','7','9','+10','+20','+30','+40'],ink)
        for j in range(92):
            a=math.radians(j-46)
            line(arc(0,-4.8,5.67,a),arc(0,-4.8,5.67,a+pi/180),'#a52c17' if j>46 else ink,.16)
        scale(0,-4.8,4.63,-46,46,20,5,None,ink)
        label(0,-1.13,.65,'S     /     dB',ink);label(3.44,-2.06,.41,'VU – 83',ink)
    elif art=='lower':
        label(-5.8,2.32,.64,'MICRO');label(.2,2.32,.64,'CASQUE')
        label(.2,-2.57,.42,'600 Ω')
    elif art=='mic':
        plate(0,-2.14,4.94,1.67,ink);label(0,-2.09,.8,'SYLVE',yellow)
        label(0,-3.78,.44,'M H  –  0 3')
    elif art=='rear':
        label(-10,18.62,.87,'ANTENNE    50 Ω',yellow);label(-9,-12,.9,'+    13,8 V    –')
        plate(8,-14,15,7,ink)
        label(8,-12,.91,'STATION  SYLVE');label(8,-14,.67,'SR–83   /   HF • VHF');label(8,-16,.58,'N°  03 – 891147    CANADA')
    elif art=='side':
        plate(0,0,12.2,5.47,ink);plate(0,1.61,11.74,1.73,yellow)
        label(0,1.67,.95,'RELAIS   03',ink);label(0,-.33,.86,'STATION  SYLVE')
        label(0,-1.71,.49,'HF / VHF     •     SR–83')
    elif art=='mesh':
        for y in range(0,H,5):
            for x in range(y%2*2,W,5):draw.ellipse((x,y,x+2,y+2),'#4d534d')
    elif art=='cross':
        a=random.random()*pi
        for b in [a,a+pi/2]:line(arc(0,0,w*.37,b),arc(0,0,-w*.37,b),ink,w*.15)
    elif art=='dial':
        for j in range(2,W//2,3):draw.ellipse((j,j,W-j,H-j),outline='#424645')
    # layered patina: rubbed edges, oxide, dust and directional scratches
    noise=rng.standard_normal((H,W),dtype=np.float32)
    def cloud(k):
        a=rng.integers(0,256,(max(2,H//k),max(2,W//k)),dtype=np.uint8)
        return (np.asarray(Image.fromarray(a).resize((W,H),Image.Resampling.BICUBIC),dtype='f')-128)/64
    low=cloud(23); med=cloud(5)
    rgb=np.array(im,dtype='f'); height=noise*.10+med*.06
    ao=np.full((H,W),253,dtype='f')
    mt=np.full((H,W),metal,dtype='f')
    rr=rough+noise*5+med*6+low*9
    paintmetal=c in ('case','lip','panel','dark')
    if paintmetal and min(W,H)>5:
        v,u=np.ogrid[:H,:W]
        edge=np.minimum(np.minimum(u,W-1-u),np.minimum(v,H-1-v))
        wear=(low*.68+med*.8+noise*.49-edge*.44)
        chip=wear>1.19
        rgb[wear>.87]=[88,71,51];rgb[chip]=[155,149,128]
        mt[chip]=202;rr[chip]=123;height[chip]-=.85
        ao-=np.maximum(0,1-edge/6)*21
        mask=Image.new('L',(W,H));pen=ImageDraw.Draw(mask)
        for j in range(W*H//2100):
            x=random.randrange(W);y=random.randrange(H);a=random.random()*6.28;l=random.uniform(3,30)
            pen.line((x,y,x+l*cos(a),y+l*sin(a)),random.randrange(24,145))
        scratches=np.asarray(mask,dtype='f')/255
        rgb+=scratches[:,:,None]*88;height-=scratches
        rgb+=(noise*4+med*3.5+low*5)[:,:,None]
    else:rgb+=(noise*2+low*2)[:,:,None]
    if art in ('controls','lower','upper','rear','side','mic','meter','cross'):
        height-=np.asarray(im.convert('L'),dtype='f')/245
    if art=='controls':
        v,u=np.ogrid[:H,:W]
        for x,y,r in [(2.2,1.23,4.7),(12.45,3.88,2.62),(12.45,-4.37,2.62),(-14.6,-4.82,1),(-10.7,-4.82,1),(-6.8,-4.82,1)]:
            ao-=np.clip(1-(np.hypot((u-W/2)/sx-x,(H/2-v)/sy-y)-r)/.53,0,1)*92
    gy,gx=np.gradient(height)
    # UV +V points up the source image. DirectX stores the inverted green.
    nx=-gx;ny=-gy
    if rot:nx,ny=-ny,nx
    nz=127/np.sqrt(1+nx*nx+ny*ny)
    for dst,arr in zip(maps,[rgb,np.stack([128+nx*nz,128+ny*nz,128+nz],2),np.stack([ao,rr,mt],2)]):
        arr=np.clip(arr,0,255).astype('uint8')
        if rot:arr=np.rot90(arr,-1)
        dst.paste(Image.fromarray(np.pad(arr,((pad,pad),(pad,pad),(0,0)),mode='edge')),(X-pad,Y-pad))
for i in range(len(tiles)):paint(i)
for im,suffix in zip(maps,['D','N','ORM']):im.save('T_Radio_'+suffix+'.png',compress_level=3)
del maps
me=bpy.data.meshes.new('SM_Radio');me.from_pydata(V,[],F);me.update()
obj=bpy.data.objects.new('SM_Radio',me);sc.collection.objects.link(obj)
uv=me.uv_layers.new(name='UVMap')
def mat(name,col,rough):
    m=bpy.data.materials.new(name);me.materials.append(m);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*col,1);p.inputs['Roughness'].default_value=rough
    return m,p
m,p=mat('Corps',(.2,.25,.2),.5);glass,g=mat('Ecran',(.006,.019,.014),.235)
g.inputs['Metallic'].default_value=.19
for poly,(t,coords,s) in zip(me.polygons,U):
    poly.use_smooth=s
    if t<0:poly.material_index=1
    for j,(a,b) in zip(poly.loop_indices,coords):
        if t>=0:
            x,y,w,h,rot=places[t]
            if rot:a,b=1-b,a
            a,b=(x+a*w)/S,(y+b*h)/S
        uv.data[j].uv=(a,1-b)
me.calc_loop_triangles();assert len(me.loop_triangles)<=40000
print('Mesh',len(me.loop_triangles),obj.dimensions[:],flush=True)
nodes=m.node_tree.nodes
def node(kind,x,y):
    n=nodes.new('ShaderNode'+kind);n.location=(x,y);return n
def link(a,out,b,inp):m.node_tree.links.new(a.outputs[out],b.inputs[inp])
def tex(s,y):
    t=node('TexImage',-1030,y)
    t.image=bpy.data.images.load(os.path.join(root,'T_Radio_'+s+'.png'))
    if s!='D':t.image.colorspace_settings.name='Non-Color'
    return t
link(tex('D',490),0,p,'Base Color')
sep=node('SeparateColor',-660,30);link(tex('ORM',90),0,sep,0)
link(sep,1,p,'Roughness');link(sep,2,p,'Metallic')
sep=node('SeparateColor',-700,-360);link(tex('N',-340),0,sep,0)
sub=node('Math',-510,-530);sub.operation='SUBTRACT';sub.inputs[0].default_value=1;link(sep,1,sub,1)
mix=node('CombineColor',-310,-370);link(sep,0,mix,0);link(sub,0,mix,1);link(sep,2,mix,2)
nm=node('NormalMap',-110,-340);link(mix,0,nm,'Color');link(nm,0,p,'Normal')
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,27.2))
col=bpy.context.object;col.name='UCX_SM_Radio';col.dimensions=(43,32,54.4)
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
col.display_type='WIRE';col.hide_render=True
obj.select_set(True);bpy.context.view_layer.objects.active=obj
bpy.ops.export_scene.fbx(filepath=os.path.join(root,'SM_Radio.fbx'),use_selection=True,object_types={'MESH'},axis_forward='Y',axis_up='Z',apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',use_triangles=True,mesh_smooth_type='FACE',bake_anim=False,path_mode='RELATIVE')
col.hide_set(True)
# Studio setup retained in the Blender scene only.
sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=7;sc.cycles.max_bounces=3
sc.cycles.use_denoising=True;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
sc.world=bpy.data.worlds.new('Studio');sc.world.color=(.21,.24,.28)
bpy.ops.mesh.primitive_plane_add(size=2000,location=(0,0,-.02))
floor=bpy.context.object;floor.name='Studio_sol';floor.data.materials.append(bpy.data.materials.new('Sol'))
floor.active_material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.028,.038,.046,1)
if sc.view_settings.view_transform=='AgX':
    sc.view_settings.look='AgX - Medium High Contrast'
def aim(ob,target):ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
def light(pos,target,size,power,color):
    bpy.ops.object.light_add(type='AREA',location=pos);o=bpy.context.object;aim(o,target)
    o.data.shape='DISK';o.data.size=size;o.data.energy=power;o.data.color=color
light((-47,-60,92),(0,-12,28),54,85000,(1,.88,.71))
light((62,-38,52),(0,-8,27),49,45000,(.71,.86,1))
light((16,41,89),(0,5,35),44,90000,(.94,1,.96))
bpy.ops.object.camera_add();cam=sc.camera=bpy.context.object
def shot(pos,target,lens,w,h,file):
    cam.location=pos;aim(cam,target);cam.data.lens=lens;cam.data.clip_end=3000
    sc.render.resolution_x=w;sc.render.resolution_y=h;sc.render.filepath=os.path.join(root,file)
shot((70,-149,71),(0,-2,26.6),76,1000,1100,'Radio.png')
bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(root,'Radio.blend'),relative_remap=True)
bpy.ops.render.render(write_still=True)
shot((0,-110,50),(0,-16.56,42),63,1280,896,'Radio_face.png')
bpy.ops.render.render(write_still=True)
# Round trip in a fresh centimetre scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene;sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
bpy.ops.import_scene.fbx(filepath=os.path.join(root,'SM_Radio.fbx'))
for ob in sc.objects:print('FBX',ob.name,ob.dimensions[:],ob.location[:],ob.rotation_euler[:],flush=True)
ob=sc.objects['SM_Radio'];me=ob.data
pts=[ob.matrix_world@me.vertices[j].co for f in me.polygons if f.material_index==1 for j in f.vertices]
print('DISPLAY',[tuple(round(t,5) for t in v) for v in pts],len(me.polygons),[a.name for a in me.materials],flush=True)
assert [a.name for a in me.materials]==['Corps','Ecran']
assert len(pts)==6 and all(abs(v.y+16.56)<.001 and abs(abs(v.x)-15)<.001 and abs(abs(v.z-42)-8)<.001 for v in pts)
assert all((ob.matrix_world.to_3x3()@f.normal).normalized().y<-.999 for f in me.polygons if f.material_index==1)
assert 'UCX_SM_Radio' in sc.objects and len(me.polygons)<=40000
