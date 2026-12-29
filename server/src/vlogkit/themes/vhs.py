"""Theme "vhs": a home-video camcorder tape. Chunky on-screen display text (drawn at quarter size and
scaled up so every pixel is a hard block, with a little colour fringe), closed captions, blue titler
screens, a cassette label. Drawn with PIL (no browser needed). Good for nostalgic days, last days,
recaps and "found footage" jokes. Pair with the looks tape / tape_gold / tape_night / faded_memory.

Stills (kind: fields):
  cc     text, width=34, case="keep"          closed caption in a black box (CAPITALS unless case="keep"); the subtitle
  stamp  time, date                            amber date/time stamp, bottom left ("PM 4:31", "DEC. 27 2026")
  mode   mode=PLAY|REC|PAUSE|FF|REW|STOP|EJECT, label, right, sub, center, csize, icon_first
         the camcorder status line (top left), optional counter on the right and a centred message
  title  text (newline = next line), over, under, size, y     big rainbow titler text
  chap   text, over="SCENE", under, y                    rainbow scene title, lower left
  menu   head, rows=[...], sel=<index>, y                on-screen menu box, top right
  blue   lines=[[text, size], ...], mode, label, right, foot, bg=[r, g, b]    full blue titler screen (opaque: use with C())
         (sizes in this theme are in tape pixels: the picture is drawn 480 x 270 and scaled up 4x, so a size of 40 is a big headline)
  label  big, small, small2, no, sticker, ink             the cassette with a handwritten label (opaque: use with C())
  frame  (no fields)                                      scan lines, dark corners and head-switching noise at the bottom
  flat   color=[r, g, b]
Always rendered: "vhsframe" (the frame above; lay it over everything with ova("vhsframe", 0, total, role="frame")), "white".
Animations (anim(name, kind)):
  recglitch  12 frames of tracking noise that clears, for the start of each recording (transparent)
  tapebars   noise bars rolling up, 1 s loop, for rewind / fast-forward (transparent)
  pausebar   the jittering bar of a paused tape, 1 s loop (transparent)
  snow       2.5 s of TV snow (opaque)
Sound that fits: tapeclick, static, rewind, beep.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from ._pil import font as _font, wrap
S=4; W,H=480,270
MONO="/System/Library/Fonts/Monaco.ttf"; BOLD="/System/Library/Fonts/Supplemental/Silom.ttf"; MARK="/System/Library/Fonts/MarkerFelt.ttc"
def font(sz,path=MONO,idx=0): return _font(sz,path,idx)
WHITE=(255,255,255,255); AMBER=(255,214,110,255); BLK=(0,0,0,255)
RAINBOW=[(90,230,255),(110,150,255),(230,110,255),(255,100,140),(255,200,80)]
def canvas():
    im=Image.new("RGBA",(W,H),(0,0,0,0)); d=ImageDraw.Draw(im); d.fontmode="1"; return im,d
def tw(d,t,f): return int(round(d.textlength(t,font=f)))
def text(d,x,y,t,f,fill=WHITE,sh=True):
    if sh:
        for dx,dy in ((1,1),(2,2),(1,0),(0,1),(-1,0),(0,-1)): d.text((x+dx,y+dy),t,font=f,fill=BLK)
    d.text((x,y),t,font=f,fill=fill)
def _icon(d,kind,x,y,h,fill):
    w=int(h*0.8)
    def tri(x0,flip=False): d.polygon([(x0,y),(x0,y+h),(x0+w,y+h//2)] if not flip else [(x0+w,y),(x0+w,y+h),(x0,y+h//2)],fill=fill)
    if kind=="PLAY": tri(x); return w
    if kind=="FF": tri(x); tri(x+w+1); return 2*w+1
    if kind=="REW": tri(x,True); tri(x+w+1,True); return 2*w+1
    if kind=="PAUSE": b=max(2,h//3); d.rectangle([x,y,x+b,y+h],fill=fill); d.rectangle([x+b+3,y,x+2*b+3,y+h],fill=fill); return 2*b+3
    if kind=="STOP": d.rectangle([x,y,x+h,y+h],fill=fill); return h
    if kind=="REC": d.ellipse([x,y,x+h,y+h],fill=fill if fill==BLK else (255,48,48,255)); return h
    if kind=="EJECT": d.polygon([(x,y+int(h*0.55)),(x+h,y+int(h*0.55)),(x+h//2,y)],fill=fill); d.rectangle([x,y+int(h*0.72),x+h,y+h],fill=fill); return h
    return 0
def icon(d,kind,x,y,h):
    for dx,dy in ((1,1),(2,2),(-1,0),(0,-1)): _icon(d,kind,x+dx,y+dy,h,BLK)
    return _icon(d,kind,x,y,h,WHITE)
def up(im,fringe=3,blur=0.6):
    big=im.resize((W*S,H*S),Image.NEAREST); a=np.asarray(big).astype(np.float32)/255.0; al=a[...,3]; pm=a[...,:3]*al[...,None]
    sh=lambda x,dx: np.roll(x,dx,axis=1)
    A=np.maximum(np.maximum(sh(al,-fringe),sh(al,fringe)),al)
    rgb=np.stack([sh(pm[...,0],-fringe),pm[...,1],sh(pm[...,2],fringe)],-1)/np.maximum(A[...,None],1e-6)
    res=Image.fromarray((np.dstack([np.clip(rgb,0,1),A])*255+0.5).astype(np.uint8),"RGBA")
    return res.filter(ImageFilter.GaussianBlur(blur)) if blur else res
def rainbow_text(im,x,y,t,f,shadow=3):
    m=Image.new("L",(W,H),0); md=ImageDraw.Draw(m); md.fontmode="1"; md.text((x,y),t,font=f,fill=255); bb=m.getbbox()
    if not bb: return
    g=np.zeros((H,W,4),np.uint8); top,bot=bb[1],bb[3]
    for yy in range(top,bot): g[yy,:,:3]=RAINBOW[min(len(RAINBOW)-1,(yy-top)*len(RAINBOW)//max(1,bot-top))]; g[yy,:,3]=255
    blk=Image.new("RGBA",(W,H),BLK)
    for dx,dy in [(shadow,shadow),(shadow-1,shadow-1),(1,0),(-1,0),(0,1),(0,-1),(1,1)]:
        im.paste(blk,(dx,dy),m)
    im.paste(Image.fromarray(g,"RGBA"),(0,0),m)
# ---------------- kinds
def k_cc(j):
    im,d=canvas(); f=font(12); t=j["text"] if j.get("case")=="keep" else j["text"].upper(); lines=wrap(t,j.get("width",34)); lh=16; y0=H-20-lh*len(lines)
    for i,l in enumerate(lines):
        w=tw(d,l,f); x=(W-w)//2; y=y0+i*lh; d.rectangle([x-5,y-1,x+w+4,y+lh-2],fill=(0,0,0,225)); d.text((x,y+1),l,font=f,fill=WHITE)
    return up(im,fringe=2,blur=0.5)
def k_stamp(j):
    im,d=canvas(); f=font(12); lines=[l for l in (j.get("time"),j.get("date")) if l]; y=H-22-15*len(lines)
    for i,l in enumerate(lines): text(d,24,y+i*15,l,f,fill=AMBER)
    return up(im)
def k_mode(j):
    im,d=canvas(); f=font(16); x=24; y=18; m=j.get("mode"); lab=j.get("label",m)
    if m and j.get("icon_first"): x+=icon(d,m,x,y+3,13)+6
    if lab: text(d,x,y,lab,f); x+=tw(d,lab,f)+6
    if m and not j.get("icon_first"): icon(d,m,x,y+3,13)
    if j.get("right"): t=j["right"]; text(d,W-24-tw(d,t,f),y,t,f)
    if j.get("sub"): text(d,24,y+22,j["sub"],font(12))
    if j.get("center"):
        fc=font(j.get("csize",20)); cl=wrap(j["center"],30)
        for i,l in enumerate(cl): text(d,(W-tw(d,l,fc))//2,116+i*26-13*(len(cl)-1),l,fc)
    return up(im)
def k_title(j):
    im,d=canvas(); f=font(j.get("size",46),BOLD); t=j["text"]; y=j.get("y",96); lines=t.split("\n"); lh=int(j.get("size",46)*1.12)
    for i,l in enumerate(lines): rainbow_text(im,(W-tw(d,l,f))//2,y+i*lh,l,f)
    fs=font(12)
    if j.get("over"): o=j["over"]; text(d,(W-tw(d,o,fs))//2,y-18,o,fs)
    if j.get("under"): u=j["under"]; text(d,(W-tw(d,u,fs))//2,y+lh*len(lines)+8,u,fs)
    return up(im,fringe=4)
def k_chap(j):
    im,d=canvas(); f=font(30,BOLD); fs=font(12); x=24; y=j.get("y",122)
    text(d,x,y-16,j.get("over","SCENE"),fs); rainbow_text(im,x,y,j["text"],f,shadow=2)
    if j.get("under"): text(d,x,y+38,j["under"],fs,fill=AMBER)
    return up(im)
def k_menu(j):
    im,d=canvas(); f=font(12); rows=j["rows"]; w=max([tw(d,r,f) for r in rows]+[tw(d,j["head"],f)])+22; h=24+16*len(rows)+8; x=W-24-w; y=j.get("y",56)
    d.rectangle([x,y,x+w,y+h],fill=(14,26,170,215),outline=WHITE); d.rectangle([x,y,x+w,y+18],fill=WHITE); d.text((x+8,y+2),j["head"],font=f,fill=(14,26,170,255))
    for i,r in enumerate(rows):
        yy=y+25+i*16
        if i==j.get("sel",-1): d.rectangle([x+4,yy-1,x+w-4,yy+13],fill=(255,255,255,255)); d.text((x+10,yy),r,font=f,fill=(14,26,170,255))
        else: d.text((x+10,yy),r,font=f,fill=WHITE)
    return up(im,fringe=2)
def k_blue(j):
    im=Image.new("RGBA",(W,H),tuple(j.get("bg",(18,30,190)))+(255,)); d=ImageDraw.Draw(im); d.fontmode="1"
    lines=j.get("lines",[]); l_h=lambda z: z+10; tot=sum(l_h(l[1]) for l in lines); y=(H-tot)//2+j.get("dy",0)
    for t,sz in lines:
        f=font(sz,BOLD if sz>=24 else MONO)
        while sz>8 and tw(d,t,f)>W-40: sz-=2; f=font(sz,BOLD if sz>=24 else MONO)      # shrink to fit the screen
        d.text(((W-tw(d,t,f))//2,y),t,font=f,fill=WHITE); y+=l_h(sz)
    if j.get("mode"):
        f=font(16); m=j["mode"]; d.text((24,18),j.get("label",m),font=f,fill=WHITE); _icon(d,m,24+tw(d,j.get("label",m),f)+6,21,13,WHITE)
    if j.get("right"): f=font(16); d.text((W-24-tw(d,j["right"],f),18),j["right"],font=f,fill=WHITE)
    if j.get("foot"): f=font(12); d.text(((W-tw(d,j["foot"],f))//2,H-34),j["foot"],font=f,fill=WHITE)
    big=up(im,fringe=2,blur=0.6); big.putalpha(255); return big
def k_label(j):
    X,Y=1920,1080; im=Image.new("RGBA",(X,Y),(22,22,25,255)); d=ImageDraw.Draw(im)
    for y in range(0,Y,7): d.line([(0,y),(X,y)],fill=(30,30,34,255))
    d.rounded_rectangle([150,150,1770,930],radius=26,fill=(14,14,16,255),outline=(48,48,52,255),width=3)
    for cx in (560,1360): d.ellipse([cx-120,640,cx+120,880],fill=(8,8,9,255),outline=(60,60,64,255),width=4); d.ellipse([cx-46,714,cx+46,806],fill=(200,200,196,255))
    lab=[230,205,1690,620]; d.rounded_rectangle(lab,radius=14,fill=(240,234,216,255))
    for i,c in enumerate([(226,74,52),(242,150,46),(246,206,70),(70,160,120),(44,104,186),(120,76,160)]): d.rectangle([lab[0],lab[1]+14+i*11,lab[2],lab[1]+14+i*11+9],fill=c+(255,))
    fp=font(22); d.text((lab[0]+34,lab[1]+96),"VIDEO CASSETTE     T-120     SP [x]   LP [ ]   EP [ ]",font=fp,fill=(120,116,104,255))
    d.text((lab[2]-250,lab[1]+96),"No. "+str(j.get("no","1")),font=fp,fill=(120,116,104,255))
    for yy in (lab[1]+250,lab[1]+335,lab[1]+395): d.line([(lab[0]+34,yy),(lab[2]-34,yy)],fill=(170,180,196,255),width=2)
    hand=Image.new("RGBA",(X,Y),(0,0,0,0)); hd=ImageDraw.Draw(hand); ink=tuple(j.get("ink",(28,38,120)))+(255,)
    hd.text((lab[0]+60,lab[1]+128),j["big"],font=font(124,MARK),fill=ink)
    hd.text((lab[0]+64,lab[1]+268),j.get("small",""),font=font(62,MARK),fill=ink)
    hd.text((lab[0]+64,lab[1]+338),j.get("small2",""),font=font(50,MARK),fill=(180,40,60,255))
    im.alpha_composite(hand.rotate(1.2,resample=Image.BICUBIC,center=(960,400)))
    if j.get("sticker"):
        st=Image.new("RGBA",(520,240),(0,0,0,0)); sd=ImageDraw.Draw(st); sd.rounded_rectangle([0,0,519,239],radius=30,fill=(250,224,40,255),outline=(20,20,20,255),width=5)
        ls=j["sticker"].split("\n"); fb=font(58,BOLD)
        for i,l in enumerate(ls): sd.text(((520-sd.textlength(l,font=fb))/2,40+i*84-42*(len(ls)-2)),l,font=fb,fill=(20,20,20,255))
        st=st.rotate(-8,resample=Image.BICUBIC,expand=True); im.alpha_composite(st,(1180,600))
    a=np.asarray(im).astype(np.float32); yy,xx=np.mgrid[0:Y,0:X]; v=1-0.42*np.clip((((xx-X/2)/(X/2))**2+((yy-Y/2)/(Y/2))**2)-0.35,0,1); a[...,:3]*=v[...,None]
    return Image.fromarray(a.astype(np.uint8),"RGBA")
def k_frame(j):
    X,Y=1920,1080; rng=np.random.default_rng(6); a=np.zeros((Y,X,4),np.float32)
    yy,xx=np.mgrid[0:Y,0:X]; al=np.where((yy%4)>=2,0.13,0.0)
    al=np.maximum(al,0.5*np.clip((((xx-X/2)/(X/2))**2*0.8+((yy-Y/2)/(Y/2))**2)-0.62,0,1))
    a[...,3]=al
    band=slice(Y-14,Y); n=np.repeat(np.repeat(rng.random((4,X//8+1)),4,axis=0)[:14],8,axis=1)[:, :X]
    a[band,:,0]=a[band,:,1]=a[band,:,2]=n; a[band,:,3]=0.55+0.4*(n>0.6)
    return Image.fromarray((np.clip(a,0,1)*255).astype(np.uint8),"RGBA")
def k_flat(j): return Image.new("RGBA",(1920,1080),tuple(j.get("color",(255,255,255)))+(255,))
KINDS=dict(cc=k_cc,stamp=k_stamp,mode=k_mode,title=k_title,chap=k_chap,menu=k_menu,blue=k_blue,label=k_label,frame=k_frame,flat=k_flat)
EXTRA=[dict(name="vhsframe",kind="frame"),dict(name="white",kind="flat")]
# ---------------- animations
X,Y=1920,1080
def _snow(rng,bw=6,bh=6,stretch=1):
    n=rng.random((Y//bh+1,X//(bw*stretch)+1)); return np.repeat(np.repeat(n,bh,axis=0),bw*stretch,axis=1)[:Y,:X]
def _rgba(gray,alpha): return Image.fromarray((np.dstack([gray,gray,gray,alpha]).clip(0,1)*255).astype(np.uint8),"RGBA")
def _band(y0,h,soft=10):
    yy=np.arange(Y)[:,None].astype(np.float32); d=np.minimum(yy-y0,y0+h-yy); return np.clip(d/soft,0,1)*np.ones((1,X),np.float32)
def a_recglitch(j,ctx):
    def gen():
        rng=np.random.default_rng(66)
        for f in range(12):
            if f<3:
                g=_snow(rng,8,4,3)*0.85+0.1; a=np.full((Y,X),0.96-0.1*f,np.float32); a*=(0.75+0.25*(_snow(rng,8,12,40)>0.3))
            else:
                t=(f-3)/8.0; g=_snow(rng,8,4,4)*0.9+0.1; a=_band(360+t*760,170-90*t,14)*(0.9-0.55*t)
                a=np.maximum(a,_band(1040,60,6)*0.6); a*=(0.55+0.45*(_snow(rng,8,4,6)>0.25))
                for _k in range(3):
                    ly=int(rng.integers(40,1000)); a[ly:ly+4,:]=np.maximum(a[ly:ly+4,:],0.5*(1-t))
            yield _rgba(g,a)
    return {"frames":gen(),"alpha":True}
def a_tapebars(j,ctx):
    nf=int(j.get("frames",30)); passes=(1,2,1); heights=(58,34,46); starts=(160,520,900); amax=j.get("amax",0.8)
    def gen():
        rng=np.random.default_rng(67)
        for f in range(nf):
            g=_snow(rng,8,2,10)*0.8+0.2; a=np.zeros((Y,X),np.float32)
            for p,h,s in zip(passes,heights,starts):
                y0=(s-p*Y*f/nf)%Y
                for yy in (y0,y0-Y,y0+Y): a=np.maximum(a,_band(yy,h,8)*amax)
            a*=(0.45+0.55*(_snow(rng,8,2,5)>0.3)); a=np.maximum(a,0.10*(_snow(rng,1,3,X)>0.82)); yield _rgba(g,a)
    return {"frames":gen(),"alpha":True}
def a_pausebar(j,ctx):
    nf=int(j.get("frames",30))
    def gen():
        rng=np.random.default_rng(68)
        for f in range(nf):
            g=_snow(rng,8,2,8)*0.8+0.2; y0=806+6*np.sin(f/nf*2*np.pi*3)+rng.integers(-3,4); a=_band(y0,46,6)*0.85*(0.5+0.5*(_snow(rng,8,2,5)>0.3))
            a=np.maximum(a,_band(1052,40,5)*0.7*(_snow(rng,8,2,4)>0.3)); yield _rgba(g,a)
    return {"frames":gen(),"alpha":True}
def a_snow(j,ctx):
    nf=int(j.get("frames",75))
    def gen():
        rng=np.random.default_rng(69)
        for f in range(nf):
            g=_snow(rng,6,6,1); g=g*0.85+0.08+0.07*np.sin(np.arange(Y)[:,None]/37.0+f*0.9); yield Image.fromarray((np.dstack([g,g,g]).clip(0,1)*255).astype(np.uint8),"RGB")
    return {"frames":gen(),"alpha":False}
ANIMS={"recglitch":a_recglitch,"tapebars":a_tapebars,"pausebar":a_pausebar,"snow":a_snow}
