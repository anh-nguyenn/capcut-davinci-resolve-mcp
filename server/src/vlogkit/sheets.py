"""Pictures for reviewing footage and the edit.

usage: python -m vlogkit.sheets strip <out.jpg> <clip>:<t0>:<t1>:<step> ...   one row of frames per spec
       python -m vlogkit.sheets dense <step seconds> [clip ...]                every clip, a frame every <step>
       python -m vlogkit.sheets story [first last]                             middle frame of every picture event of the edit
       python -m vlogkit.sheets look <out.jpg> <look>:<clip>:<t> ...           original (top) against graded (bottom)
Every frame is labelled with clip id and time in seconds, so what you see can be addressed in the edit script.
"""
import sys, os, io, json, subprocess
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
from . import lib as L


def grab(path, t, w, h, extra="", cwd=None, failed=None):
    """One frame as a picture. A frame that cannot be read comes back as a dark red tile; pass a list as `failed`
    to be told (the path is appended)."""
    vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2" + extra
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", path, "-frames:v", "1", "-vf", vf, "-f", "image2pipe",
                          "-vcodec", "mjpeg", "-pix_fmt", "yuvj420p", "-"], capture_output=True, cwd=cwd).stdout
    try:
        return Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception:
        if failed is not None:
            failed.append(path)
        return Image.new("RGB", (w, h), (40, 0, 0))


def label(im, text):
    d = ImageDraw.Draw(im); d.rectangle([0, 0, 6 * len(text) + 6, 13], fill=(0, 0, 0)); d.text((3, 1), text, fill=(255, 255, 0)); return im


def strip(out, specs):
    w = int(os.environ.get("STRIPW", "256")); h = w * 9 // 16; rows = []
    for spec in specs:
        cid, t0, t1, step = spec.rsplit(":", 3); t0, t1, step = float(t0), float(t1), float(step); ts = []; t = t0
        if step <= 0:                                           # the loop below would never end
            raise SystemExit(f"{spec}: the step between frames must be more than 0 seconds")
        if (t1 - t0) / step >= 65500 // w:                      # the sheet is a JPEG, which cannot be wider than 65500 pixels
            raise SystemExit(f"{spec}: that is more than {65500 // w} frames in one row; use a larger step or a shorter span")
        while t <= t1 + 1e-6:
            ts.append(t); t += step
        with ThreadPoolExecutor(6) as ex:
            rows.append(list(ex.map(lambda tt: label(grab(L.FILES[cid], tt, w, h), f"{cid} {tt:.1f}"), ts)))
    cols = max(len(r) for r in rows); sheet = Image.new("RGB", (cols * w, len(rows) * h))
    for y, r in enumerate(rows):
        for x, im in enumerate(r):
            sheet.paste(im, (x * w, y * h))
    sheet.save(out, quality=80); print(out, sheet.size)


