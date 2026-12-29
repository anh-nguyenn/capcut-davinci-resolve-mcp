"""Theme "storybook": a small film in parts. Flat cream-and-red cards with a double frame, yellow cinema
subtitles, bookplate labels, postcards, split screens, a typewriter opening and an end-credits roll.
Drawn with headless Chrome (needs Google Chrome). Good for holidays, celebrations and days told as a
story with chapters. Pair with the looks pastel_day / amber_room / peach_street / warm_night / sepia.

Options: theme("storybook", native_font='"Ayuthaya","Thonburi"')   font stack for lines in a local script.
In any text, [[words]] are set in italics.

Stills (kind: fields):
  sub    text, who, bottom, fs                yellow cinema subtitle; who = small speaker label above it
  plate  text, small, x, y, anchor=tl|c       bookplate label for place and time
  fig    num="FIG. 1", text, x, y, rot         small exhibit label
  card   part, title, sub, bg, fg, ac, th, foot, ty, ts      chapter card (opaque: use with C())
         colours by name: cream paper red green gold ink pink mustard teal blue; th = a line in local script
  title  line1, line2, date, script, native, foot, trees=True, s1, s2     the main title card (opaque)
  inter  text, bg, fg, fs                      typewriter intertitle (opaque)
  split  np=3, labels=[[num, text], ...], m, g cream frame with np transparent panels (put picture layers behind it)
  post   rect=[x, y, w, h], text, stamp=[word, value], postmark=[place, date, year], bg, rot, ty, fs
         postcard (opaque); fill the photo window `rect` with a picture layer using place(rect)
  tally  head, rows=[[label, value], ...]      small running ledger, top right
  cover  rects=[[x, y, w, h], ...]             cream covers (hide split-screen panels until revealed)
  vign   text                                   old-photograph vignette, for sepia "archive" passages
  flat   bg                                     plain colour
  raw    html                                   your own HTML
Always rendered: "white".
Animations (anim(name, kind, ...)):
  typewriter  lines=[...], cps=15              lines typed on a dark card (opaque); returns keys=[times of each key press],
                                               line_ends=[...] so key sounds can be placed: sfx("key1", at=start + t)
  credits     items=[...], dur=34, hold=3.4, window="LABEL" or None
              end-credits roll (opaque). items: ["h", text] heading, ["s", text] script line, ["hd", text] section,
              ["it", text] italic line, ["row", left, right] dotted row, ["th", text] local-script line, ["gap", pixels].
              The last block (after a gap of 300+) stops in the middle. With window, a framed window on the right is
              left for outtakes: returns win=[x, y, w, h] for place().
Sound that fits: key1 key2 key3, carriage, page, ding.
"""
import html
CREAM="#F4EBD9"; PAPER="#EFE3CC"; RED="#A8322D"; GREEN="#1F4D3A"; GOLD="#D4A24C"; INK="#2B1D16"; PINK="#E9BFC0"; MUSTARD="#DDAA3C"; TEAL="#2C6B6F"; BLUE="#22486B"
COL=dict(cream=CREAM,paper=PAPER,red=RED,green=GREEN,gold=GOLD,ink=INK,pink=PINK,mustard=MUSTARD,teal=TEAL,blue=BLUE)
CSS="""
.fu{font-family:"Futura";font-weight:500}.fub{font-family:"Futura";font-weight:700}
.bk{font-family:"Baskerville";font-style:italic}.tw{font-family:"American Typewriter"}
.th{font-family:NATIVEFONT;letter-spacing:0 !important}.sc{font-family:"Snell Roundhand";font-weight:700}
.sub{left:0;right:0;bottom:86px;text-align:center;padding:0 230px;font-family:"Futura";font-weight:500;font-size:54px;line-height:1.24;color:#FFD84A;-webkit-text-stroke:5px rgba(20,12,6,.78);paint-order:stroke fill;text-shadow:0 3px 0 rgba(0,0,0,.85),0 0 10px rgba(0,0,0,.85),0 0 26px rgba(0,0,0,.65),0 0 46px rgba(0,0,0,.4);letter-spacing:.6px}
.sub .who{display:block;font-size:27px;letter-spacing:7px;color:#fff;margin-bottom:6px;-webkit-text-stroke:4px rgba(20,12,6,.78)}
.sub i{font-family:"Baskerville";font-style:italic;font-weight:600;font-size:1.14em;letter-spacing:.2px}
.frame{left:40px;top:40px;right:40px;bottom:40px;border:3px solid var(--l);}
.frame:after{content:"";position:absolute;left:10px;top:10px;right:10px;bottom:10px;border:1.5px solid var(--l)}
.ctr{left:0;right:0;text-align:center}
.plate{display:inline-block;background:VCREAM;color:VINK;border:2.5px solid VINK;outline:1.5px solid VINK;outline-offset:-9px;padding:17px 34px 15px;font-family:"Futura";font-weight:500;font-size:37px;letter-spacing:6px;white-space:nowrap;box-shadow:0 6px 18px rgba(0,0,0,.28)}
.plate small{display:block;font-family:"Baskerville";font-style:italic;font-size:33px;letter-spacing:.5px;margin-top:4px;color:VRED}
.fig{display:inline-block;background:VCREAM;color:VINK;padding:8px 18px 7px;font-family:"Futura";font-weight:500;font-size:31px;letter-spacing:4px;white-space:nowrap;box-shadow:0 4px 12px rgba(0,0,0,.3)}
.fig i{font-family:"Baskerville";font-style:italic;font-size:35px;letter-spacing:.3px;margin-left:10px}
.bar{background:VCREAM}
""".replace("VCREAM",CREAM).replace("VINK",INK).replace("VRED",RED)
_CSS=CSS; CSS=_CSS.replace("NATIVEFONT",'"Ayuthaya","Thonburi"')
def setup(options,ctx):
    global CSS
    CSS=_CSS.replace("NATIVEFONT",options.get("native_font",'"Ayuthaya","Thonburi"'))
