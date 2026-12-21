# Regenerates the four SVG drawings: python3 draw.py
# PNGs: rsvg-convert -z 2 uno-schematic.svg -o uno-schematic.png (and so on)
# If the R or C values change, update their labels and the '420 Hz' caption (0.374 / (2 pi R C)) here.
import math
P=22; RED,BLK,YEL,GRN,BLU='#d62828','#222','#d99a00','#118a5b','#1f5fd0'
F='font-family="Arial,Helvetica,sans-serif"'
def T(x,y,s,size=14,a='start',w='400',c='#111',rot=None):
    r=f' transform="rotate({rot} {x} {y})"' if rot is not None else ''
    return f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{a}" font-weight="{w}" fill="{c}" {F}{r}>{s}</text>'
def R(x,y,w,h,f,s='none',r=0,sw=1.5): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}" stroke="{s}" stroke-width="{sw}"/>'
def C(x,y,r,f,s='none',sw=1.5): return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" stroke="{s}" stroke-width="{sw}"/>'
def L(p,c='#111',w=2.2,r=0,halo=False):
    d=f'M{p[0][0]},{p[0][1]}'
    for i in range(1,len(p)-1):
        (a,b),(x,y),(e,f)=p[i-1],p[i],p[i+1]
        l1=math.hypot(a-x,b-y);l2=math.hypot(e-x,f-y);q=min(r,l1/2,l2/2)
        d+=f' L{x+(a-x)/l1*q},{y+(b-y)/l1*q} Q{x},{y} {x+(e-x)/l2*q},{y+(f-y)/l2*q}'
    d+=f' L{p[-1][0]},{p[-1][1]}'
    o=f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{w+3}" stroke-linecap="round"/>' if halo else ''
    return o+f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
def W(p,c): return L(p,c,5,14,True)+C(*p[0],4.5,c,'#fff')+C(*p[-1],4.5,c,'#fff')
def svg(w,h,b): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">{R(0,0,w,h,"#fff")}{b}</svg>'
# ---------- breadboard
BX,BY=150,120
col={'L+':BX+20,'L-':BX+20+P}
for i,c in enumerate('abcde'): col[c]=BX+100+i*P
for i,c in enumerate('fghij'): col[c]=BX+100+(4+3+i)*P
col['R+']=col['j']+58; col['R-']=col['R+']+P
BR=col['R-']+20
def H(c,r): return (col[c],BY+r*P-(9 if c[0] in 'LR' else 0))
RAIL=[r for g in range(5) for r in range(2+6*g,7+6*g)]
def board():
    s=R(BX,BY-18,BR-BX,31*P+36,'#f6f3ec','#b9b3a5',6)
    s+=R(col['e']+P*1.1,BY-18,P*.8,31*P+36,'#e4dfd2')
    for c,k in(('L+',-12),('R+',-12)): s+=L([(col[c]+k,BY+22),(col[c]+k,BY+30*P)],RED,2)
    for c in('L-','R-'): s+=L([(col[c]+12,BY+20),(col[c]+12,BY+30*P)],BLU,2)
    for c in('L+','L-','R+','R-'):
        s+=T(col[c]+(-12 if '+' in c else 12),BY+14,'+' if '+' in c else '−',18,'middle','700',RED if '+' in c else BLU)
        for r in RAIL: x,y=H(c,r); s+=R(x-3.5,y-3.5,7,7,'#8d8778',r=1)
    for c in 'abcdefghij':
        s+=T(col[c],BY+4,c,12,'middle',c='#666')
        for r in range(1,31): x,y=H(c,r); s+=R(x-3.5,y-3.5,7,7,'#8d8778',r=1)
    for r in range(1,31):
        s+=T(col['a']-13,BY+r*P+4,r,11,'end',c='#666')+T(col['j']+13,BY+r*P+4,r,11,c='#666')
    return s
