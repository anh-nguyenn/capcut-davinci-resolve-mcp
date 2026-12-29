"""Render the graphics of an edit with its theme.

usage: python -m vlogkit.gfx render [name|kind ...]        render the stills listed by the last compile
       python -m vlogkit.gfx test <out.jpg> <clip>:<t> '<json>' [theme] [json options]
                                                           preview jobs over a real frame; json = [[job, job], [job], ...]
                                                           (one picture per inner list), each job {"kind": ..., ...}
       python -m vlogkit.gfx kinds [theme]                  what a theme can draw

A theme is a Python module (bundled in vlogkit/themes, or your own file) that draws 1920x1080 pictures:
  PIL theme:   KINDS = {"kind": function(job) -> RGBA image}
  HTML theme:  CSS = "..." and body(job) -> HTML for the page body (rendered with headless Chrome)
  optional:    setup(options, ctx), EXTRA = [jobs always rendered], ANIMS = {"kind": function(job, ctx) -> {"frames", "alpha", "meta"}}
Stills are cached by content, so re-running only draws what changed.
"""
import os, sys, json, hashlib, subprocess, importlib, importlib.util, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from . import lib as L
from . import anim as ANIM

BUNDLED = ("pop", "signage", "storybook", "documentary", "vhs")
CHROMES = [os.environ.get("VLOGKIT_CHROME", ""), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
           "/Applications/Chromium.app/Contents/MacOS/Chromium", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
           "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"]
