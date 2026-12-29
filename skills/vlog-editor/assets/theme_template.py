"""Theme "template": a starting point for your own theme (copy it into the footage folder and rename).
Drawn with headless Chrome. Use it with: theme("edit assets/theme.py", accent="#ff5a5f")

Options: accent = highlight colour, font = CSS font stack for all text.

Stills (kind: fields):
  sub    text                      subtitle, bottom centre
  tag    text, x, y, rot=-3        small label anywhere
  title  text, small               big title in the middle with a small line under it
  card   text, small, bg           full-screen card (opaque: use with C())
Always rendered: "white" (flash frames).
"""
import html

OPT = {"accent": "#ff5a5f", "font": '"Avenir Next", "Helvetica Neue", Arial, sans-serif'}


def setup(options, ctx):
    """called once with the options given to theme(...) and ctx = {"W", "H", "fps", "title", ...}"""
    OPT.update(options)
    global CSS
    CSS = CSS_TEMPLATE.replace("ACCENT", OPT["accent"]).replace("FONT", OPT["font"])


CSS_TEMPLATE = """
body{font-family:FONT;color:#fff}
.sub{position:absolute;left:0;right:0;bottom:84px;text-align:center}
.sub span{display:inline-block;max-width:1500px;padding:10px 26px;border-radius:14px;background:rgba(0,0,0,.62);font-size:54px;font-weight:600;line-height:1.25}
.tag{position:absolute;padding:8px 22px;border-radius:999px;background:ACCENT;font-size:44px;font-weight:700;box-shadow:0 6px 18px rgba(0,0,0,.35)}
.title{position:absolute;left:0;right:0;top:360px;text-align:center;text-shadow:0 4px 24px rgba(0,0,0,.6)}
.title .t{font-size:170px;font-weight:800;letter-spacing:6px}
.title .s{font-size:44px;font-weight:500;letter-spacing:10px;color:ACCENT;margin-top:8px}
.card{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}
.card .t{font-size:120px;font-weight:800}
.card .s{font-size:44px;margin-top:20px;opacity:.85}
"""
CSS = CSS_TEMPLATE.replace("ACCENT", OPT["accent"]).replace("FONT", OPT["font"])
EXTRA = [{"name": "white", "kind": "card", "text": "", "bg": "#ffffff", "opaque": True}]


def esc(s):
    return html.escape(str(s or "")).replace("\n", "<br>")


def body(j):
    """HTML for one picture. j = the fields from the edit script, plus "kind" and "name"."""
    k = j["kind"]
    if k == "sub":
        return f'<div class="sub"><span>{esc(j.get("text"))}</span></div>'
    if k == "tag":
        return (f'<div class="tag" style="left:{j.get("x", 120)}px;top:{j.get("y", 120)}px;'
                f'transform:rotate({j.get("rot", -3)}deg)">{esc(j.get("text"))}</div>')
    if k == "title":
        return f'<div class="title"><div class="t">{esc(j.get("text"))}</div><div class="s">{esc(j.get("small"))}</div></div>'
    if k == "card":
        return (f'<div class="card" style="background:{j.get("bg", OPT["accent"])}"><div class="t">{esc(j.get("text"))}</div>'
                f'<div class="s">{esc(j.get("small"))}</div></div>')
    raise SystemExit(f'theme has no kind "{k}"')