E=lambda s: html.escape(str(s)).replace("\n","<br>").replace("[[","<i>").replace("]]","</i>")
def tree(x,y,s=1.0,c=GREEN,star=GOLD):
    t=f'<div class="abs" style="left:{x}px;top:{y}px;transform:scale({s});transform-origin:0 0">'
    for i,(w,h,top) in enumerate(((46,44,0),(70,52,28),(96,60,62))):
        t+=f'<div class="abs" style="left:{-w/2}px;top:{top}px;width:0;height:0;border-left:{w/2}px solid transparent;border-right:{w/2}px solid transparent;border-bottom:{h}px solid {c}"></div>'
    t+=f'<div class="abs" style="left:-7px;top:122px;width:14px;height:20px;background:{INK}"></div><div class="abs fub" style="left:-14px;top:-30px;font-size:30px;color:{star}">✦</div></div>'
    return t
def body(j):
    k=j["kind"]
    if k=="sub":      # yellow cinema subtitle; who = small speaker label
        who=f'<span class="who">{E(j["who"])}</span>' if j.get("who") else ""
        return f'<div class="abs sub" style="bottom:{j.get("bottom",86)}px;font-size:{j.get("fs",54)}px">{who}{E(j["text"])}</div>'
    if k=="plate":    # bookplate label: place / time
        x=j.get("x",72); y=j.get("y",64); sm=f'<small>{E(j["small"])}</small>' if j.get("small") else ""
        pos=f'left:{x}px;top:{y}px' if j.get("anchor","tl")=="tl" else f'left:{x}px;top:{y}px;transform:translate(-50%,-50%)'
        return f'<div class="abs" style="{pos}"><div class="plate">{E(j["text"])}{sm}</div></div>'
    if k=="fig":      # small exhibit label
        x=j.get("x",960); y=j.get("y",960)
        it=f'<i>{E(j["text"])}</i>' if j.get("text") else ""
        return f'<div class="abs" style="left:{x}px;top:{y}px;transform:translate(-50%,-50%) rotate({j.get("rot",0)}deg)"><div class="fig">{E(j.get("num","FIG. 1"))}{it}</div></div>'
    if k=="card":     # opaque chapter card
        bg=COL[j.get("bg","red")]; fg=COL[j.get("fg","cream")]; ac=COL[j.get("ac","gold")]
        s=f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:{bg}"></div><div class="abs frame" style="--l:{fg}"></div>'
        s+=f'<div class="abs ctr fu" style="top:236px;font-size:40px;letter-spacing:18px;padding-left:18px;color:{ac}">{E(j["part"])}</div>'
        s+=f'<div class="abs ctr fub" style="top:{j.get("ty",330)}px;font-size:{j.get("ts",118)}px;letter-spacing:6px;line-height:1.08;color:{fg}">{E(j["title"])}</div>'
        y2=j.get("ty",330)+j.get("ts",118)*1.08*(1+j["title"].count("\n"))+34
        s+=f'<div class="abs" style="left:860px;width:200px;top:{y2}px;height:3px;background:{ac}"></div><div class="abs ctr fub" style="top:{y2-21}px;font-size:26px;color:{ac}"><span style="background:{bg};padding:0 14px">✦</span></div>'
        s+=f'<div class="abs ctr bk" style="top:{y2+34}px;font-size:50px;color:{fg};padding:0 300px;line-height:1.2">{E(j["sub"])}</div>'
        if j.get("th"): s+=f'<div class="abs ctr th" style="bottom:118px;font-size:34px;color:{ac};letter-spacing:2px">{E(j["th"])}</div>'
        if j.get("foot"): s+=f'<div class="abs ctr fu" style="bottom:74px;font-size:24px;letter-spacing:9px;color:{fg};opacity:.85">{E(j["foot"])}</div>'
        return s
    if k=="title":    # main title card (opaque)
        s=f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:{CREAM}"></div><div class="abs frame" style="--l:{RED}"></div>'
        if j.get("trees"): s+=tree(190,640,1.5)+tree(1730,640,1.5)+tree(300,760,0.9,"#2F6B52")+tree(1620,760,0.9,"#2F6B52")
        if j.get("date"): s+=f'<div class="abs ctr fu" style="top:190px;font-size:34px;letter-spacing:16px;padding-left:16px;color:{GREEN}">{E(j["date"])}</div>'
        s+=f'<div class="abs ctr fub" style="top:270px;font-size:{j.get("s1",128)}px;letter-spacing:8px;color:{RED};line-height:1.05">{E(j["line1"])}</div>'
        if j.get("line2"): s+=f'<div class="abs ctr fub" style="top:420px;font-size:{j.get("s2",176)}px;letter-spacing:14px;padding-left:14px;color:{GREEN};line-height:1.05">{E(j["line2"])}</div>'
        if j.get("script"): s+=f'<div class="abs ctr sc" style="top:640px;font-size:74px;color:{INK}">{E(j["script"])}</div>'
        if j.get("native"): s+=f'<div class="abs ctr th" style="top:790px;font-size:40px;color:{RED};letter-spacing:3px">{E(j["native"])}</div>'
        if j.get("foot"): s+=f'<div class="abs ctr fu" style="bottom:96px;font-size:24px;letter-spacing:10px;color:{INK};opacity:.8">{E(j["foot"])}</div>'
        return s
    if k=="inter":    # narrator intertitle, opaque
        bg=COL[j.get("bg","ink")]; fg=COL[j.get("fg","cream")]
        return (f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:{bg}"></div><div class="abs frame" style="--l:{fg};opacity:.55"></div>'
                f'<div class="abs ctr tw" style="top:50%;transform:translateY(-50%);font-size:{j.get("fs",62)}px;line-height:1.5;color:{fg};padding:0 260px">{E(j["text"])}</div>')
    if k=="split":    # frame for n vertical panels (transparent windows)
        n=j.get("np",3); m=j.get("m",30); g=j.get("g",15); w=(1920-2*m-(n-1)*g)/n; s=""
        for (l,t,ww,hh) in [(0,0,1920,m),(0,1080-m,1920,m),(0,0,m,1080),(1920-m,0,m,1080)]+[(m+(i+1)*w+i*g,0,g,1080) for i in range(n-1)]:
            s+=f'<div class="abs bar" style="left:{l}px;top:{t}px;width:{ww}px;height:{hh}px"></div>'
        for i,lab in enumerate(j.get("labels",[])):
            if lab: s+=f'<div class="abs" style="left:{m+i*(w+g)+w/2}px;top:{1080-m-62}px;transform:translate(-50%,-50%)"><div class="fig">{E(lab[0])}<i>{E(lab[1])}</i></div></div>'
        return s
    if k=="post":     # postcard background (opaque): photo window is filled by a picture layer
        x,y,w,h=j["rect"]; rot=j.get("rot",-2.5); b=22; st=(list(j.get("stamp",[]))+["",""])[:2]; pm=(list(j.get("postmark",[]))+["","",""])[:3]
        s=f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:{COL[j.get("bg","green")]}"></div>'
        s+=f'<div class="abs" style="left:70px;top:70px;right:70px;bottom:70px;background:{PAPER};box-shadow:0 18px 50px rgba(0,0,0,.45)"></div>'
        s+=f'<div class="abs" style="left:{x-b}px;top:{y-b}px;width:{w+2*b}px;height:{h+2*b+0}px;background:#fff;box-shadow:0 10px 30px rgba(0,0,0,.35);transform:rotate({rot}deg)"></div>'
        rx=x+w+90
        s+=f'<div class="abs" style="left:{rx-40}px;top:150px;width:2px;height:780px;background:rgba(43,29,22,.35)"></div>'
        s+=f'<div class="abs fu" style="left:{rx}px;top:150px;font-size:24px;letter-spacing:8px;color:{INK};opacity:.7">POST CARD</div>'
        s+=f'<div class="abs" style="right:130px;top:130px;width:150px;height:180px;border:3px solid {RED};transform:rotate(3deg)"><div class="abs ctr fub" style="top:24px;font-size:58px;color:{RED}">✦</div><div class="abs ctr fu" style="top:104px;font-size:19px;letter-spacing:4px;color:{RED}">{E(st[0])}</div><div class="abs ctr fub" style="top:132px;font-size:26px;color:{RED}">{E(st[1])}</div></div>'
        s+=f'<div class="abs" style="right:250px;top:230px;width:190px;height:190px;border:3px solid rgba(43,29,22,.55);border-radius:50%;transform:rotate(-14deg)"><div class="abs ctr fu" style="top:40px;font-size:19px;letter-spacing:4px;color:rgba(43,29,22,.7)">{E(pm[0])}</div><div class="abs ctr fub" style="top:74px;font-size:30px;color:rgba(43,29,22,.75)">{E(pm[1])}</div><div class="abs ctr fu" style="top:116px;font-size:19px;letter-spacing:4px;color:rgba(43,29,22,.7)">{E(pm[2])}</div></div>'
        s+=f'<div class="abs sc" style="left:{rx}px;top:{j.get("ty",470)}px;width:{1920-rx-140}px;font-size:{j.get("fs",62)}px;line-height:1.5;color:{BLUE};transform:rotate(-1.5deg)">{E(j["text"])}</div>'
        for i in range(3): s+=f'<div class="abs" style="left:{rx}px;right:140px;top:{820+i*52}px;height:2px;background:rgba(43,29,22,.3)"></div>'
        return s
    if k=="tally":    # small running ledger, top right
        rows="".join(f'<tr><td style="padding:3px 26px 3px 0;letter-spacing:4px">{E(a)}</td><td style="text-align:right;font-family:Futura;font-weight:700">{E(b)}</td></tr>' for a,b in j["rows"])
        return f'<div class="abs" style="right:70px;top:62px;background:{CREAM};color:{INK};border:2.5px solid {INK};padding:16px 26px;box-shadow:0 6px 18px rgba(0,0,0,.28)"><div class="fu" style="font-size:20px;letter-spacing:8px;color:{RED};margin-bottom:6px">{E(j.get("head","THE LEDGER"))}</div><table class="fu" style="font-size:32px;border-collapse:collapse">{rows}</table></div>'
    if k=="cover":    # cream cover over rects (split-screen panels not yet revealed)
        return "".join(f'<div class="abs bar" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"></div>' for x,y,w,h in j["rects"])
    if k=="flat":     # plain opaque colour
        return f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:{COL[j.get("bg","cream")]}"></div>'
    if k=="vign":     # old-photograph vignette with rounded corners and a small caption, over sepia footage
        cap=f'<div class="abs fu" style="right:70px;top:58px;font-size:22px;letter-spacing:8px;color:rgba(244,235,217,.85)">{E(j["text"])}</div>' if j.get("text") else ""
        return ('<div class="abs" style="left:0;top:0;right:0;bottom:0;background:radial-gradient(ellipse at center, rgba(30,18,8,0) 52%, rgba(30,18,8,.55) 100%)"></div>'
                '<div class="abs" style="left:26px;top:26px;right:26px;bottom:26px;border:3px solid rgba(244,235,217,.75);border-radius:26px;box-shadow:0 0 0 60px rgba(20,12,6,.85)"></div>'+cap)
    if k=="raw": return j["html"]
    raise SystemExit("kind? "+k)


