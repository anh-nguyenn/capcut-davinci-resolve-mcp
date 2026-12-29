"""Theme "signage": airport and station wayfinding. Yellow signs, a split-flap departure board, boarding
passes, luggage tags and passport stamps. Drawn with PIL (no browser needed). Good for travel days,
commutes, "journey" stories and anything told as a trip from A to B.

Options: theme("signage", stops=["HOME", "TRAIN", ...], cols=["TIME", "DESTINATION", "VIA", "REMARKS"])
  stops = the route drawn above every chapter card (the current stop is lit).

Stills (kind: fields; all text looks best in CAPITALS):
  sign   text, icon=talk|info|plane|pa|up|right|None, pos=bc|tl|tr|tc|bl|br|[x, y], y, size, width
         yellow wayfinding sign; the subtitle of this theme
  note   text, color=yellow|red|green, icon, pos (default tl), size, width      small dark information sign
  pa     text, head="PASSENGER ANNOUNCEMENT", color=blue|red, y, size           announcement banner across the top
  flap   cells=[[text, colour], ...], pos, y, cw, ch                             split-flap status strip
  board  title, rows=[[time, destination, via, remark, colour], ...], clock, sub, foot, big=[line, line]
         full-screen departure board (opaque: use with C())
  chap   frm, to, at=<index into stops>, ticket="DAY 1 - LEG 2 OF 5", stub, fields=[[label, value], ...], rot
         boarding pass as a chapter card over footage
  title  big, line, under, y                                                     overhead hanging sign as the main title
  stamp  big, top, bottom, at=[x, y], ink=[r, g, b], rot, size, w, h              passport stamp
  tag    text (newline = next line), at=[x, y], color=white|yellow|red, rot, size      luggage tag label
  card   head, tagline, rows=[[label, item, ...], ...], rot, xy                   a form; an item is "handwriting" or [checked, "text"]
  zones  clocks=[[city, "HH:MM", colour], [city, "HH:MM", colour]], foot, pos, y  two flap clocks (time-zone jokes)
  scan   head, labels=[[x, y, text], ...]                                         scanner frame; pair with the "xray" look
  flat   color=[r, g, b]                                                           plain colour
Animations (anim(name, kind, ...)):
  board      rows, title, clock, sub, hold=1.2          the board flips in row by row (opaque)
  board_end  rows, final=[[remark, colour], ...] (or complete rows), title, title_final, clock, sub, sub_final,
             big=[line, line], foot_final
             the same board, then the remarks flip to their final state and the closing line appears (opaque)
Sound that fits: flaps, flapshort, chime, stamp, whoosh.
"""
import math
import numpy as np
from PIL import Image, ImageDraw
from ._pil import X, Y, SUP, font as _font, new, wrap, shadow, paste_rot
DINB=SUP+"DIN Alternate Bold.ttf"; DINC=SUP+"DIN Condensed Bold.ttf"; MONO=SUP+"Courier New Bold.ttf"; HAND="/System/Library/Fonts/MarkerFelt.ttc"
YEL=(255,204,0); INK=(18,20,24); WHITE=(250,248,240); BOARD=(14,16,20); FLAP=(42,46,55); AMB=(255,200,40); RED=(236,70,62); GRN=(70,208,122); BLUE=(24,84,170); PAPER=(246,241,228); GREY=(150,156,166)
def font(sz,path=DINB,idx=0): return _font(sz,path,idx)
def tw(d,t,f): return d.textlength(t,font=f)
# ---------------- pictograms (drawn, no emoji fonts)
def plane(d,cx,cy,s,fill,ang=0.0):
    """simple top-view aeroplane pointing right (ang degrees counter-clockwise)"""
    pts=[(1.0,0),(0.55,-0.10),(0.12,-0.10),(-0.28,-0.78),(-0.50,-0.78),(-0.22,-0.10),(-0.62,-0.10),(-0.82,-0.36),(-0.98,-0.36),(-0.86,0),
         (-0.98,0.36),(-0.82,0.36),(-0.62,0.10),(-0.22,0.10),(-0.50,0.78),(-0.28,0.78),(0.12,0.10),(0.55,0.10)]
    c,sn=math.cos(math.radians(ang)),math.sin(math.radians(ang))
    d.polygon([(cx+s*(x*c+y*sn),cy+s*(-x*sn+y*c)) for x,y in pts],fill=fill)