def res(p,q,n,lx,ly):  # stripes are plain on purpose: they do not encode a value
    (x,y),(u,v)=p,q; m=((x+u)/2,(y+v)/2); an=math.degrees(math.atan2(v-y,u-x))
    b=''.join(R(o,-8,4,16,c) for o,c in((-19,'#2b6f92'),(-9,'#2b6f92'),(-1,'#2b6f92'),(7,'#2b6f92'),(17,'#2b6f92')))
    return L([p,q],'#777',2.5)+f'<g transform="translate({m[0]} {m[1]}) rotate({an})">{R(-25,-8,50,16,"#4aa3cf","#22678a",6)}{b}</g>'+C(*p,3.5,'#555')+C(*q,3.5,'#555')+tag(lx,ly,n)
def tag(x,y,s,c='#111'):
    w=len(s)*7.6+12; return R(x,y-13,w,19,'#fff',c,4,1.2)+T(x+6,y+1.5,s,13,w='700',c=c)
def cap(row,railrow,n):
    x,y=H('a',row); u,v=H('L-',railrow); cx=BX-50
    s=L([(cx+30,y+4),(x,y)],'#777',2.5)+L([(cx+30,y-9),(u-16,y-9),(u,v)],'#777',2.5)
    s+=R(cx-32,y-20,64,34,'#26323a','#111',6)+R(cx-32,y-20,64,9,'#cfd6da',r=4)+T(cx,y-12.5,'−  −  −',10,'middle','700')
    s+=T(cx,y+5,n,13,'middle','700','#fff')+C(x,y,3.5,'#555')+C(u,v,3.5,'#555')
    return s+T(cx+34,y+20,'+',15,'middle','700',RED)+T(cx-6,y+31,'0.22 µF',13,'middle','700')
def disc(k,row,n):
    (x,y),(u,v)=H(k+'+',row),H(k+'-',row); m=(x+u)/2
    return L([(x,y),(u,y)],'#777',2.5)+C(x,y,3.5,'#555')+C(u,v,3.5,'#555')+f'<ellipse cx="{m}" cy="{y}" rx="14" ry="7.5" fill="#e0672f" stroke="#8f3a12" stroke-width="1.5"/>'+(tag(BX-90,y+4,n) if k=='L' else tag(m-64,y+1.5*P,n))
def mic():
    x,y=H('e',26); s=R(x-10,y-4,150,5.6*P,'#a3246f','#6d1549',5)
    s+=C(x+92,y+58,33,'#c9c9c9','#666')+C(x+92,y+58,27,'#333')
    for r,n in((28,'OUT'),(29,'GND'),(30,'VCC')): a,b=H('e',r); s+=C(a,b,5,'#ddd','#555')+T(a+10,b+4,n,11,w='700',c='#fff')
    return s+T(x+66,y+13,'MIC AMP',11,'middle','700','#fff')
def front():
    s=W([H('L-',28),(col['L-']+30,H('L-',28)[1]),(col['L-']+30,H('a',29)[1]),H('a',29)],BLK)
    s+=W([H('L+',30),(col['L+'],BY+31*P+4),(col['a']-P,BY+31*P+4),(col['a']-P,H('a',30)[1]),H('a',30)],RED)
    s+=cap(16,16,'C2')+cap(22,22,'C1')+disc('L',5,'C3 0.1 µF')+disc('R',30,'C4 0.1 µF')
    s+=res(H('d',28),H('d',22),'R1 650 Ω',col['e']+16,BY+25*P)+res(H('e',22),H('e',16),'R2 650 Ω',col['e']+16,BY+19*P)
    return s
def jumpers():
    return W([H('L+',2),(col['L+'],BY-46),(col['R+'],BY-46),H('R+',2)],RED)+W([H('L-',3),(col['L-'],BY-32),(col['R-'],BY-32),H('R-',3)],BLK)
def ring(cx,cy,r=78):
    s=R(cx-128,cy-42,362,84,'#1c1c1c','#000',5)
    for i in range(12):
        x=cx-50+i*24; s+=R(x-9,cy-9,18,18,'#f5f5f5','#888',3)+C(x,cy,5,'#ffe9a8')
    return s+T(cx+82,cy+62,'12-LED WS2812 strip',14,'middle','700')