EXTRA=[{"name":"white","kind":"raw","html":'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:#fff"></div>'}]
# ---------------- animations
from PIL import Image, ImageDraw
from ._pil import font as _font, SUP
_INK=(43,29,22); _CREAM=(244,235,217); _GOLD=(212,162,76); _GREEN=(31,77,58)
def a_typewriter(j,ctx):
    FPS=ctx["fps"]; font=_font(j.get("size",70),SUP+"AmericanTypewriter.ttc",0); lines=j["lines"]; cps=float(j.get("cps",15.0))
    x0=j.get("x",430); lh=112; y0=540-lh*len(lines)//2-10; events=[]; t=0.7; keys=[]
    for li,ln in enumerate(lines):
        for ci in range(len(ln)):
            events.append((t,li,ci+1))
            if ln[ci]!=" ": keys.append(round(t,3))
            t+=1.0/cps*(1.6 if ln[ci] in ".,:" else 1.0)
        t+=0.5
    nfr=int((t+j.get("hold",1.3))*FPS)
    def gen():
        state=[0]*len(lines); ei=0
        for f in range(nfr):
            tt=f/FPS
            while ei<len(events) and events[ei][0]<=tt: state[events[ei][1]]=events[ei][2]; ei+=1
            im=Image.new("RGB",(1920,1080),_INK); d=ImageDraw.Draw(im); d.rectangle([40,40,1880,1040],outline=(90,74,62),width=2); cur=None
            for li,ln in enumerate(lines):
                txt=ln[:state[li]]
                if txt: d.text((x0,y0+li*lh),txt,font=font,fill=_CREAM)
                if state[li]>0 and (li==len(lines)-1 or state[li+1]==0): cur=(x0+d.textlength(txt,font=font)+6,y0+li*lh)
            if cur is None: cur=(x0,y0)
            if int(tt*2.5)%2==0 or (ei<len(events) and events[ei][0]-tt<0.12): d.rectangle([cur[0],cur[1]+8,cur[0]+34,cur[1]+78],fill=_GOLD)
            yield im
    return {"frames":gen(),"alpha":False,"meta":{"keys":keys,"line_ends":[round(e[0],3) for e in events if e[2]==len(lines[e[1]])]}}