def dense(step, cids):
    cids = cids or list(L.PROJECT["clips"]); w, h = 256, 144; jobs = []
    if step <= 0:                                               # the loop below would never end
        raise SystemExit("the step between frames must be more than 0 seconds")
    for cid in cids:
        d = L.clip_dur(cid); t = min(0.5, d / 2)
        while t < d - 0.2:
            jobs.append((cid, t)); t += step
    with ThreadPoolExecutor(6) as ex:
        ims = list(ex.map(lambda j: label(grab(L.FILES[j[0]], j[1], w, h), f"{j[0]} {j[1]:.1f}"), jobs))
    C, R = 12, 10; os.makedirs(os.path.join(L.DD, "sheets"), exist_ok=True)
    for k in range(0, len(ims), C * R):
        ch = ims[k:k + C * R]; sh = Image.new("RGB", (C * w, ((len(ch) + C - 1) // C) * h))
        for i, im in enumerate(ch):
            sh.paste(im, ((i % C) * w, (i // C) * h))
        p = os.path.join(L.DD, "sheets", f"dense_{k // (C * R) + 1}.jpg"); sh.save(p, quality=72)
        print(p, jobs[k][0], "->", jobs[min(len(jobs), k + C * R) - 1][0], len(ch))


def story(first=None, last=None):
    E = json.load(open(L.DD + "/edl.json")); FPS = E["fps"]; w, h = 320, 180
    evs = [e for e in E["v"] if e["trk"] == 1]
    if first is not None:
        if last is None or last < 0:                            # only the first index given: from there to the end
            last = max([e["i"] for e in evs] + [first])
        evs = [e for e in evs if first <= e["i"] <= last]

    def one(e):
        if e["k"] == "p":
            from PIL import ImageOps
            ph = ImageOps.exif_transpose(Image.open(L.PHOTOS[e["cid"]])).convert("RGB"); sc = min(w / ph.width, h / ph.height) * float(e.get("zoom", 1.0))
            ph = ph.resize((max(1, int(ph.width * sc)), max(1, int(ph.height * sc)))); im = Image.new("RGB", (w, h), (0, 0, 0))
            im.paste(ph, ((w - ph.width) // 2, (h - ph.height) // 2)); lab = e["cid"]
        elif e["k"] in "cm":
            p = os.path.join(L.GFX_OUT, e["cid"] + (".png" if e["k"] == "c" else ".mp4")); lab = e["cid"]
            if e["k"] == "c" and os.path.exists(p):
                im = Image.open(p).convert("RGB").resize((w, h))
            elif e["k"] == "m" and os.path.exists(p):
                im = grab(p, (e["s"] + e["n"] / 2) / FPS, w, h)
            else:
                im = Image.new("RGB", (w, h), (60, 40, 90))
        else:
            cid = e["cid"]; half = e["n"] * abs(e["x"]) / 2     # a reversed shot starts at the END of its source range and runs back from there
            t = e["s"] / FPS if e["k"] == "f" else max(0, e["s"] + e["n"] - half if e["x"] < 0 else e["s"] + half) / FPS
            lab = ("FRZ " if e["k"] == "f" else "") + f'{e.get("ocid", cid)}{"*" if "ocid" in e else ""} {e.get("os", e["s"])/FPS:.1f}+{e["n"]/FPS:.1f}' + (f' x{e["x"]:g}' if e["x"] != 1 else "")
            im = grab(L.FILES[cid], t, w, h)
        mid = e["r"] + e["n"] // 2                              # captions and stickers showing halfway through the shot
        for o in sorted(E["ov"], key=lambda o: o["trk"]):
            p = os.path.join(L.GFX_OUT, o["png"] + ".png")
            if o["r"] <= mid < o["r"] + o["n"] and o.get("ext", "png") == "png" and os.path.exists(p):
                try:
                    im = Image.alpha_composite(im.convert("RGBA"), Image.open(p).convert("RGBA").resize((w, h))).convert("RGB")
                except Exception:
                    pass
        d = ImageDraw.Draw(im); d.rectangle([0, 0, w, 14], fill=(0, 0, 0)); d.text((3, 2), f'{e["i"]} {e["r"]/FPS:.0f}s {lab}', fill=(255, 255, 0)); return im
    with ThreadPoolExecutor(6) as ex:
        ims = list(ex.map(one, evs))
    per = 48
    for k in range(0, len(ims), per):
        ch = ims[k:k + per]; sheet = Image.new("RGB", (6 * w, ((len(ch) + 5) // 6) * h))
        for j, im in enumerate(ch):
            sheet.paste(im, ((j % 6) * w, (j // 6) * h))
        p = f"{L.DD}/story_{k // per + 1}.jpg" if first is None else f"{L.DD}/story_part_{first}_{last}_{k // per + 1}.jpg"
        sheet.save(p, quality=70); print(p, len(ch), "events; label = index, timeline second, clip, source start + length on the timeline; overlays shown as at the middle of each shot (layers, looks and zooms on clips are not shown); * = shown from the beauty pass's smoothed copy")


def look(out, specs):
    from . import looks
    w, h = 384, 216; top = []; bot = []
    for spec in specs:
        name, rest = spec.split(":", 1); cid, t = rest.rsplit(":", 1); lut = looks.cube_path(name)     # the clip may be "alias:012"
        # the LUT is named by its bare file name, with ffmpeg started in its folder: a path with an apostrophe or a
        # colon would otherwise have to be escaped for the filter, and a failure there used to pass as a red tile
        bad = []; a = grab(L.FILES[cid], float(t), w, h)
        b = label(grab(L.FILES[cid], float(t), w, h, f",lut3d=file={os.path.basename(lut)}", cwd=os.path.dirname(lut), failed=bad), f"{name} {cid}@{t}")
        if bad:
            print(f"FAILED to grade {spec}: ffmpeg could not apply {lut}")
        top.append(a); bot.append(b)
    sheet = Image.new("RGB", (len(top) * w, 2 * h))
    for i, (a, b) in enumerate(zip(top, bot)):
        sheet.paste(a, (i * w, 0)); sheet.paste(b, (i * w, h))
    sheet.save(out, quality=85); print(out, sheet.size, "top row = camera original, bottom row = with the look")


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "strip": strip(a[1], a[2:])
    elif a[0] == "dense": dense(float(a[1]), a[2:])
    elif a[0] == "story": story(*(int(x) for x in a[1:3])) if len(a) > 1 else story()
    elif a[0] == "look": look(a[1], a[2:])
    else: raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