def pads(cx,cy,r,names,colors):
    s='';pts=[]
    for i,(n,c) in enumerate(zip(names,colors)):
        y=cy-26+i*26; x=cx-r-46; s+=R(x,y-10,56,20,'#1c1c1c',r=3)+C(x+8,y,5,'#e0b040')+T(x+18,y+4,n,11,w='700',c='#fff'); pts.append((x+8,y))
    return s,pts
def uno():
    ux,uy=BR+150,BY+190; UW,UH=300,430
    s=T(35,42,'Arduino Uno: breadboard layout',24,w='700')+board()+mic()+jumpers()
    rx,ry=ux+190,BY+52; s+=ring(rx,ry); ps,pt=pads(rx,ry,78,['5V','GND','DIN'],'123')
    s+=R(ux+92,uy+UH-46,72,84,'#c8c8c8','#777',4)+T(ux+128,uy+UH+20,'USB',14,'middle','700')
    s+=R(ux+215,uy+UH-50,52,66,'#222',r=4)
    s+=R(ux,uy,UW,UH,'#0f8a92','#0a5d63',12)
    s+=R(ux+175,uy+75,42,215,'#222',r=3)+T(ux+196,uy+185,'ATmega328P',13,'middle',c='#ddd',rot=90)
    s+=T(ux+118,uy+190,'ARDUINO',22,'middle','700','#fff',-90)+T(ux+145,uy+190,'UNO',22,'middle','700','#fff',-90)
    s+=ps
    lp={};y=uy+22
    s+=R(ux+4,uy+12,18,18.5*18+20,'#222',r=2)
    for n in ['0','1','2','3','4','5','6','7',None,'8','9','10','11','12','13','GND','AREF','SDA','SCL']:
        if n: lp[n]=(ux+13,y); s+=R(ux+9,y-4,8,8,'#777')+T(ux+27,y+4,('D' if n.isdigit() else '')+n,11,c='#fff',w='700' if n in('6','GND') else '400')
        y+=18 if n else 9
    rp={};y=uy+22;s+=R(ux+UW-22,uy+12,18,15*18+22,'#222',r=2)
    for n in ['A5','A4','A3','A2','A1','A0',None,'VIN','GND','GND2','5V','3V3','RST','IOREF','NC']:
        if n: rp[n]=(ux+UW-13,y); s+=R(ux+UW-17,y-4,8,8,'#777')+T(ux+UW-27,y+4,n.replace('GND2','GND'),11,'end',c='#fff',w='700' if n in('A0','5V') else '400')
        y+=18 if n else 9
    s+=front()
    c1,c2,c3,c4=BR+32,BR+58,BR+84,BR+112
    yb=uy+UH+62
    a=H('b',16); s+=W([a,(a[0],a[1]-P/2),(c1,a[1]-P/2),(c1,yb+26),(ux+UW+56,yb+26),(ux+UW+56,rp['A0'][1]),rp['A0']],YEL)
    q=H('R+',23); s+=W([q,(c2,q[1]),(c2,yb),(ux+UW+30,yb),(ux+UW+30,rp['5V'][1]),rp['5V']],RED)
    q=H('R-',28); s+=W([q,(c4,q[1]),(c4,lp['GND'][1]),lp['GND']],BLK)
    q=H('R+',12); s+=W([q,(q[0],q[1]-11),(c1,q[1]-11),(c1,pt[0][1]),pt[0]],RED)
    q=H('R-',12); s+=W([q,(c2,q[1]),(c2,pt[1][1]),pt[1]],BLK)
    s+=W([lp['6'],(c3,lp['6'][1]),(c3,pt[2][1]),pt[2]],GRN)
    s+=tag(ux+UW+36,rp['A0'][1]-16,'A0 audio',YEL)
    return svg(ux+UW+150,yb+60,s+legend(35,yb+44))
