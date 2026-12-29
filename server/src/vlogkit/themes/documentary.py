"""Theme "documentary": a natural-history film about ordinary life. Letterbox bars, a calm narrator, Latin
species names in lower thirds, chapter titles, survey data, camera-trap and night-vision gags. Drawn with
headless Chrome (needs Google Chrome). Good for markets, crowds, food hunts, pets, a day at the office:
anything funnier when narrated seriously. Pair with N() narration (voice "Daniel") and the looks
doc_rich / doc_soft / dusk / night_vision.

Stills (kind: fields):
  nsub   text                          narrator subtitle (white, upright)
  sub    text                          what people in the film say (cream italic)
  bars   (none)                        the letterbox bars
  lower  head, latin, status           lower third: common name, invented Latin name, a status line
  chap   num, title, sub               chapter title over dimmed footage ("PART ONE", "THE HUNT")
  loc    text                          location line, top left
  warn   text                          black card with a notice (opaque: use with C())
  data   stats=[[number, label], ...], head, place, coords, n     survey card (opaque)
  trap   tl, tr, bl, br                camera-trap frame with four corner labels
  nv     tl, tr, bl                    night-vision overlay with labels
  bino   text                          binocular mask
  end    title, lines=[[role, name], ...], size     end card with credit lines (opaque)
  raw    html
Always rendered: "bars" (lay over everything: ova("bars", 0, total, role="frame")).
Animations (anim(name, kind, ...)):
  title  text, sub, dur=6.6            the film title tracking out with a golden horizon (transparent: place over footage)
Sound that fits: drum, swell.
"""
import html
GOLD="#E8C56A"; NAVY="#071722"; BAR=104
CSS="""
.gs{font-family:"Gill Sans";font-weight:400}.gl{font-family:"Gill Sans";font-weight:300}.gb{font-family:"Gill Sans";font-weight:600}
.bk{font-family:"Baskerville";font-style:italic}.mono{font-family:"Menlo"}
.ctr{left:0;right:0;text-align:center}
.nsub{left:0;right:0;bottom:142px;text-align:center;padding:0 300px;font-family:"Gill Sans";font-weight:400;font-size:47px;line-height:1.25;color:#fff;letter-spacing:.8px;text-wrap:balance;-webkit-text-stroke:4px rgba(0,0,0,.6);paint-order:stroke fill;text-shadow:0 2px 0 rgba(0,0,0,.8),0 0 12px rgba(0,0,0,.85),0 0 30px rgba(0,0,0,.6)}
.sub{left:0;right:0;bottom:142px;text-align:center;padding:0 300px;font-family:"Baskerville";font-style:italic;font-weight:600;font-size:56px;line-height:1.2;color:#F6E3A1;text-wrap:balance;-webkit-text-stroke:5px rgba(0,0,0,.65);paint-order:stroke fill;text-shadow:0 2px 0 rgba(0,0,0,.8),0 0 12px rgba(0,0,0,.85),0 0 30px rgba(0,0,0,.6)}
"""
E=lambda s: html.escape(str(s)).replace("\n","<br>")
def rings(cx,cy,n=7,step=90,col="rgba(232,197,106,.28)"):
    return "".join(f'<div class="abs" style="left:{cx-step*i}px;top:{cy-step*i}px;width:{2*step*i}px;height:{2*step*i}px;border:1.5px solid {col};border-radius:50%"></div>' for i in range(1,n+1))
