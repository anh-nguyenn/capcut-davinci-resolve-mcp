"""Theme "pop": the friendly default. Chunky white subtitles with a thick coloured outline, sticker pills,
huge freeze-frame words, a soft chapter title with an optional line in the local script, a route of stops.
Drawn with headless Chrome (needs Google Chrome). Good for daily vlogs, food days, friends, anything cute.

Options: theme("pop", native_font='"Sukhumvit Set","Thonburi"')   font stack for lines in a local script.
Outline colours by name: pink blue teal orange ink purple gold.

Stills (kind: fields):
  sub     text, c=pink, rot=-1.2, fs=62, bottom=78, font=fun|en|mk|hand|th     subtitle, bottom centre
  tag     text, x, y, bg, fg, rot=-4, fs=56, font                              sticker pill anywhere (labels, prices, reactions)
  big     text, c, y, fs=210, rot=-5, small, sbottom                           huge word for freeze frames, with an optional small line
  title   en, native, meta, stops=[...], stop=<index>, y, ens, ths             chapter title over footage: big local-script line
                                                                               (or leave native out), tracked capitals, a meta line,
                                                                               and a route with the current stop lit
  num     big, en                                                              giant number/word top right with a small line (counting gags)
  corner  text, native                                                         time / place stamp, top left
  card    text, sub, bg, fg                                                    plain full-screen colour card (opaque: use with C())
  raw     html
Always rendered: "white" (flash frames: ova("white", r, 3, fo=3)).
Sound that fits: pop, boing, ding, sparkle, whoosh_short, camera_shutter, tape_stop.
"""
import html

GOLD = "#F7C948"; PINK = "#EC1E79"; BLUE = "#2563EB"; TEAL = "#0FB5A6"; INK = "#17171c"; CREAM = "#FFF7E3"; ORANGE = "#FF7A1A"; PURPLE = "#7C3AED"
OUTL = {"pink": PINK, "blue": BLUE, "teal": TEAL, "orange": ORANGE, "ink": INK, "purple": PURPLE, "gold": "#B7791F"}
_CSS = """
.th{font-family:NATIVEFONT;font-weight:700}
.en{font-family:"Avenir Next";font-weight:800}
.fun{font-family:"Chalkboard SE","Avenir Next";font-weight:700}
.mk{font-family:"Marker Felt","Chalkboard SE";font-weight:400}
.hand{font-family:"Noteworthy","Chalkboard SE";font-weight:700}
.sub{left:0;right:0;bottom:78px;text-align:center;padding:0 150px;line-height:1.16}
.sub span{color:#fff;font-size:62px;paint-order:stroke fill;-webkit-text-stroke:16px var(--c);text-shadow:0 7px 0 rgba(0,0,0,.28)}
.pill{display:inline-block;background:var(--bg);color:var(--fg);font-size:var(--fs);padding:.14em .62em .2em;border-radius:1em;box-shadow:0 .16em 0 rgba(0,0,0,.28);border:5px solid rgba(255,255,255,.9);white-space:nowrap}
.big{left:0;right:0;text-align:center;font-family:"Avenir Next";font-weight:900;font-style:italic;letter-spacing:2px;color:#fff;paint-order:stroke fill;-webkit-text-stroke:26px var(--c);text-shadow:0 14px 0 rgba(0,0,0,.35);line-height:1}
.shade{left:0;right:0;top:0;bottom:0;background:radial-gradient(ellipse at 50% 50%,rgba(0,0,0,.50) 0%,rgba(0,0,0,.30) 45%,rgba(0,0,0,.05) 100%)}
.t1{left:0;right:0;text-align:center;color:#fff;text-shadow:0 6px 30px rgba(0,0,0,.55)}
.line{height:5px;background:linear-gradient(90deg,transparent,VAR_GOLD,transparent);left:560px;right:560px}
.stops{left:0;right:0;bottom:120px;display:flex;justify-content:center;gap:0;align-items:flex-start}
.stop{width:270px;text-align:center;color:rgba(255,255,255,.62);font:600 25px "Avenir Next";position:relative;padding-top:38px;text-shadow:0 2px 10px rgba(0,0,0,.6)}
.stop:before{content:"";position:absolute;left:50%;top:6px;width:18px;height:18px;margin-left:-9px;border-radius:50%;background:rgba(255,255,255,.55)}
.stop:after{content:"";position:absolute;left:50%;top:13px;width:270px;height:4px;background:rgba(255,255,255,.35)}
.stop:last-child:after{display:none}
.stop.on{color:#fff;font-weight:800}.stop.on:before{background:VAR_GOLD;width:30px;height:30px;margin-left:-15px;top:0;box-shadow:0 0 0 7px rgba(247,201,72,.3)}
.stop.done:before{background:VAR_GOLD}.stop.done:after{background:VAR_GOLD}
""".replace("VAR_GOLD", GOLD)
_NATIVE = '"Sukhumvit Set","Thonburi","Avenir Next"'
CSS = _CSS.replace("NATIVEFONT", _NATIVE)
E = lambda s: html.escape(str(s)).replace("\n", "<br>")


