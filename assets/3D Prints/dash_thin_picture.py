# picture of the thin box from the back + side section; argv: tedeutsch.step combo.step board.png out.svg
import sys, html, base64
src=open('dash_thin.py').read(); src=src[:src.index('def overlap(')]
exec(src)
k=5.0; out=[]
def t(x,y,s,sz=20,c='#222',a='start',w='400'): out.append(f'<text x="{x:.0f}" y="{y:.0f}" font-size="{sz}" fill="{c}" text-anchor="{a}" font-weight="{w}" font-family="Helvetica">{html.escape(s)}</text>')
def r(x,y,w,h,f,st='#222',o=1,rx=0): out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{f}" stroke="{st}" fill-opacity="{o}" rx="{rx}"/>')
OX,OY=40,750
X=lambda x:OX+(x+WALL)*k
Y=lambda y:OY-(y+WALL)*k
def R(x0,x1,y0,y1,f,o=1,st='#222'): r(X(x0),Y(y1),(x1-x0)*k,(y1-y0)*k,f,st,o)
t(40,50,'Thin Dash box, seen from the back with the cover off',30,w='700')
t(40,84,'The green board is the real design; the blue board is an outline of your STM32 board.',19,c='#555')
r(X(-WALL),Y(H+WALL),(W+2*WALL)*k,(H+2*WALL)*k,'#3f3f45',rx=12); R(0,W,0,H,'#dcdce1')
for e,a in SLOTS:
    if e=='end': R(-WALL,0,a,a+4,'#7cc4ff',st='none')
    else: R(a,a+4,*((H,H+WALL) if e=='top' else (-WALL,0)),'#7cc4ff',st='none')
R(DX,DX+127,DY,DY+88,'#9db8e8')
b=blocks['Ethernet jack (EST)'][0].bounding_box(); R(b.min.X,b.max.X,b.min.Y,b.max.Y,'#b8b8bf')
img=base64.b64encode(open(sys.argv[3],'rb').read()).decode()
out.append(f'<image x="{X(BX):.1f}" y="{Y(BY+BH):.1f}" width="{BW*k}" height="{BH*k}" preserveAspectRatio="none" href="data:image/png;base64,{img}"/>')
pts=[(U33[0]-17,U33[1]-1.7),(U33[0]-17,YF+10.25),(KX(6.4),YF+10.25),(KX(6.4),YF-10.25),(U33[0]+17,YF-10.25),(U33[0]+17,U33[1]-1.7)]
out.append('<polygon points="'+' '.join(f'{X(a):.0f},{Y(b):.0f}' for a,b in pts)+'" fill="#e0a030" fill-opacity=".6" stroke="#8a5a00"/>')
R(rx0,rx1,KY(51.5),KY(33.5),'#d98a2b',.45,'#8a5a00')
r(X(FX-30),Y(FY+30),60*k,60*k,'#111','#fff',.12); out.append(f'<circle cx="{X(FX)}" cy="{Y(FY)}" r="{28*k}" fill="none" stroke="#fff" stroke-width="3" stroke-dasharray="10 7"/>')
for p in (plug,plug3):
    b=p.bounding_box(); R(b.min.X,b.max.X,b.min.Y,b.max.Y,'#77777d')
R(173,183,H,H+WALL,'#ffffff')
def arrow(x0,y0,x1,y1): out.append(f'<line x1="{X(x0)}" y1="{Y(y0)}" x2="{X(x1)}" y2="{Y(y1)}" stroke="#0a78d6" stroke-width="5" marker-end="url(#m)"/>')
arrow(4,25,34,25); arrow(48,25,88,25); arrow(4,84,30,84); arrow(100,28,140,30)
t(X(12),Y(12),'STM32 board',24,w='700'); t(X(74),Y(66),'L-shaped flex',21,w='700')
t(X(8),Y(31),'cool air in',20,c='#0a5ca8',w='700')
def tag(x,y,s,sz=19):
    w=len(s)*sz*.56+14; r(x-w/2,y-sz,w,sz+8,'#fff','#444',.92,5); t(x,y,s,sz,a='middle',w='700')
tag(X(FX),Y(FY)+95,'fan (sits above the board)'); tag(X(RIB[0]+17),Y(KY(42)),'screen ribbon',17); tag(X(KX(28)),Y(KY(18)),'to STM32'); tag(X(KX(55)),Y(KY(5)),'RPM/speed, fan, car')
tag(X(KX(84)),Y(KY(14)),'fuses'); tag(X(KX(17)),Y(KY(84.5))+38,'spare pins'); t(X(W+WALL)+8,Y(97),'4-pin',20,w='700'); t(X(W+WALL)+8,Y(97)+22,'12 V + CAN',16); t(X(126),Y(H+15),'3-pin: RPM, speed',20,a='end',w='700')
t(X(W/2),Y(-WALL)+34,f'{W+2*WALL:.0f} mm wide (259 with the 4-pin), {H+2*WALL:.0f} mm tall ({plug3.bounding_box().max.Y+WALL:.0f} with the 3-pin), {DEPTH+BACK:.1f} mm deep',22,a='middle')
def side(x0,y0,title,layers,c,q=8):
    x=x0; t(x0,y0-14,title,22,w='700',c=c)
    for n,d,f in layers:
        r(x,y0,d*q,90,f)
        x+=d*q
    return x
x=side(40,870,f'Before: 58 mm deep',[('',4.3,'#ccd'),('',5.7,'#445'),('',3,'#eec'),('',3,'#bbb'),('',20,'#8fc79a'),('',15.6,'#9db8e8'),('',3.4,'#fff'),('',3,'#777')],'#a33')
x=side(620,870,f'Now: {DEPTH+BACK:.1f} mm deep',[('',4.3,'#ccd'),('',5.7,'#445'),('',3,'#eec'),('',2,'#bbb'),('',19.6,'#8fc79a'),('',2,'#777')],'#275')
t(40,990,'driver side is on the left; dark = screen, green = boards',18,c='#555')
open(sys.argv[4],'w').write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 1020" width="1400" height="1020"><defs><marker id="m" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="4" markerHeight="4" orient="auto"><path d="M0 0L10 5L0 10z" fill="#0a78d6"/></marker></defs><rect width="1400" height="1020" fill="#fff"/>{"".join(out)}</svg>')