def body(j):
    k=j["kind"]
    if k=="nsub": return f'<div class="abs nsub">{E(j["text"])}</div>'
    if k=="sub": return f'<div class="abs sub">{E(j["text"])}</div>'
    if k=="bars": return f'<div class="abs" style="left:0;right:0;top:0;height:{BAR}px;background:#000"></div><div class="abs" style="left:0;right:0;bottom:0;height:{BAR}px;background:#000"></div>'
    if k=="lower":
        st=f'<div class="gs" style="font-size:25px;letter-spacing:7px;color:{GOLD};margin-top:12px">{E(j["status"])}</div>' if j.get("status") else ""
        return (f'<div class="abs" style="left:0;bottom:{BAR}px;width:1250px;height:330px;background:linear-gradient(80deg, rgba(4,14,20,.80), rgba(4,14,20,.42) 45%, rgba(4,14,20,0) 78%)"></div>'
                f'<div class="abs" style="left:118px;bottom:{BAR+62}px;border-left:4px solid {GOLD};padding:4px 0 4px 30px">'
                f'<div class="gb" style="font-size:54px;letter-spacing:10px;color:#fff;line-height:1.1">{E(j["head"])}</div>'
                f'<div class="bk" style="font-size:40px;color:#fff;opacity:.92;margin-top:4px">{E(j["latin"])}</div>{st}</div>')
    if k=="chap":
        return (f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:rgba(0,0,0,.34)"></div>'
                f'<div class="abs ctr bk" style="top:372px;font-size:64px;color:{GOLD}">{E(j["num"])}</div>'
                f'<div class="abs" style="left:810px;width:300px;top:462px;height:2px;background:{GOLD}"></div>'
                f'<div class="abs ctr gl" style="top:488px;font-size:104px;letter-spacing:26px;padding-left:26px;color:#fff;text-shadow:0 0 30px rgba(0,0,0,.6)">{E(j["title"])}</div>'
                + (f'<div class="abs ctr gs" style="top:640px;font-size:30px;letter-spacing:11px;padding-left:11px;color:#fff;opacity:.9">{E(j["sub"])}</div>' if j.get("sub") else ""))
    if k=="loc":
        return f'<div class="abs gs" style="left:120px;top:{BAR+44}px;font-size:33px;letter-spacing:9px;color:#fff;text-shadow:0 0 10px rgba(0,0,0,.9),0 0 24px rgba(0,0,0,.7)"><span style="color:{GOLD}">●</span>&nbsp; {E(j["text"])}</div>'
    if k=="warn":
        return (f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:#000"></div>'
                f'<div class="abs ctr gl" style="top:50%;transform:translateY(-50%);font-size:52px;line-height:1.6;letter-spacing:2px;color:#fff;padding:0 280px">{E(j["text"])}</div>')
    if k=="data":     # opaque "survey" card: big numbers on the left, a pulsing location with rings on the right
        S=j.get("stats",[])
        s=f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:radial-gradient(ellipse at 72% 50%, #12384a 0%, {NAVY} 62%)"></div>'+rings(1380,540)
        s+=f'<div class="abs" style="left:1368px;top:528px;width:24px;height:24px;border-radius:50%;background:{GOLD};box-shadow:0 0 40px 12px rgba(232,197,106,.5)"></div>'
        if j.get("place"): s+=f'<div class="abs gs" style="left:1420px;top:520px;font-size:24px;letter-spacing:6px;color:#fff">{E(j["place"])}</div>'
        if j.get("coords"): s+=f'<div class="abs mono" style="left:1420px;top:556px;font-size:19px;color:{GOLD}">{E(j["coords"])}</div>'
        s+=f'<div class="abs gs" style="left:150px;top:{BAR+56}px;font-size:26px;letter-spacing:10px;color:{GOLD}">{E(j.get("head","SURVEY AREA"))}</div>'
        for i,(a,b) in enumerate(S[:j.get("n",len(S))]):
            s+=f'<div class="abs" style="left:150px;top:{300+i*190}px"><div class="gl" style="font-size:118px;letter-spacing:4px;color:#fff;line-height:1">{E(a)}</div><div class="gs" style="font-size:28px;letter-spacing:10px;color:{GOLD};margin-top:8px">{E(b)}</div></div>'
        return s
    if k=="trap":     # camera-trap frame: corner marks and four labels
        c="rgba(255,255,255,.9)"; L=70; s=""
        for (x,y,a,b) in ((60,BAR+26,1,1),(1860,BAR+26,-1,1),(60,1080-BAR-26,1,-1),(1860,1080-BAR-26,-1,-1)):
            s+=f'<div class="abs" style="left:{min(x,x+a*L)}px;top:{y-1}px;width:{L}px;height:3px;background:{c}"></div><div class="abs" style="left:{x-1}px;top:{min(y,y+b*L)}px;width:3px;height:{L}px;background:{c}"></div>'
        s+=f'<div class="abs mono" style="left:100px;top:{BAR+52}px;font-size:30px;color:#fff;text-shadow:0 0 6px #000">{E(j.get("tl","CAMERA TRAP 01"))}</div><div class="abs mono" style="right:100px;top:{BAR+52}px;font-size:30px;color:#ff5a4a;text-shadow:0 0 6px #000">{E(j.get("tr","● MOTION"))}</div>'
        s+=f'<div class="abs mono" style="left:100px;bottom:{BAR+52}px;font-size:30px;color:#fff;text-shadow:0 0 6px #000">{E(j.get("bl",""))}</div><div class="abs mono" style="right:100px;bottom:{BAR+52}px;font-size:30px;color:#fff;text-shadow:0 0 6px #000">{E(j.get("br",""))}</div>'
        return s
    if k=="nv":       # night-vision overlay: scan lines, vignette, cross-hair, three labels; pair with the night_vision look
        g="rgba(140,255,150,.9)"
        s=f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:repeating-linear-gradient(0deg, rgba(0,0,0,.22) 0 2px, rgba(0,0,0,0) 2px 5px)"></div>'
        s+=f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:radial-gradient(ellipse at center, rgba(0,0,0,0) 45%, rgba(0,12,0,.75) 100%)"></div>'
        s+=f'<div class="abs" style="left:900px;top:539px;width:120px;height:2px;background:{g}"></div><div class="abs" style="left:959px;top:480px;width:2px;height:120px;background:{g}"></div><div class="abs" style="left:900px;top:480px;width:120px;height:120px;border:2px solid {g};border-radius:50%"></div>'
        s+=f'<div class="abs mono" style="left:100px;top:{BAR+50}px;font-size:30px;color:{g}">{E(j.get("tl","LOW-LIGHT CAMERA"))}</div><div class="abs mono" style="right:100px;top:{BAR+50}px;font-size:30px;color:{g}">{E(j.get("tr","GAIN +36 dB"))}</div><div class="abs mono" style="left:100px;bottom:{BAR+50}px;font-size:30px;color:{g}">{E(j.get("bl","IR ●"))}</div>'
        return s
    if k=="bino":     # binocular mask with a label
        return ('<svg class="abs" style="left:0;top:0" width="1920" height="1080"><defs><filter id="b"><feGaussianBlur stdDeviation="9"/></filter><mask id="m"><rect width="1920" height="1080" fill="#fff"/>'
                '<g filter="url(#b)"><circle cx="690" cy="540" r="372" fill="#000"/><circle cx="1230" cy="540" r="372" fill="#000"/></g></mask></defs><rect width="1920" height="1080" fill="#000" mask="url(#m)"/>'
                '<g stroke="rgba(255,255,255,.55)" stroke-width="2"><line x1="960" y1="500" x2="960" y2="580"/><line x1="920" y1="540" x2="1000" y2="540"/></g></svg>'
                +(f'<div class="abs ctr mono" style="top:{BAR+60}px;font-size:28px;color:#fff;letter-spacing:4px">{E(j["text"])}</div>' if j.get("text") else ""))
    if k=="end":      # opaque end card: the title over a planet horizon, then credit lines
        s=f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:radial-gradient(ellipse at 50% 120%, #12384a 0%, {NAVY} 55%, #02080c 100%)"></div>'
        s+=f'<div class="abs" style="left:-340px;top:760px;width:2600px;height:2600px;border-radius:50%;border-top:3px solid rgba(232,197,106,.9);box-shadow:0 -20px 80px rgba(232,197,106,.35), inset 0 30px 90px rgba(232,197,106,.12)"></div>'
        s+=f'<div class="abs ctr gl" style="top:230px;font-size:{j.get("size",112)}px;letter-spacing:34px;padding-left:34px;color:#fff">{E(j["title"])}</div>'
        s+=f'<div class="abs" style="left:810px;width:300px;top:392px;height:2px;background:{GOLD}"></div>'
        for i,(a,b) in enumerate(j.get("lines",[])):
            s+=f'<div class="abs ctr" style="top:{436+i*62}px"><span class="gs" style="font-size:24px;letter-spacing:8px;color:{GOLD}">{E(a)}</span><span class="bk" style="font-size:36px;color:#fff;margin-left:22px">{E(b)}</span></div>'
        return s
    if k=="raw": return j["html"]
    raise SystemExit("kind? "+k)
EXTRA=[{"name":"bars","kind":"bars"},{"name":"white","kind":"raw","html":'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:#fff"></div>'}]

# ---------------- animation
from PIL import Image, ImageDraw, ImageFilter
from ._pil import font as _font, SUP
def a_title(j,ctx):
    FPS=ctx["fps"]; dur=float(j.get("dur",6.6)); GS=SUP+"GillSans.ttc"; f1=_font(j.get("size",118),GS,7); f2=_font(31,GS,0); n=int(dur*FPS); gold=(232,197,106)
    text=j["text"]; sub=j.get("sub","")
    def tracked(d,t,font,cy,track,fill):
        ws=[font.getlength(c) for c in t]; x=960-(sum(ws)+track*(len(t)-1))/2
        for c,w in zip(t,ws): d.text((x,cy),c,font=font,fill=fill,anchor="ls"); x+=w+track
    def ramp(t,a,b): return 0.0 if t<=a else 1.0 if t>=b else (lambda u:u*u*(3-2*u))((t-a)/(b-a))
    arc=Image.new("RGBA",(1920,1080),(0,0,0,0)); d=ImageDraw.Draw(arc); d.ellipse([-500,830,2420,3750],outline=gold+(255,),width=4)
    glow=arc.filter(ImageFilter.GaussianBlur(26)); arc=Image.alpha_composite(Image.alpha_composite(glow,glow),arc)
    def gen():
        for i in range(n):
            t=i/FPS; out=ramp(t,dur-0.75,dur-0.05); im=Image.new("RGBA",(1920,1080),(0,0,0,int(255*0.40*ramp(t,0.0,0.9)*(1-out)))); a=ramp(t,0.3,1.5)*(1-out)
            if a>0: im.alpha_composite(Image.merge("RGBA",arc.split()[:3]+(arc.split()[3].point(lambda v:int(v*a)),)))
            lay=Image.new("RGBA",(1920,1080),(0,0,0,0)); d=ImageDraw.Draw(lay)
            a1=ramp(t,0.6,1.9)*(1-out); tracked(d,text,f1,560,16+22*ramp(t,0.3,dur),(255,255,255,int(255*a1))); a2=ramp(t,2.1,3.0)*(1-out)
            if a2>0 and sub:
                w=int(150*ramp(t,2.0,3.2)); d.rectangle([960-w,606,960+w,608],fill=gold+(int(255*a2),)); tracked(d,sub,f2,672,13,(255,255,255,int(235*a2)))
            sh=lay.filter(ImageFilter.GaussianBlur(10)); im.alpha_composite(Image.merge("RGBA",(Image.new("L",(1920,1080),0),)*3+(sh.split()[3].point(lambda v:int(v*0.8)),)))
            im.alpha_composite(lay); yield im
    return {"frames":gen(),"alpha":True}
ANIMS={"title":a_title}