def setup(options, ctx):
    global CSS
    CSS = _CSS.replace("NATIVEFONT", options.get("native_font", _NATIVE))


def body(j):
    k = j["kind"]
    if k == "sub":
        c = OUTL.get(j.get("c", "pink"), PINK); rot = j.get("rot", -1.2); fs = j.get("fs", 62)
        return f'<div class="abs sub {j.get("font","fun")}" style="--c:{c};transform:rotate({rot}deg);bottom:{j.get("bottom",78)}px"><span style="font-size:{fs}px">{E(j["text"])}</span></div>'
    if k == "tag":
        bg = j.get("bg", GOLD); fg = j.get("fg", INK); x = j.get("x", 960); y = j.get("y", 150); rot = j.get("rot", -4); fs = j.get("fs", 56)
        return f'<div class="abs" style="left:{x}px;top:{y}px;transform:translate(-50%,-50%) rotate({rot}deg)"><span class="pill {j.get("font","fun")}" style="--bg:{bg};--fg:{fg};--fs:{fs}px">{E(j["text"])}</span></div>'
    if k == "big":
        c = OUTL.get(j.get("c", "pink"), PINK); y = j.get("y", 360); fs = j.get("fs", 210); rot = j.get("rot", -5)
        s = f'<div class="abs big" style="--c:{c};top:{y}px;font-size:{fs}px;transform:rotate({rot}deg)">{E(j["text"])}</div>'
        if j.get("small"):
            s += f'<div class="abs sub fun" style="--c:{INK};bottom:{j.get("sbottom",120)}px"><span>{E(j["small"])}</span></div>'
        return s
    if k == "title":
        y = j.get("y", 290 if j.get("native") else 220); s = '<div class="abs shade"></div>'
        if j.get("native"):
            s += f'<div class="abs t1 th" style="top:{y}px;font-size:{j.get("ths",150)}px;color:{CREAM}">{E(j["native"])}</div>'
        s += f'<div class="abs line" style="top:{y+235}px"></div>'
        s += f'<div class="abs t1 en" style="top:{y+262}px;font-size:{j.get("ens",84)}px;letter-spacing:22px;padding-left:22px">{E(j["en"])}</div>'
        if j.get("meta"):
            s += f'<div class="abs t1" style="top:{y+385}px;font:600 34px \'Avenir Next\';letter-spacing:7px;color:{GOLD}">{E(j["meta"])}</div>'
        if j.get("stops"):
            cur = j.get("stop", 0)
            s += '<div class="abs stops">' + "".join(f'<div class="stop {"on" if i==cur else ("done" if i<cur else "")}">{E(t)}</div>' for i, t in enumerate(j["stops"])) + '</div>'
        return s
    if k == "num":
        return (f'<div class="abs" style="right:150px;top:150px;text-align:center;transform:rotate(6deg)">'
                f'<div class="th" style="font-size:{j.get("fs",300)}px;line-height:.95;color:{GOLD};paint-order:stroke fill;-webkit-text-stroke:26px {INK};text-shadow:0 14px 0 rgba(0,0,0,.3)">{E(j["big"])}</div>'
                f'<div class="fun" style="font-size:66px;color:#fff;paint-order:stroke fill;-webkit-text-stroke:15px {PINK};margin-top:6px">{E(j.get("en",""))}</div></div>')
    if k == "corner":
        return (f'<div class="abs" style="left:70px;top:58px"><div class="en" style="font-size:44px;letter-spacing:6px;color:#fff;text-shadow:0 3px 14px rgba(0,0,0,.7)">{E(j["text"])}</div>'
                f'<div class="th" style="font-size:34px;color:{GOLD};text-shadow:0 3px 14px rgba(0,0,0,.7);margin-top:2px">{E(j.get("native",""))}</div></div>')
    if k == "card":
        bg = OUTL.get(j.get("bg", "pink"), j.get("bg", PINK)); fg = j.get("fg", "#fff")
        s = f'<div class="abs" style="left:0;top:0;right:0;bottom:0;background:{bg}"></div>'
        s += f'<div class="abs t1 en" style="top:380px;font-size:{j.get("fs",150)}px;font-style:italic;color:{fg};text-shadow:0 12px 0 rgba(0,0,0,.22);line-height:1.05">{E(j["text"])}</div>'
        if j.get("sub"):
            s += f'<div class="abs t1 fun" style="top:650px;font-size:58px;color:{fg};text-shadow:none;opacity:.95">{E(j["sub"])}</div>'
        return s
    if k == "raw":
        return j["html"]
    raise SystemExit("pop theme has no kind " + k)


EXTRA = [{"name": "white", "kind": "raw", "html": '<div class="abs" style="left:0;top:0;right:0;bottom:0;background:#fff"></div>'}]