def legend(x,y):
    s=''
    for n,c in(('5 V',RED),('Ground',BLK),('Audio',YEL),('LED data',GRN)): s+=L([(x,y),(x+26,y)],c,5)+T(x+34,y+5,n,14); x+=60+len(n)*8.5
    return s
def nano():
    s=T(35,42,'Arduino Nano: breadboard layout',24,w='700')+board()+mic()+jumpers()
    x0,y0=H('d',1);x1,y1=H('h',15)
    s+=R(x0-11,y0-14,x1-x0+22,y1-y0+28,'#0f6f9a','#084a68',5)+R((x0+x1)/2-24,y0-30,48,42,'#c8c8c8','#777',3)+T((x0+x1)/2,y0-4,'USB',12,'middle','700')
    s+=R((x0+x1)/2-20,y0+120,40,40,'#222',r=3)+T((x0+x1)/2,y0+90,'NANO',15,'middle','700','#fff')
    lf=['D13','3V3','REF','A0','A1','A2','A3','A4','A5','A6','A7','5V','RST','GND','VIN'];rt=['D12','D11','D10','D9','D8','D7','D6','D5','D4','D3','D2','GND','RST','RX0','TX1']
    for i in range(15):
        a=H('d',i+1);b=H('h',i+1)
        s+=C(*a,4.5,'#e0b040')+C(*b,4.5,'#e0b040')+T(a[0]+8,a[1]+4,lf[i],10,c='#fff',w='700' if lf[i] in('A0','5V','GND') else '400')+T(b[0]-8,b[1]+4,rt[i],10,'end',c='#fff',w='700' if rt[i]=='D6' else '400')
    s+=front()
    a,b=H('b',16),H('b',4);m=a[0]+P/2; s+=W([a,(m,a[1]-14),(m,b[1]+14),b],YEL)
    q,z=H('a',12),H('L+',12); s+=W([q,(col['a']-34,q[1]),(col['a']-34,z[1]),z],RED)
    q,z=H('a',14),H('L-',14); s+=W([q,(col['a']-34,q[1]),(col['a']-34,z[1]),z],BLK)
    rx,ry=BR+240,BY+200; s+=ring(rx,ry); ps,pt=pads(rx,ry,78,['5V','GND','DIN'],'123'); s+=ps
    c1,c2,c3=BR+28,BR+52,BR+76
    q=H('R+',12); s+=W([q,(q[0],q[1]-11),(c1,q[1]-11),(c1,pt[0][1]),pt[0]],RED)
    q=H('R-',12); s+=W([q,(c2,q[1]),(c2,pt[1][1]),pt[1]],BLK)
    q=H('i',7); s+=W([q,(q[0]+P/2,q[1]-P/2),(col['j']+36,q[1]-P/2),(col['j']+36,BY+13.1*P),(c3,BY+13.1*P),(c3,pt[2][1]),pt[2]],GRN)
    h=BY+31*P+80
    return svg(BR+495,h,s+legend(35,h-22))
# ---------- schematic
def gnd(x,y): return L([(x,y),(x,y+14)])+''.join(L([(x-k,y+14+i*6),(x+k,y+14+i*6)]) for i,k in enumerate((14,9,4)))
def v5(x,y): return L([(x,y),(x,y-14)])+L([(x-12,y-14),(x+12,y-14)],w=3)+T(x,y-21,'+5V',14,'middle','700')
def rz(x,y,n,v):
    p=[(x,y),(x+14,y)]+[(x+20+i*10,y+(-10 if i%2==0 else 10)) for i in range(6)]+[(x+76,y),(x+90,y)]
    return L(p)+T(x+45,y-38,n,16,'middle','700')+T(x+45,y-20,v,14,'middle')