def bubble(d,x,y,s,fill):
    d.rounded_rectangle([x,y,x+s,y+s*0.72],radius=s*0.2,fill=fill); d.polygon([(x+s*0.22,y+s*0.66),(x+s*0.22,y+s*0.98),(x+s*0.52,y+s*0.66)],fill=fill)
def arrow(d,cx,cy,s,fill,ang=0):
    pts=[(-0.9,-0.16),(0.25,-0.16),(0.25,-0.55),(1.0,0),(0.25,0.55),(0.25,0.16),(-0.9,0.16)]
    c,sn=math.cos(math.radians(ang)),math.sin(math.radians(ang))
    d.polygon([(cx+s*(x*c+y*sn),cy+s*(-x*sn+y*c)) for x,y in pts],fill=fill)
def megaphone(d,x,y,s,fill):
    d.polygon([(x,y+s*0.36),(x+s*0.30,y+s*0.36),(x+s*0.78,y+s*0.06),(x+s*0.78,y+s*0.94),(x+s*0.30,y+s*0.64),(x,y+s*0.64)],fill=fill)
    for k in (0,1): d.arc([x+s*(0.70+0.14*k),y+s*(0.22-0.10*k),x+s*(1.02+0.26*k),y+s*(0.78+0.10*k)],-50,50,fill=fill,width=max(3,int(s*0.07)))
def info_i(d,x,y,s,fill):
    d.ellipse([x+s*0.40,y+s*0.12,x+s*0.60,y+s*0.32],fill=fill); d.rounded_rectangle([x+s*0.41,y+s*0.40,x+s*0.59,y+s*0.88],radius=s*0.04,fill=fill)
ICONS=dict(talk=lambda d,x,y,s,f: bubble(d,x+s*0.16,y+s*0.20,s*0.68,f), plane=lambda d,x,y,s,f: plane(d,x+s*0.5,y+s*0.5,s*0.36,f,45),
           info=info_i, pa=lambda d,x,y,s,f: megaphone(d,x+s*0.14,y+s*0.18,s*0.62,f),
           up=lambda d,x,y,s,f: arrow(d,x+s*0.5,y+s*0.5,s*0.34,f,90), right=lambda d,x,y,s,f: arrow(d,x+s*0.5,y+s*0.5,s*0.34,f,0))
# ---------------- wayfinding sign captions
def sign_box(lines,f,fg,bg,icon,icon_bg,icon_fg,pad=(30,17),lh=None,radius=14,gap=0):
    tmp=ImageDraw.Draw(Image.new("RGBA",(8,8))); lh=lh or int(f.size*1.16); w=int(max(tmp.textlength(l,font=f) for l in lines))+2*pad[0]; h=lh*len(lines)+2*pad[1]
    iw=h if icon else 0; im=Image.new("RGBA",(w+iw+gap,h),(0,0,0,0)); d=ImageDraw.Draw(im)
    d.rounded_rectangle([0,0,w+iw+gap-1,h-1],radius=radius,fill=bg)
    if icon:
        d.rounded_rectangle([0,0,iw-1,h-1],radius=radius,fill=icon_bg); d.rectangle([iw-radius,0,iw-1,h-1],fill=icon_bg); s=min(iw,92); ICONS[icon](d,(iw-s)/2,(h-s)/2,s,icon_fg)
    for i,l in enumerate(lines): d.text((iw+gap+pad[0],pad[1]+i*lh-int(f.size*0.06)),l,font=f,fill=fg)
    return im
