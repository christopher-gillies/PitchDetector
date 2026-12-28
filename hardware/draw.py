# Regenerates the SVG drawings: python3 draw.py
# PNGs: rsvg-convert -z 2 uno-schematic.svg -o uno-schematic.png (and so on)
# If the R or C values change, update their labels and the '420 Hz' caption (0.374 / (2 pi R C)) here.
import math
P=22; RED,BLK,YEL,GRN,BLU,PUR,CYN,ORG,PNK,BRN,LIM,SLT,GRY='#d62828','#222','#d99a00','#118a5b','#1f5fd0','#7a3fb5','#1aa3b8','#ee7a1c','#d6569f','#8b5a2b','#7da300','#3d5a6c','#a3a9b0'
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
BX,BY=150,190
N=30   # breadboard rows
def place(x):   # move the "current" breadboard to x
    global BX,BR,col
    BX=x; col={'L+':BX+20,'L-':BX+20+P}
    for i,c in enumerate('abcde'): col[c]=BX+100+i*P
    for i,c in enumerate('fghij'): col[c]=BX+100+(4+3+i)*P
    col['R+']=col['j']+58; col['R-']=col['R+']+P; BR=col['R-']+20
place(BX)
def H(c,r): return (col[c],BY+r*P-(9 if c[0] in 'LR' else 0))
def board():
    RAIL=[r for g in range((N+3)//6) for r in range(2+6*g,7+6*g) if r<=N]
    s=R(BX,BY-18,BR-BX,(N+1)*P+36,'#f6f3ec','#b9b3a5',6)
    s+=R(col['e']+P*1.1,BY-18,P*.8,(N+1)*P+36,'#e4dfd2')
    for c,k in(('L+',-12),('R+',-12)): s+=L([(col[c]+k,BY+22),(col[c]+k,BY+N*P)],RED,2)
    for c in('L-','R-'): s+=L([(col[c]+12,BY+20),(col[c]+12,BY+N*P)],BLU,2)
    for c in('L+','L-','R+','R-'):
        s+=T(col[c]+(-12 if '+' in c else 12),BY+14,'+' if '+' in c else '−',18,'middle','700',RED if '+' in c else BLU)
        for r in RAIL: x,y=H(c,r); s+=R(x-3.5,y-3.5,7,7,'#8d8778',r=1)
    for c in 'abcdefghij':
        s+=T(col[c],BY+4,c,12,'middle',c='#666')
        for r in range(1,N+1): x,y=H(c,r); s+=R(x-3.5,y-3.5,7,7,'#8d8778',r=1)
    for r in range(1,N+1):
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
def front(light=True):
    s=W([H('L-',28),(col['L-']+30,H('L-',28)[1]),(col['L-']+30,H('a',29)[1]),H('a',29)],BLK)
    s+=W([H('L+',30),(col['L+'],BY+31*P+4),(col['a']-P,BY+31*P+4),(col['a']-P,H('a',30)[1]),H('a',30)],RED)
    s+=cap(16,16,'C2')+cap(22,22,'C1')+disc('L',5,'C3 0.1 µF')+pot()+disc('R',30,'C4 0.1 µF')+(backlight() if light else '')
    s+=res(H('d',28),H('d',22),'R1 650 Ω',col['d']-88,BY+25*P)+res(H('e',22),H('e',16),'R2 650 Ω',col['e']-118,BY+19*P)
    return s
def jumpers():
    return W([H('L+',2),(col['L+'],BY-46),(col['R+'],BY-46),H('R+',2)],RED)+W([H('L-',3),(col['L-'],BY-32),(col['R-'],BY-32),H('R-',3)],BLK)
def flat(p,q,n):   # small resistor lying flat between two holes
    m=((p[0]+q[0])/2,(p[1]+q[1])/2); an=math.degrees(math.atan2(q[1]-p[1],q[0]-p[0]))
    return L([p,q],'#777',2.5)+f'<g transform="translate({m[0]} {m[1]}) rotate({an})">{R(-20,-8,40,16,"#4aa3cf","#22678a",6)}</g>'+C(*p,3.5,'#555')+C(*q,3.5,'#555')
def backlight(): return flat(H('f',18),H('i',19),'R3')+tag(col['f']-10,BY+20.6*P,'R3 100 Ω')+W([H('R+',18),H('j',18)],RED)
# signals through the 74LVC245, in chip order A1..A4: screen pin, Arduino pin, color
SIG=[('SCL','13',BLU),('SDA','11',GRN),('RESET','8',CYN),('A0','9',PUR)]
def chip(r0):      # pin 1 at e(r0), notch at the top. Left: DIR A1..A8 GND. Right: VCC OE B1..B8
    x,y=H('e',r0); u,v=H('f',r0+9)
    s=R(x-5,y-13,u-x+10,v-y+26,'#1d1d1d','#000',3)+C((x+u)/2,y-10,6,'#555')
    for k,(a,b) in enumerate(zip(['DIR','A1','A2','A3','A4','A5','A6','A7','A8','GND'],['VCC','OE','B1','B2','B3','B4','B5','B6','B7','B8'])):
        p,q=H('e',r0+k),H('f',r0+k)
        s+=R(p[0]-5,p[1]-5,10,10,'#cfcfcf','#555',1)+R(q[0]-5,q[1]-5,10,10,'#cfcfcf','#555',1)+T(p[0]+8,p[1]+4,a,9,c='#fff')+T(q[0]-8,q[1]+4,b,9,'end',c='#fff')
    s+=T((x+u)/2+3,(y+v)/2,'74LVC245',11,'middle','700','#fff',-90)
    g=[r for r in range(r0+4,r0+20) if r%6!=1][1 if r0==1 else 0:]     # rail holes near rows A5..GND
    for k in range(5): s+=W([H('a',r0+5+k),H('L-',g[k])],BLK)
    rr=[r for r in range(r0+3,r0+9) if r%6!=1][0]
    a,z=H('j',r0+1),H('R-',rr); s+=W([a,(a[0]+30,a[1]),(a[0]+30,z[1]),z],BLK)
    a,z=H('d',r0),H('g',r0); s+=W([a,(a[0],a[1]-P),(z[0],a[1]-P),z],ORG)
    (a,b),(c,e)=H('h',r0),H('h',r0+1); s+=f'<ellipse cx="{a}" cy="{(b+e)/2}" rx="7.5" ry="14" fill="#e0672f" stroke="#8f3a12" stroke-width="1.5"/>'
    return s+tag(col['h']-13,e+22,'C5')
def pot():     # legs in column g, rows 22 to 24
    x,y=col['g'],BY+23*P
    s=R(x-13,y-33,62,66,'#2f6fd0','#1b468a',4)+C(x+20,y,20,'#f7f4ea','#bbb')+L([(x+20,y),(x+10,y-14)],'#888',3)
    for r in(22,23,24): a,b=H('g',r); s+=C(a,b,4,'#ddd','#555')
    a,b=H('j',22);u,v=H('R+',22); s+=W([(a,b),(u,v)],RED)
    a,b=H('j',24);u,v=H('R-',24); s+=W([(a,b),(u,v)],BLK)
    return s+tag(x-8,y+50,'Knob 10 kΩ')
def button():  # 6 x 6 mm push button, legs f and i in rows 18 and 20: pressing it joins the two rows
    (x,y),(u,v)=H('f',18),H('i',20)
    s=''.join(L([H('f',r_),H('i',r_)],'#999',4) for r_ in(18,20))
    s+=R(x+8,y-9,u-x-16,v-y+18,'#333','#111',4)+C((x+u)/2,(y+v)/2,14,'#d6409f','#7d1f5b')
    for r_ in(18,20):
        for c in 'fi': s+=C(*H(c,r_),4,'#ddd','#555')
    q,z=H('i',11),H('j',18); s+=W([q,(q[0]+11,q[1]+11),(q[0]+11,z[1]-11),z],PNK)
    return s+W([H('j',20),H('R-',20)],BLK)+tag(x-2,y-19,'Button')
def pf(p,q):   # C6, C7: small capacitor standing between a clock wire and GND
    m=((p[0]+q[0])/2,(p[1]+q[1])/2); an=math.degrees(math.atan2(q[1]-p[1],q[0]-p[0]))-90
    return L([p,q],'#777',2.5)+C(*p,3.5,'#555')+C(*q,3.5,'#555')+f'<ellipse cx="{m[0]}" cy="{m[1]}" rx="7.5" ry="14" transform="rotate({an} {m[0]} {m[1]})" fill="#e0672f" stroke="#8f3a12" stroke-width="1.5"/>'
AMP=['LRC','BCLK','DIN','GAIN','SD','GND','VIN']
AMPSIG=[('LRC','4',LIM),('BCLK','3',SLT),('DIN','5',GRY)]
def amp(x,y,side,k=20):   # pins at x going down; board extends to side -1 (left) or 1 (right); returns pins
    w=170; l=x-10 if side>0 else x-w+10
    s=R(l,y-22,w,7*k+24,'#3b2466','#221340',8); P={}
    for i,n in enumerate(AMP):
        used=n not in('GAIN','SD'); s+=C(x,y+i*k,5,'#e0b040' if used else '#8a8f96')+T(x+11*side,y+i*k+4,n,11,'start' if side>0 else 'end',c='#fff' if used else '#a99cc4',w='700' if used else '400'); P[n]=(x,y+i*k)
    cx=l+w/2+side*6; s+=T(cx,y+36,'MAX98357A',12,'middle','700','#fff')+T(cx,y+52,'I2S amp',12,'middle',c='#fff')
    e=x+side*(w-32); s+=R(e-14,y+30,34,62,'#2f9e4f','#1b6430',3)+C(e+3,y+46,7,'#ccc','#666')+C(e+3,y+76,7,'#ccc','#666')+T(e-19*side,y+81,'+' if side<0 else '+',15,'middle','700','#fff')+T(e-19*side,y+50,'−',15,'middle','700','#fff')
    q=x+side*(w+80); s+=L([(e+3,y+76),(q,y+76)],RED,4)+L([(e+3,y+46),(q,y+46)],BLK,4)
    s+=R(q-46,y+4,92,114,'#1a1a1a','#000',6)+C(q,y+61,38,'#333','#555')+C(q,y+61,22,'#c4c8cc','#888')+T(q,y+137,'Speaker, 4–8 Ω',13,'middle','700')
    return s,P
PINS=['LED−','LED+','SD_CS','MOSI','MISO','SCK','CS','SCL','SDA','A0','RESET','NC','NC','NC','VCC','GND']
def tft(x,y,k=20):   # k: pin spacing in the drawing
      # front view, pins on the left; returns pin positions
    s=R(x-14,y-22,400,16*k+24,'#1c5a9c','#0f3d6e',12)
    for cx,cy in((x+370,y-8),(x+370,y+16*k-12)): s+=C(cx,cy,8,'#fff','#0f3d6e')
    for i,n in enumerate(PINS):
        used=n in('LED−','LED+','CS','SCL','SDA','A0','RESET','VCC','GND')
        s+=C(x,y+i*k,5,'#e0b040' if used else '#8a8f96')+T(x+11,y+i*k+4,n,11,c='#fff' if used else '#9dbbd8',w='700' if used else '400')
    a,b=x+72,y+26; s+=R(a,b,288,230,'#0b0b0b','#eee',3,5)
    s+=T(a+18,b+92,'A',92,w='700',c='#4dbeff')+T(a+84,b+92,'2',40,w='700',c='#4dbeff')+T(a+268,b+44,'108.11',32,'end','700','#fff')+T(a+268,b+66,'goal 110.00 Hz',14,'end',c='#999')+T(a+268,b+98,'−30 cents',22,'end','700','#4dbeff')
    s+=L([(a+24,b+142),(a+264,b+142)],'#888',2)+R(a+132,b+138,24,7,'#00e040')+R(a+69,b+112,7,24,'#4dbeff')+T(a+144,b+186,'TUNE UP',30,'middle','700','#4dbeff')+T(a+144,b+214,'Guitar strings: E2 A2 D3 G3 B3 E4',12,'middle',c='#999')
    s+=T(x+216,y+288,'1.8" SPI screen, 128x160 (front view)',14,'middle','700','#fff')
    P={}
    for i,n in enumerate(PINS): P.setdefault(n,(x,y+i*k))
    return s,P
def screen(Q,r0,gr):    # gr: ground rail rows for LED-, CS, GND
    s=''
    for r,n,k in zip(gr,('LED−','CS','GND'),(30,52,74)):
        q=H('R-',r); s+=W([q,(BR+k,q[1]),(BR+k,Q[n][1]),Q[n]],BLK)
    for k,(n,_,c) in enumerate(SIG):
        q=H('j',r0+2+k); x=BR+96+18*(3-k if Q[n][1]>q[1] else k); s+=W([q,(x,q[1]),(x,Q[n][1]),Q[n]],c)
    q=H('j',19); s+=W([q,(BR+168,q[1]),(BR+168,Q['LED+'][1]),Q['LED+']],PNK)
    q=H('j',r0); s+=W([q,(BR+186,q[1]),(BR+186,Q['VCC'][1]),Q['VCC']],ORG)
    return s
NOTE='The 74LVC245 runs on 3.3 V and turns the 5 V signals into 3.3 V. Screen VCC is 3.3 V, never 5 V. R3 feeds the backlight. C5 is 0.1 µF (104).'
NOTE2='The amp takes 5 V and 5 V signals directly. C6 and C7 (100 pF, marked 101) keep the clock wires clean. Knob fully left = tuner. If it works backwards, swap its red and black wires.'
def uno():
    place(150)
    ux,uy=BR+350,BY+345; UW,UH=300,430
    s=T(35,42,'Arduino Uno: breadboard layout',24,w='700')+board()+mic()+jumpers()
    g,Q=tft(BR+330,BY-20); s+=g
    s+=R(ux+92,uy+UH-46,72,84,'#c8c8c8','#777',4)+T(ux+128,uy+UH+20,'USB',14,'middle','700')
    s+=R(ux+215,uy+UH-50,52,66,'#222',r=4)
    s+=R(ux,uy,UW,UH,'#0f8a92','#0a5d63',12)
    s+=R(ux+175,uy+75,42,215,'#222',r=3)+T(ux+196,uy+185,'ATmega328P',13,'middle',c='#ddd',rot=90)
    s+=T(ux+118,uy+190,'ARDUINO',22,'middle','700','#fff',-90)+T(ux+145,uy+190,'UNO',22,'middle','700','#fff',-90)
    lp={};y=uy+22
    s+=R(ux+4,uy+12,18,18.5*18+20,'#222',r=2)
    for n in ['0','1','2','3','4','5','6','7',None,'8','9','10','11','12','13','GND','AREF','SDA','SCL']:
        if n: lp[n]=(ux+13,y); s+=R(ux+9,y-4,8,8,'#777')+T(ux+27,y+4,('D' if n.isdigit() else '')+n,11,c='#fff',w='700' if n in('3','4','5','8','9','11','13','GND') else '400')
        y+=18 if n else 9
    rp={};y=uy+22;s+=R(ux+UW-22,uy+12,18,15*18+22,'#222',r=2)
    for n in ['A5','A4','A3','A2','A1','A0',None,'VIN','GND','GND2','5V','3V3','RST','IOREF','NC']:
        if n: rp[n]=(ux+UW-13,y); s+=R(ux+UW-17,y-4,8,8,'#777')+T(ux+UW-27,y+4,n.replace('GND2','GND'),11,'end',c='#fff',w='700' if n in('A0','A1','5V','3V3') else '400')
        y+=18 if n else 9
    s+=front()
    c1,c2,c4=BR+22,BR+44,BR+66
    yb=uy+UH+96
    a=H('b',16); s+=W([a,(a[0],a[1]-P/2),(c1,a[1]-P/2),(c1,yb+26),(ux+UW+56,yb+26),(ux+UW+56,rp['A0'][1]),rp['A0']],YEL)
    q=H('R+',29); s+=W([q,(c2,q[1]),(c2,yb),(ux+UW+30,yb),(ux+UW+30,rp['5V'][1]),rp['5V']],RED)
    q=H('R-',28); s+=W([q,(c4,q[1]),(c4,lp['GND'][1]),lp['GND']],BLK)
    s+=chip(1)+screen(Q,1,(8,9,10))
    for k,((n,p,c),h) in enumerate(zip(SIG,'dcba')):
        q=H(h,2+k); t=BY-62-12*k; x=BR+230+18*k; s+=W([q,(q[0]+11,q[1]-11),(q[0]+11,t),(x,t),(x,lp[p][1]),lp[p]],c)
    s+=pf(H('c',2),H('d',6))+tag(col['c']-2,BY+7.7*P,'C7')
    q=H('i',1); z=rp['3V3']; s+=W([q,(q[0]+11,q[1]-11),(BR+204,q[1]-11),(BR+204,BY+324),(ux+UW+82,BY+324),(ux+UW+82,z[1]),z],ORG)
    g,A=amp(BX+330,BY+732,-1); s+=g
    for k,(n,p,c) in enumerate(AMPSIG): x=BR+134+16*k; s+=W([lp[p],(x,lp[p][1]),(x,A[n][1]),A[n]],c)
    q=H('R-',26); s+=W([q,(BR+190,q[1]),(BR+190,A['GND'][1]),A['GND']],BLK)
    q=H('R+',27); s+=W([q,(BR+206,q[1]),(BR+206,A['VIN'][1]),A['VIN']],RED)
    x=A['BCLK'][0]+45; s+=pf((x,A['BCLK'][1]),(x,A['GND'][1]))+tag(x+14,A['SD'][1]-6,'C6 100 pF')
    q=H('j',23); z=rp['A1']; s+=W([q,(BR+88,q[1]),(BR+88,yb+52),(ux+UW+70,yb+52),(ux+UW+70,z[1]),z],BRN)
    s+=tag(ux+UW+92,rp['A0'][1]-4,'A0 audio',YEL)
    return svg(ux+UW+190,yb+170,s+legend(35,yb+106)+T(35,yb+132,NOTE,14)+T(35,yb+154,NOTE2,14))
def legend(x,y,extra=()):
    s=''
    for n,c in(('5 V',RED),('3.3 V',ORG),('Ground',BLK),('Audio',YEL),('A0 / DC',PUR),('SDA',GRN),('SCL',BLU),('RESET',CYN),('Backlight',PNK),('LRC',LIM),('BCLK',SLT),('DIN',GRY),('Knob',BRN))+extra:
        if extra and n=='Backlight': continue   # no such wire here, and the button wire is the same pink
        s+=L([(x,y),(x+26,y)],c,5)+T(x+34,y+5,n,14); x+=60+len(n)*8.5
    return s
def nano(btn=False):     # two half-size boards; the screen and amp plug straight in. btn: with the guitar/piano button
    place(150)
    s=T(35,42,'Arduino Nano: compact layout '+('with a guitar/piano button' if btn else 'on two half-size breadboards'),24,w='700')+board()+mic()
    x0,y0=H('d',1);x1,y1=H('h',15)
    s+=R(x0-11,y0-14,x1-x0+22,y1-y0+28,'#0f6f9a','#084a68',5)+R((x0+x1)/2-24,y0-30,48,42,'#c8c8c8','#777',3)+T((x0+x1)/2,y0-4,'USB',12,'middle','700')
    s+=R((x0+x1)/2-20,y0+120,40,40,'#222',r=3)+T((x0+x1)/2,y0+90,'NANO',15,'middle','700','#fff')
    lf=['D13','3V3','REF','A0','A1','A2','A3','A4','A5','A6','A7','5V','RST','GND','VIN'];rt=['D12','D11','D10','D9','D8','D7','D6','D5','D4','D3','D2','GND','RST','RX0','TX1']
    for i in range(15):
        a=H('d',i+1);b=H('h',i+1)
        s+=C(*a,4.5,'#e0b040')+C(*b,4.5,'#e0b040')+T(a[0]+8,a[1]+4,lf[i],10,c='#fff',w='700' if lf[i] in('D13','3V3','A0','A1','5V','GND') else '400')+T(b[0]-8,b[1]+4,rt[i],10,'end',c='#fff',w='700' if rt[i] in('D11','D9','D8','D5','D4','D3','GND')+(('D2',) if btn else ()) else '400')
    s+=front(False)
    a,b=H('b',16),H('b',4);m=a[0]+P/2; s+=W([a,(m,a[1]-14),(m,b[1]+14),b],YEL)
    for h,l,c in(('a',12,RED),('a',14,BLK)):
        q,z=H(h,l),H('L+' if c==RED else 'L-',l); s+=W([q,(col['a']-34,q[1]),(col['a']-34,z[1]),z],c)
    s+=W([H('j',12),H('R-',12)],BLK)
    if btn: s+=button()
    s+=W([H('L+',2),(col['L+'],BY-32),(col['R+'],BY-32),H('R+',3)],RED)
    q,z=H('c',5),H('f',23); s+=W([q,(q[0]+11,q[1]+11),(q[0]+11,z[1]),z],BRN)
    # wires that leave board 1
    E1=BR; out={p:H('i',n) for p,n in(('D11',2),('D9',4),('D8',5),('D5',8),('D4',9),('D3',10))}; out['D13']=H('c',1)
    v33_,five,five2,gnd_=H('b',2),H('R+',6),H('R+',26),H('R-',17)
    place(E1+112)
    s+=board()+chip2()
    s+=W([v33_,(v33_[0],BY-74),(col['L+'],BY-74),H('L+',4)],ORG)
    z=H('a',2); s+=W([five,(E1+94,five[1]),(E1+94,z[1]),z],RED)
    z=H('f',25); s+=W([five2,(E1+44,five2[1]),(E1+44,z[1]),z],RED)
    s+=W([gnd_,H('L-',17)],BLK)
    q,z=out['D13'],H('a',7); s+=W([q,(q[0],BY-60),(E1+80,BY-60),(E1+80,z[1]),z],BLU)
    for p,h,n,k,c in(('D11','a',8,68,GRN),('D9','a',9,56,PUR),('D8','a',10,44,CYN),('D5','f',21,32,GRY),('D4','f',19,20,LIM),('D3','f',20,8,SLT)):
        q,z=out[p],H(h,n); s+=W([q,(q[0]+11,q[1]-11),(E1+k,q[1]-11),(E1+k,z[1]),z],c)
    g,_=tft(*H('j',1),P); s+=g
    g,_=amp(*H('j',19),1,P); s+=g
    s+=T(150,BY-90,'Board 1',16,w='700')+T(BX+60,BY-90,'Board 2',16,w='700')+tag(BX-52,BY+27.2*P,'+ rail here is 3.3 V, not 5 V',RED)
    h=BY+(N+1)*P+140+22*btn
    if btn: s+=T(35,h-20,'Button: a 4-leg 6 x 6 mm push button in f18, i18, f20 and i20. Wires: i11 (D2) to j18, and j20 to the right − rail. Each press changes between piano and guitar.',14); h-=22
    return svg(BR+440,h+22*btn,s+legend(35,h-92,(('Button',PNK),) if btn else ())+T(35,h-64,'The boards sit side by side (gap drawn wide to show the wires). The screen plugs into column j, rows 1 to 16, so rows 7 to 11 need no wires to the level shifter.',14)+T(35,h-42,'Board 2: the + rail is 3.3 V. Never join it to a 5 V rail. The amp plugs into column j, rows 19 to 25. C5 is 0.1 µF (104). C6 and C7 are 100 pF (101).',14)+T(35,h-20,'Knob fully left = tuner. If it works backwards, swap its red and black wires.',14))
def chip2():    # board 2: level shifter in rows 6 to 15, backlight resistor, short links
    x,y=H('e',6); u,v=H('f',15)
    s=R(x-5,y-13,u-x+10,v-y+26,'#1d1d1d','#000',3)+C((x+u)/2,y-10,6,'#555')
    for k,(a,b) in enumerate(zip(['DIR','A1','A2','A3','A4','A5','A6','A7','A8','GND'],['VCC','OE','B1','B2','B3','B4','B5','B6','B7','B8'])):
        p,q=H('e',6+k),H('f',6+k)
        s+=R(p[0]-5,p[1]-5,10,10,'#cfcfcf','#555',1)+R(q[0]-5,q[1]-5,10,10,'#cfcfcf','#555',1)+T(p[0]+8,p[1]+4,a,9,c='#fff')+T(q[0]-8,q[1]+4,b,9,'end',c='#fff')
    s+=T((x+u)/2+3,(y+v)/2,'74LVC245',11,'middle','700','#fff',-90)
    for a,b,c in((('L+',6),('a',6),ORG),(('L-',11),('a',11),BLK),(('L-',12),('a',12),BLK),(('L-',14),('a',13),BLK),(('L+',15),('a',14),ORG),(('L-',16),('a',15),BLK),
                 (('i',6),('i',15),ORG),(('h',7),('h',16),BLK)): s+=W([H(*a),H(*b)],c)
    a,z=H('d',6),H('h',6); s+=W([a,(a[0],a[1]-P),(z[0],a[1]-P),z],ORG)
    a,z=H('d',15),H('g',16); s+=W([a,(a[0],z[1]),z],BLK)
    a,z=H('L-',2),H('g',1); s+=W([a,(a[0]+22,a[1]),(a[0]+22,z[1]),z],BLK)
    a,z=H('L-',24),H('f',24); s+=W([a,(a[0]+22,a[1]),(a[0]+22,z[1]),z],BLK)
    a,z=H('d',2),H('g',2); s+=flat(a,z,'R3')+tag(col['a']+4,BY+3.7*P,'R3 100 Ω')
    (a,b),(c,e)=H('g',6),H('g',7); s+=f'<ellipse cx="{a}" cy="{(b+e)/2}" rx="7.5" ry="14" fill="#e0672f" stroke="#8f3a12" stroke-width="1.5"/>'
    s+=pf(H('g',20),H('g',24))+tag(col['f']-6,BY+27.4*P,'C6 100 pF')
    s+=pf(H('b',7),H('b',11))+tag(col['c']-9,BY+9*P+4,'C7')
    return s+tag(col['g']-15,e+24,'C5')
# ---------- schematic
def gnd(x,y): return L([(x,y),(x,y+14)])+''.join(L([(x-k,y+14+i*6),(x+k,y+14+i*6)]) for i,k in enumerate((14,9,4)))
def v5(x,y): return L([(x,y),(x,y-14)])+L([(x-12,y-14),(x+12,y-14)],w=3)+T(x,y-21,'+5V',14,'middle','700')
def v33(x,y): return v5(x,y).replace('+5V','+3.3V')
def cz2(x,y,n,v): return L([(x,y),(x,y+40)])+L([(x-18,y+40),(x+18,y+40)],w=3)+L([(x-18,y+51),(x+18,y+51)],w=3)+L([(x,y+51),(x,y+80)])+gnd(x,y+80)+T(x+28,y+42,n,16,w='700')+T(x+28,y+61,v,14)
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
    s+=R(700,140,170,460,'#eef8fa','#111',2,2.2)+T(765,300,'Arduino',17,'middle','700')+T(765,321,n,17,'middle','700')+T(765,341,'ATmega328P',12,'middle')
    s+=T(720,120,'U1',16,'middle','700')+T(708,y+5,'A0',14)+T(785,160,'5V',14,'middle')+T(820,590,'GND',14,'middle')+v5(785,140)+gnd(820,600)+T(820,650,'Powered by its USB port',12,'middle',c='#444')
    s+=T(610,y-9,'AUDIO',12,c='#444')
    s+=R(1090,140,190,420,'#fffbea','#111',2,2.2)+T(1280,130,'LCD1',16,'end','700')+T(1215,265,'ST7735',15,'middle','700')+T(1215,284,'1.8" screen',13,'middle')+T(1215,302,'128x160 SPI',12,'middle')
    s+=R(930,160,110,250,'#f3f8ee','#111',2,2.2)+T(925,152,'U2',16,'end','700')+T(985,395,'74LVC245',13,'middle','700')
    for yy,a,k,b in((205,'D13',1,'SCL'),(250,'D11',2,'SDA'),*(((295,'D9',3,'A0'),(340,'D8',4,'RESET')) if nano else ((295,'D8',3,'RESET'),(340,'D9',4,'A0')))):
        s+=T(862,yy+5,a,14,'end')+L([(870,yy),(930,yy)])+T(937,yy+5,f'A{k}',13)+T(1033,yy+5,f'B{k}',13,'end')+L([(1040,yy),(1090,yy)])+T(1098,yy+5,b,14)
    s+=v33(985,160)+T(985,178,'VCC, DIR, A8' if nano else 'VCC, DIR',11,'middle')+gnd(985,410)+T(1003,426,'GND, OE, A5–7' if nano else 'GND, OE, A5–8',11)
    s+=T(862,435,'3V3',14,'end')+L([(870,430),(900,430)])+v33(900,430)+v33(1065,470)+L([(1065,470),(1065,475),(1090,475)])+T(1098,480,'VCC (3.3 V only)',13)
    s+=v33(985,595)+cz2(985,595,'C5','0.1 µF (104)')+T(985,725,'Next to U2',13,'middle',c='#444')
    # C7 joins the clock wire to ground, above the Arduino
    s+=C(890,205,5,'#111')+L([(890,205),(890,68),(850,68),(850,85)])+L([(832,85),(868,85)],w=3)+L([(832,96),(868,96)],w=3)+L([(850,96),(850,106)])+gnd(850,106)
    s+=T(902,80,'C7',16,w='700')+T(902,99,'100 pF (101)',14)+T(902,117,'Right at U2, cleans up the clock',13,c='#444')
    s+=v5(930,520)+rz(930,520,'','R3  100 Ω')+L([(1020,520),(1090,520)])+T(1098,525,'LED+  (backlight)',14)
    for x,nm in((1125,'LED−'),(1185,'CS'),(1245,'GND')): s+=T(x,550,nm,14,'middle')+gnd(x,560)
    s+=v5(365,530)+L([(365,530),(365,545)])+gnd(365,640)
    s+=L([(280,545),(450,545)])+L([(280,640),(450,640)])+C(365,545,5,'#111')+C(365,640,5,'#111')
    for x,n in((280,'C3'),(450,'C4')):
        s+=L([(x,545),(x,587)])+L([(x-18,587),(x+18,587)],w=3)+L([(x-18,598),(x+18,598)],w=3)+L([(x,598),(x,640)])
        s+=T(x+28 if n=='C4' else x-28,589,n,16,'start' if n=='C4' else 'end','700')+T(x+28 if n=='C4' else x-28,608,'0.1 µF (104)',14,'start' if n=='C4' else 'end')
    s+=T(365,690,'Power smoothing, one per rail pair',13,'middle',c='#444')
    s+=T(35,778,'Metronome',18,w='700')
    # knob, amp and mode switch, wired to the left side of the Arduino
    for yy,a in((460,'A1'),(490,'D5'),(515,'D3'),(540,'D4'),(575,'D2')): s+=T(708,yy+5,a,14)
    s+=L([(700,460),(580,460),(580,882),(176,882)])
    s+=v5(160,840)+L([(160,840),(160,850)])+R(148,850,24,64,'#fff','#111',1,2.2)+L([(160,914),(160,922)])+gnd(160,922)+f'<path d="M174,882 l12,-6 v12 z" fill="#111"/>'+T(138,878,'RV1',16,'end','700')+T(138,897,'10 kΩ',14,'end')+T(205,873,'Knob',13,c='#444')
    for y1,x,y2 in((490,600,935),(515,620,895),(540,640,855)): s+=L([(700,y1),(x,y1),(x,y2),(680,y2)])
    s+=L([(700,575),(670,575),(670,605)])+C(670,608,3,'#fff','#111',2)+L([(670,638),(657,611)])+C(670,641,3,'#fff','#111',2)+L([(670,644),(670,650)])+gnd(670,650)
    s+=T(684,630,'SW1',16,w='700')+T(696,680,'(optional) closed: guitar, open: piano',12,c='#444')
    s+=R(680,820,170,150,'#f4effb','#111',2,2.2)+T(675,812,'U3',16,'end','700')+T(772,890,'MAX98357A',14,'middle','700')+T(772,908,'I2S amp',12,'middle')+v5(765,820)+T(765,838,'VIN',13,'middle')+gnd(765,970)+T(765,962,'GND',13,'middle')
    for yy,b in((855,'LRC'),(895,'BCLK'),(935,'DIN')): s+=T(687,yy+5,b,13)
    # C6 hangs from the BCLK wire and crosses DIN without joining it
    s+=C(655,895,5,'#111')+L([(655,895),(655,965)])+L([(637,965),(673,965)],w=3)+L([(637,976),(673,976)],w=3)+L([(655,976),(655,988)])+gnd(655,988)
    s+=T(627,967,'C6',16,'end','700')+T(627,986,'100 pF (101)',14,'end')+T(627,1006,'Right at U3, cleans up the clock',13,'end',c='#444')
    s+=T(842,868,'+',16,'end','700')+T(842,928,'−',16,'end','700')+L([(850,862),(970,862),(970,880)])+L([(850,922),(970,922),(970,905)])+R(958,878,24,30,'#fff','#111',0,2.2)+f'<path d="M982,878 L1010,856 V930 L982,908 Z" fill="#fff" stroke="#111" stroke-width="2.2"/>'+T(1025,888,'LS1',16,w='700')+T(1025,907,'Speaker, 4–8 Ω',14)
    return svg(1330,1030,s)
# ---------- autocorrelation, worked example: the same math as detectPitch() in src/pitch.h, on a made-up note
RATE=16e6/667   # the fastest sample rate
def example():  # returns the samples, the score at each lag, and the chosen peak (lag, height)
    x=[round(62*math.sin(p)+34*math.sin(2*p+.9)+22*math.sin(3*p+2)) for p in(2*math.pi*880*i/RATE for i in range(593))]
    m=int(sum(x)/593); x=[v-m for v in x]; x=[(a+b+c)/3 for a,b,c in zip(x,x[1:],x[2:])]; e=lambda t: sum(v*v for v in x[t:t+512])
    sc={t:sum(a*b for a,b in zip(x[:512],x[t:]))/math.sqrt(e(0)*e(t)) for t in range(7,80)}
    pk=[]
    for t in range(8,79):
        l,c,r=sc[t-1],sc[t],sc[t+1]
        if c>l and c>=r: d=.5*(l-r)/(l-2*c+r); pk.append((t+d,c-.25*(l-r)*d))
    return x,sc,[p for p in pk if p[1]>=.93*max(h for _,h in pk)]
def wave():
    x,sc,pk=example(); INK,INK2,AX,A,B='#191919','#666','#d9d9d9','#257de0','#f47230'
    line=lambda p,c,w=2,dash='': f'<path d="M'+' L'.join(f'{a:.1f},{b:.1f}' for a,b in p)+f'" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="{dash}"/>'
    s=T(30,34,'1. Slide a copy of the sound along itself',17,w='700',c=INK)
    s+=line([(30,56),(58,56)],A)+T(65,61,'recorded sound',13,c=INK2)+line([(185,56),(213,56)],B,2,'6 4')+T(220,61,'the copy, slid along',13,c=INK2)
    for k,(lag,t) in enumerate(((14,'Slid by 14 samples: peaks meet dips'),(27,'Slid by 27 samples: they line up'))):
        X=30+k*440; f=lambda i:X+i*4.2; g=lambda v:150-v*.55
        s+=line([(X,150),(X+400,150)],AX,1)+line([(f(i),g(x[i])) for i in range(96)],A)+line([(f(i),g(x[i+lag])) for i in range(96)],B,2,'6 4')
        s+=T(X,240,t,14,w='700',c=INK)+T(X,259,f'Match: {sc[lag]*100:.0f}%'.replace('-','−'),14,c=INK2)
    s+=T(30,312,'2. Score every distance, and take the first strong peak',17,w='700',c=INK)
    f=lambda t:80+(t-7)*10.6; g=lambda v:440-v*90; best=max(h for _,h in pk)
    for v in(-1,0,1): s+=line([(80,g(v)),(846,g(v))],AX,1)+T(72,g(v)+4,f'{v*100}%'.replace('-','−'),12,'end',c=INK2)
    s+=line([(80,g(.93*best)),(846,g(.93*best))],INK2,1.5,'6 4')+T(846,g(.93*best)+17,'93% of the best match',12,'end',c=INK2)
    s+=line([(f(t),g(v)) for t,v in sc.items()],A)
    for i,(t,h) in enumerate(pk): s+=C(f(t),g(h),6 if i==0 else 5,A if i==0 else '#fff','#fff' if i==0 else A,2)
    (t1,h1),(t2,_)=pk[:2]
    s+=T(f(t1),g(1)-14,f'First strong peak: {t1:.1f} samples = 1 wave',13,'middle','700',INK)+T(f(t2),g(1)-14,f'{t2:.1f} samples = 2 waves: ignored',13,'middle',c=INK2)
    for t in range(10,80,10): s+=T(f(t),552,t,12,'middle',c=INK2)
    s+=T(463,574,'How far the copy was slid, in samples',13,'middle',c=INK2)
    s+=T(30,618,'3. Turn the distance into a frequency',17,w='700',c=INK)+T(30,643,f'{RATE:,.0f} samples per second ÷ {t1:.2f} samples per wave = {RATE/t1:.1f} Hz, which is the note A5 (880 Hz)',15,c=INK)
    return svg(900,662,s)
def flow():     # one pass of loop() in src/main.cpp
    s=''; mid=[]
    def box(x,y,a,b='',f='#f4f7fb'):
        return R(x-68,y-28,136,56,f,'#111',8)+(T(x,y-3,a,13,'middle','700')+T(x,y+15,b,13,'middle',w='700') if b else T(x,y+5,a,13,'middle','700'))
    def arrow(p):
        (a,b),(x,y)=p[-2:]; q=math.atan2(y-b,x-a); h=[(x-9*math.cos(q+k),y-9*math.sin(q+k)) for k in(.45,-.45)]
        return L(p,r=8)+f'<path d="M{x},{y} L{h[0][0]:.1f},{h[0][1]:.1f} L{h[1][0]:.1f},{h[1][1]:.1f} Z" fill="#111"/>'
    X=[270,438,606,774,942]; top,bot=76,226; k=(88,151)
    for x,t in zip(X,(('Record 593','samples'),('Find frequency by','autocorrelation'),('Check the','range'),('Nearest note','and cents'),('Update the','screen'))): s+=box(x,top,*t)
    for a,b in zip(X,X[1:]): s+=arrow([(a+68,top),(b-68,top)])
    s+=box(*k,'Read the knob','on A1','#fff4d6')+arrow([(k[0],123),(k[0],top),(202,top)])+arrow([(k[0],179),(k[0],bot),(202,bot)])
    s+=T(97,64,'fully left',13)+T(97,248,'turned right',13)
    s+=box(270,bot,'Is the beat','due?','#fff4d6')+box(606,200,'Play the click,','move the block')+box(606,272,'Show the speed','if it changed')
    s+=arrow([(338,216),(438,216),(438,200),(538,200)])+arrow([(338,236),(438,236),(438,272),(538,272)])+T(452,192,'yes',13)+T(452,292,'no',13)
    s+=L([(1010,top),(1040,top),(1040,330),(10,330),(10,151)],r=8)+arrow([(10,152),(10,151),(20,151)])+L([(674,200),(1040,200)])+L([(674,272),(1040,272)])
    s+=T(942,30,'Tuner',15,'middle','700')+T(774,192,'Metronome',15,'middle','700')+T(525,322,'and start again',13,'middle')
    return svg(1052,348,s)
import os
D=os.path.dirname(os.path.abspath(__file__))
if __name__=='__main__':
  for f,x in(('uno-breadboard',uno()),('uno-schematic',sch(0)),('nano-breadboard',nano()),('nano-breadboard-button',nano(True)),('nano-schematic',sch(1)),('finding-the-wavelength',wave()),('software-flow',flow())): open(os.path.join(D,f+'.svg'),'w').write(x)