BASE = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{margin:0;width:1920px;height:HEIGHTpx;background:BG;overflow:hidden}
*{box-sizing:border-box} .abs{position:absolute}
CSS
</style></head><body>BODY</body></html>"""
G = os.path.join(L.DD, "gfx")
_loaded = {}


def ctx():
    return {"W": L.W, "H": L.H, "fps": L.FPS, "fps_str": L.FPS_STR, "title": L.TITLE, "out": L.GFX_OUT, "workspace": L.DD}


def load_theme(name, options=None):
    key = (name, json.dumps(options or {}, sort_keys=True))
    if key in _loaded:
        return _loaded[key]
    if name in BUNDLED:
        mod = importlib.import_module("vlogkit.themes." + name); src = mod.__file__
    else:
        src = name if os.path.isabs(name) else os.path.join(L.SRC, name)
        if not os.path.exists(src):
            raise SystemExit(f"theme '{name}' is neither bundled ({', '.join(BUNDLED)}) nor a file at {src}")
        spec = importlib.util.spec_from_file_location("vlogkit_theme_" + hashlib.md5(src.encode()).hexdigest()[:8], src)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    mod.html_image = lambda job, height=1080: Image.open(_html(mod, dict(job, name=job.get("name", "tmp")), height, os.path.join(G, "tmp"))).convert("RGBA")
    if hasattr(mod, "setup"):
        mod.setup(options or {}, ctx())
    mod._sig = hashlib.md5(open(src, "rb").read() + key[1].encode()).hexdigest()[:12]
    _loaded[key] = mod; return mod


def chrome():
    for c in CHROMES:
        if c and os.path.exists(c):
            return c
    raise SystemExit("This theme draws with headless Chrome, which was not found. Install Google Chrome, set VLOGKIT_CHROME, "
                     "or use a PIL theme (signage, vhs).")


def _html(theme, j, height, out_dir):
    os.makedirs(out_dir, exist_ok=True); os.makedirs(G + "/html", exist_ok=True)
    hp = f"{G}/html/{j['name']}.html"; out = f"{out_dir}/{j['name']}.png"
    doc = BASE.replace("HEIGHT", str(height)).replace("BG", j.get("bgcolor", "transparent")).replace("CSS", theme.CSS).replace("BODY", theme.body(j))
    if os.path.exists(out) and os.path.exists(hp) and open(hp).read() == doc:
        return out
    with open(hp, "w") as f:
        f.write(doc)
    if os.path.exists(out):
        os.remove(out)          # if Chrome fails now, the picture is missing (and reported), not the previous text under this name
    prof = f"{L.DD}/chrome_prof_{int(hashlib.md5(j['name'].encode()).hexdigest(), 16) % 4}"
    try:
        subprocess.run([chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={prof}", "--default-background-color=00000000",
                        f"--window-size=1920,{height}", "--force-device-scale-factor=1", f"--screenshot={out}",
                        "file://" + urllib.parse.quote(hp)], capture_output=True, timeout=180)
    except subprocess.TimeoutExpired:
        pass
    return out


def draw(theme, j):
    """one job -> PIL image (not cached)"""
    if hasattr(theme, "KINDS") and j["kind"] in theme.KINDS:
        return theme.KINDS[j["kind"]](j).convert("RGBA")
    if hasattr(theme, "body"):
        return theme.html_image(j, j.get("height", 1080))
    raise SystemExit(f"theme has no kind '{j['kind']}'")


def render_one(theme, j):
    out = os.path.join(L.GFX_OUT, j["name"] + ".png")
    if hasattr(theme, "KINDS") and j["kind"] in theme.KINDS:
        key = theme._sig + json.dumps(j, sort_keys=True, ensure_ascii=False); kp = f"{G}/key/{j['name']}.txt"
        if os.path.exists(out) and os.path.exists(kp) and open(kp).read() == key:
            return out
        theme.KINDS[j["kind"]](j).save(out); open(kp, "w").write(key); return out
    return _html(theme, j, j.get("height", 1080), L.GFX_OUT)


def render_all(only=()):
    spec = json.load(open(L.DD + "/gfx_jobs.json")); theme = load_theme(spec["theme"], spec.get("options"))
    os.makedirs(L.GFX_OUT, exist_ok=True); os.makedirs(G + "/key", exist_ok=True)
    jobs = spec["jobs"] + list(getattr(theme, "EXTRA", []))
    jobs = [j for j in jobs if not only or j["name"] in only or j["kind"] in only]
    groups = {}
    for j in jobs:
        groups.setdefault(int(hashlib.md5(j["name"].encode()).hexdigest(), 16) % 4, []).append(j)

    def work(js):
        for j in js:
            try:
                render_one(theme, j)
            except SystemExit:
                raise
            except Exception as e:
                given = ", ".join(sorted(k for k in j if k not in ("name", "kind", "opaque"))) or "none"
                raise SystemExit(f"graphic {j['name']} (kind {j['kind']!r}) could not be drawn: {type(e).__name__}: {e}. Fields given: {given}. See theme_kinds for what this kind needs.")
    if not only:                                            # drop this build's graphics that the edit no longer uses (older builds are kept: timelines use them)
        keep = {j["name"] for j in jobs}; pre = "g" + L.tag()
        for f in os.listdir(L.GFX_OUT):
            stem = f.rsplit(".", 1)[0]; head = stem.split("_")[0]
            if f.endswith(".png") and head.startswith(pre) and len(head) == len(pre) + 3 and stem not in keep:
                os.remove(os.path.join(L.GFX_OUT, f))
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(work, groups.values()))
    missing = [j["name"] for j in jobs if not os.path.exists(os.path.join(L.GFX_OUT, j["name"] + ".png"))]
    if not only and not missing:
        open(os.path.join(G, "rendered"), "w").write(str(len(jobs)))       # lib.check_built compares its time with the edit list's
    print(f"{len(jobs)} graphics with theme '{spec['theme']}' -> {L.GFX_OUT} | missing: {missing}")
    return missing


def render_anim(theme_name, options, name, kind, params):
    theme = load_theme(theme_name, options)
    if kind not in getattr(theme, "ANIMS", {}):
        raise SystemExit(f"theme '{theme_name}' has no animation '{kind}' (has: {', '.join(getattr(theme, 'ANIMS', {})) or 'none'})")
    os.makedirs(L.GFX_OUT, exist_ok=True); os.makedirs(G + "/anim", exist_ok=True)
    key = theme._sig + json.dumps([kind, params, L.FPS_STR], sort_keys=True, ensure_ascii=False); mp = f"{G}/anim/{name}.json"
    if os.path.exists(mp):
        m = json.load(open(mp))
        if m.get("key") == key and os.path.exists(os.path.join(L.GFX_OUT, name + "." + m["info"]["ext"])):
            return m["info"]
    r = theme.ANIMS[kind](dict(params), ctx()); alpha = bool(r.get("alpha")); ext = "mov" if alpha else "mp4"
    n = ANIM.write(os.path.join(L.GFX_OUT, f"{name}.{ext}"), r["frames"], L.FPS_STR, alpha)
    info = {"name": name, "kind": kind, "ext": ext, "alpha": alpha, "frames": n, "dur": n / L.FPS}; info.update(r.get("meta") or {})
    json.dump({"key": key, "info": info}, open(mp, "w"), ensure_ascii=False)
    return info


def test(out, frame_spec, groups, theme_name="pop", options=None):
    from . import sheets
    theme = load_theme(theme_name, options); cid, t = frame_spec.rsplit(":", 1)
    bg = sheets.grab(L.FILES[cid], float(t), 1920, 1080).convert("RGBA"); tiles = []
    for gi, grp in enumerate(groups):
        b = bg.copy()
        for k, j in enumerate(grp):
            j = dict(j, name=f"test{chr(97 + gi)}{chr(97 + k)}"); im = draw(theme, j)
            b = im if j.get("opaque") else Image.alpha_composite(b, im)
        tiles.append(b.convert("RGB").resize((960, 540), Image.LANCZOS))
    cols = 2 if len(tiles) > 1 else 1; sh = Image.new("RGB", (cols * 960, ((len(tiles) + cols - 1) // cols) * 540))
    for i, tl in enumerate(tiles):
        sh.paste(tl, ((i % cols) * 960, (i // cols) * 540))
    sh.save(out, quality=85); print(out, sh.size)


def kinds(theme_name):
    theme = load_theme(theme_name); print((theme.__doc__ or "").strip())
    print("animations:", ", ".join(getattr(theme, "ANIMS", {})) or "none", "| always-rendered assets:", ", ".join(j["name"] for j in getattr(theme, "EXTRA", [])) or "none")


def main():
    a = sys.argv[1:]
    if not a or a[0] == "render":
        sys.exit(1 if render_all(a[1:]) else 0)
    if a[0] == "test":
        test(a[1], a[2], json.loads(a[3]), a[4] if len(a) > 4 else "pop", json.loads(a[5]) if len(a) > 5 else None)
    elif a[0] == "kinds":
        for t in (a[1:] or BUNDLED):
            print(f"===== {t}"); kinds(t)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