def a_credits(j,ctx):
    FPS=ctx["fps"]; Wd=980; rows=""; dur=float(j.get("dur",34.0)); hold=float(j.get("hold",3.4)); label=j.get("window")
    for it in j["items"]:
        k=it[0]
        if k=="gap": rows+=f'<div style="height:{it[1]}px"></div>'
        elif k=="h": rows+=f'<div style="font:700 62px Futura;letter-spacing:6px;color:#F4EBD9;text-align:center;line-height:1.2">{E(it[1])}</div>'
        elif k=="s": rows+=f'<div style="font:700 52px \'Snell Roundhand\';color:#D4A24C;text-align:center;margin-top:8px">{E(it[1])}</div>'
        elif k=="hd": rows+=f'<div style="font:500 34px Futura;letter-spacing:16px;color:#D4A24C;text-align:center">{E(it[1])}</div>'
        elif k=="it": rows+=f'<div style="font:italic 38px Baskerville;color:#F4EBD9;text-align:center;line-height:1.35">{E(it[1])}</div>'
        elif k=="th": rows+=f'<div class="th" style="font-size:46px;color:#D4A24C;text-align:center;margin-top:14px">{E(it[1])}</div>'
        elif k=="row": rows+=f'<div style="display:flex;align-items:baseline;margin:11px 0"><div style="font:500 31px Futura;letter-spacing:3px;color:#F4EBD9;white-space:nowrap">{E(str(it[1]).upper())}</div><div style="flex:1;border-bottom:2px dotted rgba(244,235,217,.45);margin:0 14px;transform:translateY(-6px)"></div><div style="font:italic 36px Baskerville;color:#F4EBD9;white-space:nowrap">{E(it[2])}</div></div>'
    Ht=int(j.get("height",3400)); tall=html_image({"name":"credits_tall","kind":"raw","html":f'<div style="position:absolute;left:0;top:0;width:{Wd}px;padding:0 60px">{rows}</div>',"height":Ht},Ht)
    bb=tall.getbbox(); th=bb[3]+10; tall=tall.crop((0,0,Wd,th)); alpha=tall.split()[3]
    filled=[alpha.crop((0,y,Wd,y+1)).getbbox() is not None for y in range(th)]; gaps=[]; run=0
    for y,v in enumerate(filled):
        if not v: run+=1
        else:
            if run>=300: gaps.append(y)
            run=0
    last_top=gaps[-1] if gaps else max(0,th-400); last_h=th-10-last_top; cx=60 if label else (1920-Wd)//2
    bg=Image.new("RGB",(1920,1080),_GREEN); d=ImageDraw.Draw(bg); win=None
    if label:
        wx,wy,ww,wh=1090,250,740,416; win=[wx,wy,ww,wh]; d.rectangle([wx-18,wy-18,wx+ww+18,wy+wh+18],fill=_CREAM); d.rectangle([wx,wy,wx+ww,wy+wh],fill=(20,20,20))
        f1=_font(26,SUP+"Futura.ttc",0); t=" ".join(str(label).upper()); d.text((wx+ww/2-d.textlength(t,font=f1)/2,wy+wh+42),t,font=f1,fill=_GOLD)
    nfr=int(dur*FPS); nh=int(hold*FPS); start=1080; end=540-last_h/2-last_top
    def gen():
        for f in range(nfr):
            u=min(1.0,f/max(1,nfr-nh)); y=start+(end-start)*u; im=bg.copy(); im.paste(tall,(cx,int(round(y))),tall)
            d2=ImageDraw.Draw(im); d2.rectangle([cx-60,0,cx+Wd+20,46],fill=_GREEN); d2.rectangle([cx-60,1034,cx+Wd+20,1080],fill=_GREEN); d2.rectangle([40,40,1880,1040],outline=_CREAM,width=3)
            yield im
    return {"frames":gen(),"alpha":False,"meta":{"win":win,"text_height":th}}
ANIMS={"typewriter":a_typewriter,"credits":a_credits}