def cz(x,y,n,v):
    return L([(x,y),(x,y+50)])+L([(x-18,y+50),(x+18,y+50)],w=3)+f'<path d="M{x-18},{y+66} Q{x},{y+52} {x+18},{y+66}" fill="none" stroke="#111" stroke-width="3"/>'+L([(x,y+59),(x,y+100)])+gnd(x,y+100)+T(x-26,y+46,'+',16,'middle','700')+T(x+28,y+58,n,16,w='700')+T(x+28,y+77,v,14)
def sch(nano):
    n='Nano' if nano else 'Uno'
    s=T(35,42,f'Arduino {n}: schematic',24,w='700')
    y=250
    s+=R(50,170,130,160,'#fdf3f8','#111',2,2.2)+T(180,160,'MK1',16,'end','700')+T(115,284,'Mic amp',15,'middle','700')+T(115,301,'(MAX4466 type)',12,'middle')
    s+=T(172,y+5,'OUT',13,'end')+T(80,190,'VCC',13,'middle')+T(80,322,'GND',13,'middle')+v5(80,170)+gnd(80,330)
    s+=L([(180,y),(235,y)])+rz(235,y,'R1','650 Ω (meas.)')+L([(325,y),(405,y)])+cz(365,y,'C1','0.22 µF')+C(365,y,5,'#111')
    s+=rz(405,y,'R2','650 Ω (meas.)')+L([(495,y),(700,y)])+cz(535,y,'C2','0.22 µF')+C(535,y,5,'#111')
    s+=f'<rect x="210" y="188" width="455" height="225" fill="none" stroke="#888" stroke-dasharray="6 5" rx="8"/>'+T(440,436,'Two-stage low-pass filter: about 420 Hz with these values',13,'middle',c='#444')
    s+=R(700,140,170,250,'#eef8fa','#111',2,2.2)+T(785,262,'Arduino',17,'middle','700')+T(785,283,n,17,'middle','700')+T(785,303,'ATmega328P',12,'middle')
    s+=T(785,120,'U1',16,'middle','700',) .replace('x="785"','x="720"')
    s+=T(708,y+5,'A0',14)+T(785,160,'5V',14,'middle')+T(785,380,'GND',14,'middle')+T(862,y+5,'D6',14,'end')+v5(785,140)+gnd(785,390)
    s+=T(785,452,'Powered by its USB port',12,'middle',c='#444')
    s+=L([(870,y),(960,y)])+R(960,170,150,160,'#fffbea','#111',2,2.2)+T(1110,160,'LED1',16,'end','700')+T(1050,245,'WS2812B',15,'middle','700')+T(1050,264,'12-LED strip',13,'middle')
    s+=T(968,y+5,'DIN',13)+T(1035,190,'5V',13,'middle')+T(1035,322,'GND',13,'middle')+v5(1035,170)+gnd(1035,330)
    s+=T(610,y-9,'AUDIO',12,c='#444')+T(890,y-9,'LED_DATA',11,c='#444')
    s+=v5(365,530)+L([(365,530),(365,545)])+gnd(365,640)
    s+=L([(280,545),(450,545)])+L([(280,640),(450,640)])+C(365,545,5,'#111')+C(365,640,5,'#111')
    for x,n in((280,'C3'),(450,'C4')):
        s+=L([(x,545),(x,587)])+L([(x-18,587),(x+18,587)],w=3)+L([(x-18,598),(x+18,598)],w=3)+L([(x,598),(x,640)])
        s+=T(x+28 if n=='C4' else x-28,589,n,16,'start' if n=='C4' else 'end','700')+T(x+28 if n=='C4' else x-28,608,'0.1 µF (104)',14,'start' if n=='C4' else 'end')
    s+=T(610,589,'Power smoothing, one per rail pair',13,c='#444')
    return svg(1150,700,s)
import os
D=os.path.dirname(os.path.abspath(__file__))
for f,x in(('uno-breadboard',uno()),('uno-schematic',sch(0)),('nano-breadboard',nano()),('nano-schematic',sch(1))): open(os.path.join(D,f+'.svg'),'w').write(x)