def place(layer,pos,y=None,margin=70):
    im,_=new(); w,h=layer.size
    if pos=="bc": xy=((X-w)//2,(Y-86-h) if y is None else y)
    elif pos=="tl": xy=(margin,margin+10 if y is None else y)
    elif pos=="tr": xy=(X-margin-w,margin+10 if y is None else y)
    elif pos=="tc": xy=((X-w)//2,margin if y is None else y)
    elif pos=="bl": xy=(margin,(Y-86-h) if y is None else y)
    elif pos=="br": xy=(X-margin-w,(Y-86-h) if y is None else y)
    else: xy=(int(pos[0]-w/2),int(pos[1]-h/2))
    im.alpha_composite(layer,(max(0,xy[0]),max(0,xy[1]))); return shadow(im,blur=10,off=(0,6),alpha=0.5)
def k_sign(j):
    lines=wrap(j["text"],j.get("width",40)); f=font(j.get("size",52))
    return place(sign_box(lines,f,INK,YEL+(255,),j.get("icon","talk"),INK+(255,),YEL),j.get("pos","bc"),j.get("y"))
def k_note(j):
    lines=wrap(j["text"],j.get("width",34)); f=font(j.get("size",40)); col=dict(red=RED,green=GRN,yellow=YEL).get(j.get("color"),YEL)
    return place(sign_box(lines,f,WHITE,(22,25,30,238),j.get("icon","info"),col+(255,),INK,pad=(24,14)),j.get("pos","tl"),j.get("y"))
def k_pa(j):
    """public-address banner across the top"""
    red=j.get("color")=="red"; bg=(RED if red else BLUE)+(244,); head=j.get("head","PASSENGER ANNOUNCEMENT"); f1=font(30,DINB); f2=font(j.get("size",50)); lines=wrap(j["text"],j.get("width",52))
    h=44+int(f2.size*1.14)*len(lines)+30; im,d=new(); y0=j.get("y",58); d.rounded_rectangle([60,y0,X-60,y0+h],radius=16,fill=bg)
    d.rounded_rectangle([60,y0,60+h,y0+h],radius=16,fill=YEL+(255,)); d.rectangle([60+h-16,y0,60+h,y0+h],fill=YEL+(255,)); megaphone(d,60+h*0.2,y0+h*0.22,h*0.5,INK)
    d.text((60+h+30,y0+14),head,font=f1,fill=(255,236,150) if not red else (255,240,200))
    for i,l in enumerate(lines): d.text((60+h+30,y0+50+i*int(f2.size*1.14)),l,font=f2,fill=WHITE)
    return shadow(im,blur=10,off=(0,6),alpha=0.5)
# ---------------- split-flap
def flap_cells(d,x,y,text,n=None,cw=40,ch=62,gap=4,f=None,fill=AMB):
    f=f or font(int(ch*0.74)); n=n or len(text); text=text.ljust(n)[:n]
    for i,c in enumerate(text):
        x0=x+i*(cw+gap); d.rounded_rectangle([x0,y,x0+cw,y+ch],radius=5,fill=FLAP)
        if c!=" ":
            w=d.textlength(c,font=f); d.text((x0+(cw-w)/2,y+ch*0.10),c,font=f,fill=fill)
        d.line([(x0,y+ch//2),(x0+cw,y+ch//2)],fill=BOARD,width=2)
    return n*(cw+gap)-gap
def k_flap(j):
    """a small split-flap status strip: cells=[[text,colour?],...]"""
    cw,ch,gap=j.get("cw",44),j.get("ch",66),4; cells=j["cells"]; f=font(int(ch*0.74)); wtot=sum(len(c[0])*(cw+gap)-gap for c in cells)+34*(len(cells)-1)+56
    lay=Image.new("RGBA",(wtot,ch+48),(0,0,0,0)); d=ImageDraw.Draw(lay); d.rounded_rectangle([0,0,wtot-1,ch+47],radius=16,fill=BOARD+(246,)); x=28
    for c in cells:
        col=dict(red=RED,green=GRN,white=WHITE,amber=AMB).get(c[1] if len(c)>1 else "amber",AMB); x+=flap_cells(d,x,24,c[0],cw=cw,ch=ch,gap=gap,f=f,fill=col)+34
    return place(lay,j.get("pos","tc"),j.get("y",64))
BOARD_COLS=[["TIME",5],["DESTINATION",12],["VIA",9],["REMARKS",13]]   # header names can be changed with theme("signage", cols=[...])
def board_image(title,rows,shown=None,clock="",sub="",foot="ALL TIMES LOCAL",big=None):
    """full-screen departure board; rows=[[time,dest,via,remark,colour],...]; shown=per-row list of strings actually displayed (for animation)"""
    im=Image.new("RGB",(X,Y),BOARD); d=ImageDraw.Draw(im)
    for yy in range(0,Y,4): d.line([(0,yy),(X,yy)],fill=(17,19,24))
    d.rectangle([0,0,X,150],fill=(22,25,31)); d.rectangle([0,150,X,156],fill=YEL)
    d.rounded_rectangle([60,34,150,124],radius=12,fill=YEL); plane(d,105,79,34,INK,45)
    d.text((180,22),title,font=font(112,DINC),fill=WHITE)
    if clock: w=d.textlength(clock,font=font(84,DINC)); d.text((X-70-w,16),clock,font=font(84,DINC),fill=AMB)
    if sub: w=d.textlength(sub,font=font(30)); d.text((X-70-w,104),sub,font=font(30),fill=GREY)
    cw,ch,gap,cg=42,74,4,28; x0=(X-(sum(n for _,n in BOARD_COLS)*(cw+gap)-gap*len(BOARD_COLS)+cg*(len(BOARD_COLS)-1)))//2; xs=[]; x=x0
    for name,n in BOARD_COLS: xs.append(x); d.text((x+2,186),name,font=font(28),fill=GREY); x+=n*(cw+gap)-gap+cg
    for r,row in enumerate(rows):
        y=232+r*114; col=dict(red=RED,green=GRN,white=WHITE,amber=AMB).get(row[4] if len(row)>4 else "white",WHITE)
        for c,(name,n) in enumerate(BOARD_COLS):
            t=(shown[r][c] if shown is not None else row[c]); flap_cells(d,xs[c],y,t,n,cw,ch,gap,fill=(AMB if c==0 else (col if c==3 else WHITE)))
    if big:
        y=232+len(rows)*114-8; f=font(84,DINC); w=d.textlength(big[0],font=f); d.text(((X-w)/2,y),big[0],font=f,fill=YEL)
        if len(big)>1: f2=font(40); w=d.textlength(big[1],font=f2); d.text(((X-w)/2,y+86),big[1],font=f2,fill=WHITE)
    if foot and not big: d.text((x0,Y-58),foot,font=font(26),fill=GREY)
    return im
def k_board(j): return board_image(j.get("title","DEPARTURES"),j["rows"],clock=j.get("clock",""),sub=j.get("sub",""),foot=j.get("foot","ALL TIMES LOCAL"),big=j.get("big")).convert("RGBA")
# ---------------- boarding pass (chapter card) + route strip
STOPS=[]      # route shown above chapter cards; set with theme("signage", stops=[...])
def route_strip(d,at,y=74):
    if len(STOPS)<2: return
    x0,x1=250,X-250; d.rounded_rectangle([150,y-44,X-150,y+58],radius=22,fill=(16,18,22,225)); n=len(STOPS)
    for i,s in enumerate(STOPS):
        x=x0+(x1-x0)*i/(n-1)
        if i<n-1:
            xn=x0+(x1-x0)*(i+1)/(n-1); col=YEL if i<at else (90,96,106)
            for k in range(8): d.ellipse([x+(xn-x)*(k+1)/9-3,y-3,x+(xn-x)*(k+1)/9+3,y+3],fill=col)
        col=YEL if i<=at else (120,126,136); d.ellipse([x-9,y-9,x+9,y+9],fill=col)
        if i==at: d.ellipse([x-24,y-24,x+24,y+24],fill=YEL); plane(d,x,y,17,INK,0)
        f=font(24); w=d.textlength(s,font=f); d.text((x-w/2,y+22),s,font=f,fill=WHITE if i==at else (170,176,186))
def k_chap(j):
    im,d=new(); route_strip(d,j.get("at",0))
    W,H=1010,372; ps=Image.new("RGBA",(W,H),(0,0,0,0)); p=ImageDraw.Draw(ps)
    p.rounded_rectangle([0,0,W-1,H-1],radius=28,fill=PAPER+(255,)); p.rounded_rectangle([0,0,W-1,78],radius=28,fill=YEL+(255,)); p.rectangle([0,50,W-1,78],fill=YEL+(255,))
    plane(p,54,39,22,INK,0); p.text((92,13),"BOARDING PASS",font=font(46,DINC),fill=INK); t=j.get("ticket",""); w=p.textlength(t,font=font(34)); p.text((W-250-w,22),t,font=font(34),fill=INK)
    sx=W-218
    for yy in range(8,H-8,18): p.line([(sx,yy),(sx,yy+9)],fill=(150,144,128),width=3)
    for cy in (0,H-1): p.ellipse([sx-16,cy-16,sx+16,cy+16],fill=(0,0,0,0))
    fl=font(24); fb=font(88,DINC); p.text((40,98),"FROM",font=fl,fill=(120,114,100)); p.text((40,122),j["frm"],font=fb,fill=INK)
    wf=p.textlength(j["frm"],font=fb); ax=40+wf+62; plane(p,ax,170,30,(200,60,50),0)
    p.text((ax+62,98),"TO",font=fl,fill=(120,114,100)); p.text((ax+62,122),j["to"],font=fb,fill=INK)
    p.line([(40,236),(sx-36,236)],fill=(200,194,178),width=2); x=40
    for lab,val in j.get("fields",[]):
        p.text((x,250),lab,font=fl,fill=(120,114,100)); fv=font(42); p.text((x,278),val,font=fv,fill=INK); x+=int(max(p.textlength(val,font=fv),p.textlength(lab,font=fl)))+46
    rng=np.random.default_rng(len(j["frm"])*7+len(j["to"])*3+3); bx=sx+40
    while bx<W-40:
        w=int(rng.integers(2,7)); p.rectangle([bx,104,bx+w,270],fill=INK); bx+=w+int(rng.integers(3,8))
    t=j.get("stub",""); w=p.textlength(t,font=font(32)); p.text((sx+(218-w)/2,290),t,font=font(32),fill=INK)
    ps=ps.rotate(j.get("rot",-2.5),resample=Image.BICUBIC,expand=True); lay,_=new(); lay.alpha_composite(ps,(70,Y-ps.size[1]-60)); im.alpha_composite(shadow(lay,blur=16,off=(0,10),alpha=0.6)); return im
def k_title(j):
    """the main title as a hanging overhead sign"""
    im,d=new(); W,H=1240,330; x0=(X-W)//2; y0=j.get("y",250)
    for xr in (x0+150,x0+W-150): d.rectangle([xr-8,0,xr+8,y0+6],fill=(24,27,32,255)); d.rectangle([xr-4,0,xr+4,y0+6],fill=(190,196,206,255))
    lay,dl=new(); dl.rounded_rectangle([x0,y0,x0+W,y0+H],radius=26,fill=YEL+(255,)); dl.rounded_rectangle([x0,y0,x0+H,y0+H],radius=26,fill=INK+(255,)); dl.rectangle([x0+H-26,y0,x0+H,y0+H],fill=INK+(255,))
    plane(dl,x0+H/2,y0+H/2,104,YEL,45)
    dl.text((x0+H+44,y0+8),j["big"],font=font(200,DINC),fill=INK); wb=dl.textlength(j["big"],font=font(200,DINC))
    arrow(dl,x0+H+44+wb+110,y0+112,62,INK,90)
    dl.text((x0+H+48,y0+206),j.get("line",""),font=font(66),fill=INK)
    if j.get("under"): f=font(38); w=dl.textlength(j["under"],font=f); dl.rounded_rectangle([(X-w)/2-28,y0+H+22,(X+w)/2+28,y0+H+84],radius=12,fill=(22,25,30,240)); dl.text(((X-w)/2,y0+H+30),j["under"],font=f,fill=WHITE)
    im.alpha_composite(shadow(lay,blur=18,off=(0,12),alpha=0.6)); return im
# ---------------- passport stamp, luggage tag, forms
def ink_texture(layer,seed=5,strength=0.5):
    a=np.asarray(layer).astype(np.float32); rng=np.random.default_rng(seed); n=rng.random((Y//6+1,X//6+1)); n=np.kron(n,np.ones((6,6)))[:Y,:X]
    n2=rng.random((Y//2+1,X//2+1)); n2=np.kron(n2,np.ones((2,2)))[:Y,:X]; m=np.clip(1-strength*(0.7*(n<0.24)+0.5*(n2<0.16)),0.15,1); a[...,3]*=m; return Image.fromarray(a.astype(np.uint8),"RGBA")
def k_stamp(j):
    col=tuple(j.get("ink",(196,40,56))); cx,cy=j.get("at",(1380,420)); lay,d=new(); W,H=j.get("w",640),j.get("h",360); x0,y0=cx-W/2,cy-H/2
    d.rounded_rectangle([x0,y0,x0+W,y0+H],radius=30,outline=col+(255,),width=12); d.rounded_rectangle([x0+22,y0+22,x0+W-22,y0+H-22],radius=18,outline=col+(255,),width=4)
    f1=font(j.get("size",132),DINC); t=j.get("big","ARRIVED"); w=d.textlength(t,font=f1); d.text((cx-w/2,y0+92),t,font=f1,fill=col+(255,))
    f2=font(40); t=j.get("top",""); w=d.textlength(t,font=f2); d.text((cx-w/2,y0+40),t,font=f2,fill=col+(255,))
    t=j.get("bottom",""); w=d.textlength(t,font=f2); d.text((cx-w/2,y0+H-92),t,font=f2,fill=col+(255,))
    plane(d,x0+78,y0+H-66,26,col+(255,),0); plane(d,x0+W-78,y0+H-66,26,col+(255,),180)
    lay=ink_texture(lay,seed=j.get("seed",5)); im,_=new(); paste_rot(im,lay,j.get("rot",-11),(cx,cy)); return im
def k_tag(j):
    """luggage tag label; at = position of the tag centre"""
    cx,cy=j.get("at",(960,300)); lines=j["text"].split("\n"); f=font(j.get("size",58),DINC); tmp=ImageDraw.Draw(Image.new("RGBA",(8,8))); w=int(max(tmp.textlength(l,font=f) for l in lines))+150; h=int(f.size*1.05)*len(lines)+52
    lay,d=new(); x0,y0=cx-w/2,cy-h/2; col=dict(red=RED,yellow=YEL,white=PAPER).get(j.get("color","white"),PAPER); fg=WHITE if j.get("color")=="red" else INK
    d.polygon([(x0+56,y0),(x0+w,y0),(x0+w,y0+h),(x0+56,y0+h),(x0,y0+h*0.5)],fill=col+(255,)); d.ellipse([x0+34,cy-13,x0+60,cy+13],fill=(40,40,44,255))
    d.line([(x0+46,cy),(x0-70,cy-44)],fill=(230,226,214,255),width=5)
    for i,l in enumerate(lines): d.text((x0+92,y0+20+i*int(f.size*1.05)),l,font=f,fill=fg)
    d.rectangle([x0+92,y0+h-16,x0+w-28,y0+h-10],fill=fg)
    im,_=new(); paste_rot(im,lay,j.get("rot",6),(cx,cy)); return shadow(im,blur=10,off=(0,7),alpha=0.5)
def k_card(j):
    """a (very unofficial) arrival card"""
    W,H=760,620; ps=Image.new("RGBA",(W,H),(0,0,0,0)); p=ImageDraw.Draw(ps); p.rounded_rectangle([0,0,W-1,H-1],radius=18,fill=PAPER+(255,)); p.rectangle([0,0,W-1,96],fill=BLUE+(255,))
    p.text((34,14),j.get("head","ARRIVAL CARD"),font=font(62,DINC),fill=WHITE); t=j.get("tagline","(UNOFFICIAL)"); p.text((W-34-p.textlength(t,font=font(30)),36),t,font=font(30),fill=(200,220,255))
    y=128
    for row in j["rows"]:
        p.text((34,y),row[0],font=font(26),fill=(110,104,92)); y+=34; x=34
        for item in row[1:]:
            if isinstance(item,list):
                p.rounded_rectangle([x,y+6,x+38,y+44],radius=5,outline=INK+(255,),width=3)
                if item[0]: p.line([(x+7,y+26),(x+16,y+38),(x+33,y+10)],fill=(200,40,50,255),width=6,joint="curve")
                p.text((x+52,y),item[1],font=font(40),fill=INK); x+=52+int(p.textlength(item[1],font=font(40)))+40
            else: p.text((x,y-2),item,font=font(46,HAND),fill=(28,44,140)); x+=int(p.textlength(item,font=font(46,HAND)))+40
        y+=58; p.line([(34,y),(W-34,y)],fill=(206,200,184),width=2); y+=18
    ps=ps.rotate(j.get("rot",3),resample=Image.BICUBIC,expand=True); lay,_=new(); xy=j.get("xy",(X-ps.size[0]-70,150)); lay.alpha_composite(ps,xy); return shadow(lay,blur=16,off=(0,10),alpha=0.6)
def k_zones(j):
    """two flap clocks side by side"""
    lay=Image.new("RGBA",(1040,300),(0,0,0,0)); d=ImageDraw.Draw(lay); d.rounded_rectangle([0,0,1039,299],radius=22,fill=BOARD+(246,)); f=font(30)
    for i,(city,t,col) in enumerate(j["clocks"]):
        x=50+i*520; d.text((x,26),city,font=f,fill=GREY); flap_cells(d,x,72,t,cw=78,ch=120,gap=8,f=font(96),fill=dict(amber=AMB,green=GRN,white=WHITE).get(col,AMB))
    if j.get("foot"): t=j["foot"]; w=d.textlength(t,font=font(40)); d.text(((1040-w)/2,222),t,font=font(40),fill=YEL)
    return place(lay,j.get("pos","tc"),j.get("y",70))
def k_scan(j):
    """security scanner frame"""
    im,d=new(); col=(90,255,170,255); m=70; L_=110
    for (x,y,sx,sy) in ((m,m,1,1),(X-m,m,-1,1),(m,Y-m,1,-1),(X-m,Y-m,-1,-1)): d.line([(x,y),(x+sx*L_,y)],fill=col,width=8); d.line([(x,y),(x,y+sy*L_)],fill=col,width=8)
    for yy in range(0,Y,6): d.line([(0,yy),(X,yy)],fill=(0,40,30,26))
    d.rounded_rectangle([m+30,m+24,m+640,m+104],radius=10,fill=(0,0,0,170)); d.text((m+52,m+30),j.get("head","CABIN BAG SCAN"),font=font(58,DINC),fill=col)
    for (x,y,t) in j.get("labels",[]):
        f=font(44,DINC); w=d.textlength(t,font=f); d.rounded_rectangle([x,y,x+w+40,y+62],radius=8,fill=(0,0,0,190),outline=col,width=3); d.text((x+20,y+6),t,font=f,fill=col)
    return im
def k_flat(j): return Image.new("RGBA",(X,Y),tuple(j.get("color",(255,255,255)))+(255,))
KINDS=dict(sign=k_sign,note=k_note,pa=k_pa,flap=k_flap,board=k_board,chap=k_chap,title=k_title,stamp=k_stamp,tag=k_tag,card=k_card,zones=k_zones,scan=k_scan,flat=k_flat)
EXTRA=[dict(name="white",kind="flat")]
def _clean(o):      # the sign typeface lacks a few symbols
    if isinstance(o,str): return o.replace("\u00b7","\u2022").replace("\u2192","to")
    if isinstance(o,list): return [_clean(v) for v in o]
    if isinstance(o,dict): return {k:_clean(v) for k,v in o.items()}
    return o
KINDS={k:(lambda j,_f=f: _f(_clean(j))) for k,f in KINDS.items()}
def setup(options,ctx):
    STOPS[:]=[str(s).upper() for s in options.get("stops",[])]
    for i,name in enumerate(options.get("cols",[])[:4]): BOARD_COLS[i][0]=name
# ---------------- animations
GLY="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
def _flapped(rows,f,start,per_row=17,settle=13,stagger=0.55,rng=None):
    """per-row displayed strings at frame f: characters spin through random glyphs, settling left to right"""
    out=[]
    for r,row in enumerate(rows):
        f0=start+r*per_row; cells=[]
        for c,(name,n) in enumerate(BOARD_COLS):
            t=str(row[c]).ljust(n)[:n]; s=""
            for i,ch in enumerate(t):
                k=sum(m for _,m in BOARD_COLS[:c])+i; done=f0+settle+int(k*stagger)
                if f<f0: s+=" "
                elif f>=done or ch==" ": s+=ch if f>=done else (" " if (f-f0)<2 else GLY[int(rng.integers(len(GLY)))] if rng.random()<0.5 else " ")
                else: s+=GLY[int(rng.integers(len(GLY)))]
            cells.append(s)
        out.append(cells)
    return out
def a_board(j,ctx):
    j=_clean(j); rows=j["rows"]; fps=ctx["fps"]; nf=10+(len(rows)-1)*17+13+int(39*0.55)+int(j.get("hold",1.2)*fps)
    def gen():
        rng=np.random.default_rng(1)
        for f in range(nf):
            im=board_image(j.get("title","DEPARTURES"),rows,shown=_flapped(rows,f,10,rng=rng),clock=j.get("clock",""),sub=j.get("sub",""),foot=j.get("foot","ALL TIMES LOCAL"))
            yield Image.blend(Image.new("RGB",(X,Y),(0,0,0)),im,f/8) if f<8 else im
    return {"frames":gen(),"alpha":False,"meta":{"rows_done":[round((10+r*17+13+39*0.55)/fps,2) for r in range(len(rows))]}}
def a_board_end(j,ctx):
    j=_clean(j); rows=j["rows"]; R=len(rows); fps=ctx["fps"]; t_big=24+R*9+32
    # final rows may be complete rows or just [remark, colour]
    final=[list(f) if len(f)>=4 else list(rows[r][:3])+[f[0]]+list(f[1:2] or rows[r][4:5]) for r,f in enumerate(j["final"])]; nf=t_big+int(j.get("hold",3.8)*fps)
    t1=j.get("title","DEPARTURES"); t2=j.get("title_final","ARRIVALS"); big=j.get("big")
    def gen():
        rng=np.random.default_rng(2)
        for f in range(nf):
            if f<24: sh=[list(r[:4]) for r in rows]; cur=rows
            else:
                sh=_flapped(final,f,24,per_row=9,settle=10,stagger=0.0,rng=rng)
                for r in range(R):
                    for c in range(3): sh[r][c]=final[r][c]
                    if f<24+r*9: sh[r][3]=rows[r][3]
                cur=[final[r] if f>=24+r*9 else rows[r] for r in range(R)]
            late=f>=t_big and big; kw=dict(clock=j.get("clock",""),sub=j.get("sub_final",j.get("sub","")) if f>=24 else j.get("sub",""))
            im=board_image(t2 if f>=24 else t1,cur,shown=sh,foot=j.get("foot_final","ALL TIMES LOCAL") if late else "ALL TIMES LOCAL",big=big if late else None,**kw)
            if late and f<t_big+8: im=Image.blend(board_image(t2,cur,shown=sh,**kw),im,(f-t_big)/8)
            yield im
    return {"frames":gen(),"alpha":False,"meta":{"flip_at":round(24/fps,2),"big_at":round(t_big/fps,2)}}
ANIMS={"board":a_board,"board_end":a_board_end}
