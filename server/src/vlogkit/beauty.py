"""The beauty pass: even out the skin of the video's main person (or of everyone) in the shots the edit shows.

usage: python -m vlogkit.beauty people [--again]                 who is in the footage: a sheet of faces, person A, B, ...
       python -m vlogkit.beauty make [--who A|everyone] [--strength 1.0] [--remember]
       python -m vlogkit.beauty status
       python -m vlogkit.beauty selftest                         the filter on a drawn face (no footage, no models)

It needs OpenCV, which the server itself does without, so it runs in an environment that adds it:
    uv run --project server --with opencv-python-headless vlogkit <folder> beauty ...
(the MCP tools beauty_people and beauty_make do exactly that).

How it works. `people` looks at a frame every few seconds of every clip, finds the faces and groups them into persons
A, B, C, ... by likeness, most seen first. `make` reads the compiled edit, and for every shot of footage in it follows
the faces through the frames, keeps the ones that are the chosen person, and writes a smoothed COPY of just that
stretch of the clip (with a second of handle either side) into "edit assets/beauty". The clips themselves are never
touched. The edit list is then pointed at the copies ("beauty:<clip>.<key>"), and every later compile does the same
by itself for the shots the copies cover (see `apply`, which dsl.finish calls).

The filter works inside the head-and-neck area of a face and only on pixels of that face's own skin colour, which it
measures between the eyes and the mouth, so it follows any skin tone and any light. Small dark and red marks are
evened out; eyes, brows, lips, hair, glasses and every clear edge are kept, and so is the fine grain of the picture,
so skin does not turn to wax. It works on the camera's own YUV picture at its own bit depth and writes the same
format with the same colour description, so a copy grades exactly like the clip it came from.

Faces are found and compared on this computer with two small open models (YuNet, MIT licence, and SFace, Apache 2.0,
both from the OpenCV model zoo), fetched once into ~/.vlogkit/models. Nothing is sent anywhere. The numbers that
describe the grouped faces stay in the footage folder's .vlogkit/people.json; `--remember` also keeps the main
person's in ~/.vlogkit/main_person.json so the next video can find them without asking. Delete either file to forget.
"""
import os, sys, json, math, hashlib, subprocess, datetime
from fractions import Fraction
import numpy as np
from . import lib as L

ALGO = "1"                  # part of every copy's key: raise it when the filter changes, so old copies are not reused
PAD = 1.0                   # seconds a copy keeps on both sides of what the edit shows (transitions, small retimes)
JOIN = 1.5                  # shots of one clip closer than this share a copy
REF = 420.0                 # face width in pixels at which the filter's sizes were tuned; every face is worked on at this size
SAME = 0.36                 # likeness (cosine) from which two faces count as one person, as SFace's authors give it
OUT = os.path.join(L.ASSETS, "beauty")
MANIFEST = os.path.join(L.DD, "beauty.json")
PEOPLE = os.path.join(L.DD, "people.json")
REMEMBERED = os.path.join(L.HOME, "main_person.json")
MODELS = {  # name: (address, sha256, size in MB). The address names one commit, so the file behind it cannot change.
    "face_detection_yunet_2023mar.onnx": ("https://github.com/opencv/opencv_zoo/raw/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
                                          "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4", 0.2),
    "face_recognition_sface_2021dec.onnx": ("https://github.com/opencv/opencv_zoo/raw/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
                                            "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79", 37),
}
# what the names ffprobe gives for a clip's colour mean as numbers in the picture stream itself
CODES = {"color_primaries": {"bt709": 1, "bt470bg": 5, "smpte170m": 6, "bt2020": 9, "smpte432": 12},
         "color_transfer": {"bt709": 1, "smpte170m": 6, "iec61966-2-1": 13, "bt2020-10": 14, "smpte2084": 16, "arib-std-b67": 18},
         "color_space": {"bt709": 1, "bt470bg": 5, "smpte170m": 6, "bt2020nc": 9}}


# ====================================================================== the edit list and the copies (needs no OpenCV)
def manifest():
    try:
        return json.load(open(MANIFEST))
    except (OSError, ValueError):
        return {}


def span(e, fps):
    """Seconds of its clip that a footage event can touch in a build: (from, to). A retimed shot is placed with its
    plain range first and then played faster, slower or backwards from one end of it, so both are inside."""
    s = e.get("os", e["s"]); n = e["n"]; x = abs(float(e.get("x", 1.0) or 1.0))
    if e["k"] == "f":
        return s / fps, (s + 1) / fps
    return min(s, s + n - n * x) / fps, max(s + n, s + n * x) / fps


def _original(e):
    """Undo a swap: the event shows its own clip again."""
    if "ocid" in e:
        e["cid"] = e.pop("ocid"); e["s"] = e.pop("os")


def _inside(ranges, lo, hi, tol=0.02):
    return any(a - tol <= lo and hi <= b + tol for a, b in ranges)


def apply(V, fps, man=None):
    """Point the footage events of an edit at the smoothed copies that cover them (and back at their own clips where
    none does any more). Returns counts: shots now on a copy, shots looked at that do not show the person, shots the
    beauty pass has not looked at yet, shots the script keeps as filmed (beauty=False)."""
    man = manifest() if man is None else man
    segs = [s for s in man.get("segments", []) if s.get("sig") == man.get("sig") and s["id"] in L.FILES]
    clear = man.get("clear", {}); n = {"on": 0, "clear": 0, "new": 0, "off": 0}
    for e in V:
        if e["k"] not in "vf":
            continue
        _original(e)
        if e.get("beauty") is False:
            n["off"] += 1; continue
        lo, hi = span(e, fps)
        seg = next((s for s in segs if s["cid"] == e["cid"] and s["t0"] - 0.02 <= lo and hi <= s["t1"] + 0.02), None)
        if seg:
            e["ocid"] = e["cid"]; e["os"] = e["s"]; e["cid"] = seg["id"]; e["s"] = e["s"] - seg["m"]; n["on"] += 1
        elif _inside(clear.get(e["cid"], []), lo, hi):
            n["clear"] += 1
        else:
            n["new"] += 1
    return n


def report(n, man=None):
    """What a compile says about the beauty pass: (lines, warnings)."""
    man = manifest() if man is None else man
    if not man.get("sig"):
        return [], []
    who = "everyone" if man.get("who") == "everyone" else f"person {man.get('who')}"
    out = [f"  beauty: {n['on']} shots use smoothed copies ({who}, strength {man.get('strength', 1.0):g}); {n['clear']} do not show them"
           + (f"; {n['off']} kept as filmed" if n["off"] else "")]
    warn = [f"beauty: {n['new']} shots are new or changed since beauty_make last ran and are shown as filmed: run beauty_make again"] if n["new"] else []
    return out, warn


# ====================================================================== tools
def _cv():
    try:
        import cv2
    except ImportError:
        raise SystemExit("the beauty pass needs OpenCV, which the server does without. Use the MCP tools beauty_people and beauty_make, or run\n"
                         "  uv run --project <vlogkit>/server --with opencv-python-headless vlogkit <folder> beauty ...")
    return cv2


def models(recognise=True):
    """Paths of the face models, fetched once (and checked against their known contents) into ~/.vlogkit/models."""
    d = os.environ.get("VLOGKIT_MODELS") or os.path.join(L.HOME, "models"); os.makedirs(d, exist_ok=True); out = []
    for name, (url, sha, mb) in list(MODELS.items())[:2 if recognise else 1]:
        p = os.path.join(d, name)
        if not os.path.exists(p):
            import urllib.request
            print(f"fetching the face model {name} ({mb:g} MB, once) ...", flush=True)
            try:
                with urllib.request.urlopen(url, timeout=60) as r, open(p + ".part", "wb") as f:
                    while True:
                        b = r.read(1 << 20)
                        if not b:
                            break
                        f.write(b)
            except Exception as e:
                raise SystemExit(f"could not fetch {name} ({type(e).__name__}: {e}). Download it from {url} and put it in {d}")
            if hashlib.sha256(open(p + ".part", "rb").read()).hexdigest() != sha:
                os.remove(p + ".part"); raise SystemExit(f"{name}: what came from {url} is not the expected file, so it was not kept")
            os.replace(p + ".part", p)
        elif hashlib.sha256(open(p, "rb").read()).hexdigest() != sha:
            raise SystemExit(f"{p} is not the expected file (damaged, or another version): delete it and run this again")
        out.append(p)
    return out


def vinfo(path):
    """What the beauty pass needs to know about a clip to read and write its frames exactly."""
    from .project import snap_fps, STD_FPS
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate,avg_frame_rate,start_time,pix_fmt,color_range,color_space,color_transfer,color_primaries,bit_rate:"
                        "stream_tags=rotate:stream_side_data=rotation:format=bit_rate", "-of", "json", path], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout); v = j["streams"][0]
    except (ValueError, KeyError, IndexError):
        raise SystemExit(f"{path}: no picture could be read")
    rot = 0
    for sd in v.get("side_data_list", []):
        if "rotation" in sd:
            rot = int(round(float(sd["rotation"])))
    if not rot and v.get("tags", {}).get("rotate"):
        rot = int(v["tags"]["rotate"])
    w, h = int(v["width"]), int(v["height"])
    if abs(rot) % 180 == 90:
        w, h = h, w
    rr = snap_fps(v.get("r_frame_rate", "0/1")); avg = snap_fps(v.get("avg_frame_rate", "0/1")); pf = v.get("pix_fmt") or "yuv420p"
    vfr = bool(rr and avg and rr != avg); fps = rr or avg or "30"
    if vfr:     # a phone clip with uneven frames is written with even ones, at the rate it was meant to have: the nominal
        # one when the real average is just under it (dropped frames), else the standard rate nearest to the average
        a = float(Fraction(avg)); near = min(STD_FPS, key=lambda s: abs(float(Fraction(s)) - a))
        fps = rr if rr in STD_FPS and a <= float(Fraction(rr)) <= 1.15 * a else near
    bits = 10 if any(b in pf for b in ("10", "12", "14", "16")) else 8
    try:
        start = float(v.get("start_time") or 0)
    except ValueError:
        start = 0.0
    try:
        br = float(v.get("bit_rate") or j.get("format", {}).get("bit_rate") or 0)
    except ValueError:
        br = 0.0
    return {"w": w, "h": h, "fps": fps, "rate": float(Fraction(fps)), "vfr": vfr, "start": start, "bits": bits,
            "raw": "yuv420p10le" if bits == 10 else ("yuvj420p" if pf.startswith("yuvj") else "yuv420p"), "bitrate": br,
            "colour": {k: v[k] for k in ("color_range", "color_space", "color_transfer", "color_primaries") if v.get(k) and v[k] != "unknown"}}


def _decode(path, info, t0, t1, pix, size=None):
    """ffmpeg command that gives the frames of [t0, t1) seconds, counted from the clip's first frame, as raw pictures.
    The seek only gets near; the cut is made on the frames' own time stamps (-copyts keeps them), so the same call
    always gives the same frames, whatever the file's start time or key-frame spacing."""
    half = 0.5 / info["rate"]; a, b = info["start"] + t0, info["start"] + t1
    if info["vfr"]:     # a phone clip with uneven frames is evened out, on a grid that starts exactly at t0 (it also drops what comes before).
        # Its time stamps are then whole frames, so the end is cut a quarter of a frame early: on the half it would round either way
        vf = [f"fps={info['fps']}:start_time={a:.6f}", f"trim=end={b - half / 2:.6f}", "setpts=PTS-STARTPTS"]
    else:
        vf = [f"trim=start={a - half:.6f}:end={b - half:.6f}", "setpts=PTS-STARTPTS"]
    if size:
        vf.append(f"scale={size[0]}:{size[1]}:flags=area")
    return ["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{max(0.0, t0 - 2.0):.3f}", "-copyts", "-i", path, "-map", "0:v:0", "-an",
            "-vf", ",".join(vf), "-f", "rawvideo", "-pix_fmt", pix, "-"]


_enc = {}
def _encoders():
    if not _enc:
        _enc["list"] = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return _enc["list"]


def _encode(info, dst):
    """ffmpeg command that takes raw pictures and writes the copy: HEVC at the clip's own size, rate, bit depth and
    colour description, at a bit rate above the clip's own so that what was not smoothed is not worn either."""
    W, H, bits = info["w"], info["h"], info["bits"]
    floor = 24e6 * (W * H) / (1920 * 1080) * math.sqrt(max(info["rate"], 12) / 30)
    rate = int(min(max(info["bitrate"] * 1.25, floor), 200e6)); enc = _encoders(); c = info["colour"]; col = []
    for flag, key in (("-color_range", "color_range"), ("-colorspace", "color_space"), ("-color_trc", "color_transfer"), ("-color_primaries", "color_primaries")):
        if c.get(key):
            col += [flag, c[key]]
    # the colour description is given for the raw pictures coming in as well as for the file going out: told only
    # about the output, ffmpeg takes the input for another standard and converts every pixel on the way
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", info["raw"], "-s", f"{W}x{H}", "-r", info["fps"]] + col + ["-i", "-", "-an"]
    if " hevc_videotoolbox " in enc:
        cmd += ["-c:v", "hevc_videotoolbox", "-profile:v", "main10" if bits == 10 else "main", "-pix_fmt", "p010le" if bits == 10 else "nv12",
                "-b:v", str(rate), "-tag:v", "hvc1"]; hevc = True
    elif " libx265 " in enc:
        cmd += ["-c:v", "libx265", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p10le" if bits == 10 else "yuv420p", "-tag:v", "hvc1",
                "-x265-params", "log-level=error"]; hevc = True
    else:                                   # an ffmpeg without an HEVC encoder: 8 bits, which every editor reads
        cmd += ["-c:v", "libx264", "-preset", "fast", "-crf", "13", "-pix_fmt", "yuv420p"]; hevc = False
    cmd += col; code = {k: CODES[k].get(c.get(k)) for k in CODES}
    if hevc and all(code.values()):         # in the picture stream too, so every program reads the copy like the clip
        cmd += ["-bsf:v", f"hevc_metadata=colour_primaries={code['color_primaries']}:transfer_characteristics={code['color_transfer']}:matrix_coefficients={code['color_space']}"]
    return cmd + ["-movflags", "+faststart", "-f", "mp4", dst]


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ====================================================================== the filter
def soften_face(Y, U, V, box, strength=1.0, scale=1.0, maxv=255, tone=None, avoid=()):
    """Even out the skin of one face, in place. Y (H x W), U and V (H/2 x W/2) are the frame's planes in code values;
    box = (x, y, w, h) of the face in Y pixels; scale = code values per 8-bit step (4 for 10 bits); tone = the skin
    colour this face had in earlier frames (it steadies the measure); avoid = boxes of other people's faces, which
    are left alone where they reach into this one's area. Returns (tone, share of the frame changed)."""
    cv2 = _cv(); H, W = Y.shape; x, y, w, h = (float(v) for v in box)
    if w < 12 or h < 12:
        return tone, 0.0
    cx, cy, rx, ry = x + w / 2, y + h * 0.62, w * 0.92, h * 1.12               # head and neck
    ws = min(1.0, 0.5 * REF / w)                                                # every face is worked on about 210 px wide ...
    k = min(1.0, w * ws / (0.5 * REF))                                          # ... and one smaller than that at its own size, with smaller brushes
    mg = 34 * k / ws
    X0 = max(0, int(cx - rx - mg)) & ~1; X1 = min(W, (int(cx + rx + mg) + 2) & ~1)
    Y0 = max(0, int(cy - ry - mg)) & ~1; Y1 = min(H, (int(cy + ry + mg) + 2) & ~1)
    fw, fh = X1 - X0, Y1 - Y0
    if fw < 16 or fh < 16:
        return tone, 0.0
    a = Y[Y0:Y1, X0:X1].astype(np.float32) / scale
    cu = U[Y0 // 2:Y1 // 2, X0 // 2:X1 // 2].astype(np.float32) / scale; cv = V[Y0 // 2:Y1 // 2, X0 // 2:X1 // 2].astype(np.float32) / scale
    cw, ch = max(8, int(round(fw * ws))), max(8, int(round(fh * ws))); sx, sy = cw / fw, ch / fh
    ah = cv2.resize(a, (cw, ch), interpolation=cv2.INTER_AREA) if ws < 1 else a
    ic = cv2.INTER_AREA if cw < cu.shape[1] else cv2.INTER_LINEAR
    uh = cv2.resize(cu, (cw, ch), interpolation=ic); vh = cv2.resize(cv, (cw, ch), interpolation=ic)
    # --- this face's skin colour, measured between the eyes and the mouth
    bx0, bx1 = int((x + 0.25 * w - X0) * sx), int((x + 0.75 * w - X0) * sx); by0, by1 = int((y + 0.38 * h - Y0) * sy), int((y + 0.78 * h - Y0) * sy)
    bx0, bx1, by0, by1 = max(0, bx0), min(cw, bx1), max(0, by0), min(ch, by1); new = None
    if bx1 - bx0 >= 3 and by1 - by0 >= 3:
        ok = (ah[by0:by1, bx0:bx1] > 30) & (ah[by0:by1, bx0:bx1] < 245)
        if int(ok.sum()) >= 12:
            su, sv = uh[by0:by1, bx0:bx1][ok], vh[by0:by1, bx0:bx1][ok]; mu, mv = float(np.median(su)), float(np.median(sv))
            new = (mu, mv, float(np.clip(4.0 * 1.4826 * np.median(np.abs(su - mu)), 10, 16)), float(np.clip(4.0 * 1.4826 * np.median(np.abs(sv - mv)), 10, 16)))
    if new and tone:
        tone = tuple(0.75 * p + 0.25 * q for p, q in zip(tone, new))
    tone = tone or new
    if not tone:
        return None, 0.0
    mu, mv, ru, rv = tone
    du = (uh - mu) / ru; dv = vh - mv; dv = np.where(dv > 0, dv / (1.7 * rv), dv / rv)   # marks are redder than the skin around them: more room that way
    skin = (1 - sstep(0.75, 1.15, np.sqrt(du * du + dv * dv))) * sstep(22, 40, ah) * (1 - sstep(238, 250, ah))
    el = np.zeros((ch, cw), np.float32)
    cv2.ellipse(el, (int((cx - X0) * sx), int((cy - Y0) * sy)), (max(1, int(rx * sx)), max(1, int(ry * sy))), 0, 0, 360, 1.0, -1)
    for ox, oy, ow, oh in avoid:                # someone else's face next to this one
        cv2.ellipse(el, (int((ox + ow / 2 - X0) * sx), int((oy + oh / 2 - Y0) * sy)), (max(1, int(ow * 0.62 * sx)), max(1, int(oh * 0.75 * sy))), 0, 0, 360, 0.0, -1)
    mw = cv2.GaussianBlur(skin.astype(np.float32), (0, 0), max(1.0, 3 * k)) * cv2.GaussianBlur(el, (0, 0), max(2.0, 9 * k)) * min(1.0, strength)
    if float(mw.max()) < 0.05:
        return tone, 0.0
    # only the part of the area that holds skin is worked on (the filters below are the slow part)
    yy, xx = np.where(mw > 0.02); pd = int(16 * k) + 4; q0, q1, p0, p1 = max(0, yy.min() - pd), min(ch, yy.max() + pd + 1), max(0, xx.min() - pd), min(cw, xx.max() + pd + 1)
    if ws < 1 or (q1 - q0, p1 - p0) != (ch, cw):
        # the same area at full size: whole chroma pixels, so its edges fall on even rows and columns
        nx0 = X0 + (int(p0 / sx) & ~1); nx1 = min(X1, X0 + ((int(math.ceil(p1 / sx)) + 1) & ~1)); ny0 = Y0 + (int(q0 / sy) & ~1); ny1 = min(Y1, Y0 + ((int(math.ceil(q1 / sy)) + 1) & ~1))
        p0, p1, q0, q1 = int(round((nx0 - X0) * sx)), int(round((nx1 - X0) * sx)), int(round((ny0 - Y0) * sy)), int(round((ny1 - Y0) * sy))
        a = a[ny0 - Y0:ny1 - Y0, nx0 - X0:nx1 - X0]; cu = cu[(ny0 - Y0) // 2:(ny1 - Y0) // 2, (nx0 - X0) // 2:(nx1 - X0) // 2]; cv = cv[(ny0 - Y0) // 2:(ny1 - Y0) // 2, (nx0 - X0) // 2:(nx1 - X0) // 2]
        ah = ah[q0:q1, p0:p1]; uh = uh[q0:q1, p0:p1]; vh = vh[q0:q1, p0:p1]; mw = np.ascontiguousarray(mw[q0:q1, p0:p1])
        X0, X1, Y0, Y1 = nx0, nx1, ny0, ny1; fw, fh = X1 - X0, Y1 - Y0
        if min(fw, fh, q1 - q0, p1 - p0) < 8:
            return tone, 0.0
    # --- luma. The marks live in the middle sizes: they are taken out at the working size with two edge-keeping
    #     passes, and the pixel-level grain of the full-size picture is left alone so skin does not turn to wax.
    ahc = np.ascontiguousarray(ah)
    sh = cv2.bilateralFilter(ahc, 0, 17.0 * strength, max(1.2, 5.0 * k)); sh = cv2.bilateralFilter(sh, 0, 12.0 * strength, max(1.5, 8.0 * k))
    # lines are not marks: glasses rims, lash and lip lines and strands of hair have one clear direction, spots have
    # none. Where the picture is strongly line-like the filter backs off, so those stay crisp.
    g = cv2.GaussianBlur(ahc, (0, 0), 0.8); gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3) / 8; gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3) / 8
    si = max(1.0, 2.2 * k); jxx = cv2.GaussianBlur(gx * gx, (0, 0), si); jyy = cv2.GaussianBlur(gy * gy, (0, 0), si); jxy = cv2.GaussianBlur(gx * gy, (0, 0), si)
    root = np.sqrt((jxx - jyy) ** 2 + 4 * jxy * jxy); l1 = (jxx + jyy + root) / 2; l2 = (jxx + jyy - root) / 2
    keep = sstep(0.55, 0.85, (l1 - l2) / (l1 + l2 + 1e-4)) * sstep(1.6, 3.6, np.sqrt(np.maximum(l1, 0)))
    d = (ahc - sh) * (1 - keep); m = mw
    if ws < 1:
        d = cv2.resize(d, (fw, fh), interpolation=cv2.INTER_CUBIC); m = cv2.resize(mw, (fw, fh), interpolation=cv2.INTER_LINEAR)
        keep = cv2.resize(keep, (fw, fh), interpolation=cv2.INTER_LINEAR)
    out = a - np.where(d < 0, 0.92, 0.72) * d                                   # dark marks go almost fully, highlights a little less
    if ws < 1:                                                                  # specks too small for the working-size pass
        fine = out - cv2.GaussianBlur(out, (0, 0), 0.8 / ws)
        out = out - (0.50 * np.minimum(fine, 0) + 0.20 * np.maximum(fine, 0)) * (1 - keep)
    Y[Y0:Y1, X0:X1] = np.clip(np.rint((a * (1 - m) + out * m) * scale), 0, maxv).astype(Y.dtype)
    # --- chroma: red marks. Edge-keeping, so lips keep their colour
    for P, ph, c in ((U, uh, cu), (V, vh, cv)):
        dl = (cv2.bilateralFilter(np.ascontiguousarray(ph), 0, 5.0 * strength, max(1.5, 7.0 * k)) - ph) * mw
        if dl.shape != c.shape:
            dl = cv2.resize(dl, (c.shape[1], c.shape[0]), interpolation=cv2.INTER_AREA if dl.shape[1] > c.shape[1] else cv2.INTER_LINEAR)
        P[Y0 // 2:Y1 // 2, X0 // 2:X1 // 2] = np.clip(np.rint((c + dl) * scale), 0, maxv).astype(P.dtype)
    return tone, float(m.sum()) / (W * H)


# ====================================================================== following faces through a stretch of a clip
def _asize(info, long=960):
    w, h = info["w"], info["h"]; f = long / max(w, h)
    return (w, h) if f >= 1 else (max(2, int(round(w * f / 2)) * 2), max(2, int(round(h * f / 2)) * 2))


def _see(im):
    """Night shots: help the detector see."""
    mean = float(im[::8, ::8].mean())
    return im if mean >= 60 else np.clip(im.astype(np.float32) * min(3.0, 70.0 / max(8.0, mean)), 0, 255).astype(np.uint8)


def _iou(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1]); x1, y1 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    i = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    return i / (a[2] * a[3] + b[2] * b[3] - i + 1e-6)


def _feature(rec, im, row):
    f = rec.feature(rec.alignCrop(im, row))[0].astype(np.float32)
    return f / (float(np.linalg.norm(f)) + 1e-9)


def likeness(feats, target):
    """How alike a set of face descriptions is to a person: the best match against that person's examples."""
    if not len(feats):
        return 0.0
    return float((np.asarray(feats, np.float32) @ np.asarray(target, np.float32).T).max())


def follow(path, info, t0, t1, target, det_model, rec):
    """Faces in the frames of [t0, t1) of a clip, joined from frame to frame into tracks; the tracks that are the
    target person (target = that person's face descriptions; None = everyone) are returned as
    {frame: [(track, (x, y, w, h) as shares of the frame)]}, steadied over time, with the frame count and what was seen."""
    cv2 = _cv(); aw, ah = _asize(info); det = cv2.FaceDetectorYN.create(det_model, "", (aw, ah), 0.6, 0.3, 50)
    p = subprocess.Popen(_decode(path, info, t0, t1, "bgr24", (aw, ah)), stdout=subprocess.PIPE); size = aw * ah * 3
    tracks = []; j = 0
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        im = _see(np.frombuffer(buf, np.uint8).reshape(ah, aw, 3)); _, fs = det.detect(im)
        dets = [] if fs is None else [r for r in fs if r[2] >= 0.035 * aw and r[3] > 0]
        live = [t for t in tracks if j - t["last"] <= 15]; pairs = sorted(((_iou(t["box"], r[:4]), ti, di) for ti, t in enumerate(live) for di, r in enumerate(dets)), reverse=True)
        used_t, used_d = set(), set()
        for v, ti, di in pairs:
            if v < 0.2:
                break
            if ti in used_t or di in used_d:
                continue
            used_t.add(ti); used_d.add(di); t = live[ti]; r = dets[di]; t["f"][j] = tuple(float(c) for c in r[:4]); t["box"] = t["f"][j]; t["last"] = j
            t["new"] = r
        for di, r in enumerate(dets):
            if di not in used_d:
                b = tuple(float(c) for c in r[:4]); tracks.append({"f": {j: b}, "box": b, "last": j, "feat": [], "at": -99, "new": r})
        if target is not None:
            for t in tracks:                                    # a description of the face every few frames, while it is large and clear enough to tell
                r = t.pop("new", None)
                if r is not None and r[2] >= 36 and r[14] >= 0.7 and j - t["at"] >= 4 and len(t["feat"]) < 16:
                    t["feat"].append(_feature(rec, im, r)); t["at"] = j
        j += 1
    p.wait(); n = j; out = {}; avoid = {}; seen = {"faces": len([t for t in tracks if len(t["f"]) >= 3]), "main": 0, "best": 0.0}
    for ti, t in enumerate(tracks):
        if len(t["f"]) < 3:
            continue                                            # a flicker, not a face
        like = likeness(t["feat"], target) if target is not None else 1.0; seen["best"] = max(seen["best"], like)
        main = like >= SAME; seen["main"] += main; ks = sorted(t["f"]); box = {}
        for a, b in zip(ks, ks[1:]):                            # frames between two sightings: the face moved from one to the other
            for q in range(a, b):
                u = (q - a) / (b - a); box[q] = tuple(t["f"][a][i] * (1 - u) + t["f"][b][i] * u for i in range(4))
        box[ks[-1]] = t["f"][ks[-1]]
        for q in range(max(0, ks[0] - 4), ks[0]): box[q] = t["f"][ks[0]]             # and it was there a moment before and after
        for q in range(ks[-1] + 1, min(n, ks[-1] + 5)): box[q] = t["f"][ks[-1]]
        for q in box:                                           # steadied: the mean of five frames
            nb = [box[r] for r in range(q - 2, q + 3) if r in box]; b = tuple(sum(v[i] for v in nb) / len(nb) for i in range(4))
            b = (b[0] / aw, b[1] / ah, b[2] / aw, b[3] / ah)
            if main:
                out.setdefault(q, []).append((ti, b))
            else:
                avoid.setdefault(q, []).append(b)               # somebody else: the person's smoothing keeps off this face
    return out, n, seen, {q: v for q, v in avoid.items() if q in out}


def write_copy(path, info, t0, t1, faces, n, strength, dst, avoid=None):
    """Write [t0, t1) of a clip to dst with the given faces smoothed (avoid = other people's faces, by frame, to keep
    off). Returns the number of frames changed."""
    W, H = info["w"], info["h"]; ten = info["bits"] == 10; dt = np.uint16 if ten else np.uint8; scale, maxv = (4.0, 1023) if ten else (1.0, 255)
    ys, cs = W * H, (W // 2) * (H // 2); size = (ys + 2 * cs) * (2 if ten else 1); tmp = dst + ".part"
    dec = subprocess.Popen(_decode(path, info, t0, t1, info["raw"]), stdout=subprocess.PIPE)
    enc = subprocess.Popen(_encode(info, tmp), stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    tones = {}; j = done = 0
    try:
        while True:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            if j in faces:
                fr = np.frombuffer(buf, dt).copy(); Y = fr[:ys].reshape(H, W); U = fr[ys:ys + cs].reshape(H // 2, W // 2); V = fr[ys + cs:].reshape(H // 2, W // 2); ch = 0.0
                keep = [(x * W, y * H, w * W, h * H) for x, y, w, h in (avoid or {}).get(j, [])]
                for tid, (bx, by, bw, bh) in faces[j]:
                    tones[tid], c = soften_face(Y, U, V, (bx * W, by * H, bw * W, bh * H), strength, scale, maxv, tones.get(tid), keep); ch += c
                if ch:
                    buf = fr.tobytes(); done += 1
            enc.stdin.write(buf); j += 1
        enc.stdin.close(); err = enc.stderr.read().decode("utf-8", "replace"); enc.wait(); dec.wait()
    except BrokenPipeError:
        err = enc.stderr.read().decode("utf-8", "replace"); enc.wait(); dec.kill()
    if enc.returncode or j != n:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise SystemExit(f"could not write {os.path.basename(dst)}: {j} of {n} frames, encoder said: {err.strip()[-300:] or 'nothing'}")
    os.replace(tmp, dst); return done


# ====================================================================== who is in the footage
def _grab(path, t, size, crop=None):
    vf = (f"crop={crop[2]}:{crop[3]}:{crop[0]}:{crop[1]}," if crop else "") + f"scale={size[0]}:{size[1]}:flags=area"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{max(0, t):.3f}", "-i", path, "-frames:v", "1", "-an", "-vf", vf,
                          "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(size[1], size[0], 3) if len(raw) == size[0] * size[1] * 3 else None


def _remembered():
    try:
        return np.asarray(json.load(open(REMEMBERED))["faces"], np.float32)
    except (OSError, ValueError, KeyError):
        return None


def people(again=False):
    """Group the faces of the footage into persons and draw them. Returns the people file's contents."""
    ids = sorted(L.PROJECT.get("clips", {}))
    if not again and os.path.exists(PEOPLE):
        try:
            old = json.load(open(PEOPLE))
            if old.get("clips") == ids:
                return old
        except ValueError:
            pass
    cv2 = _cv(); det_model, rec_model = models(); rec = cv2.FaceRecognizerSF.create(rec_model, "")
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image, ImageDraw
    jobs = []
    for cid in ids:
        d = L.clip_dur(cid); step = 3 if d < 30 else 5 if d < 90 else 8 if d < 240 else 12; t = min(1.0, d / 3); k = 0
        while t < d - 0.1 and k < 60:
            jobs.append((cid, t)); t += step; k += 1
    sizes = {cid: _asize({"w": L.CLIPS[cid]["w"], "h": L.CLIPS[cid]["h"]}) for cid in ids}
    with ThreadPoolExecutor(6) as ex:
        ims = list(ex.map(lambda j: _grab(L.FILES[j[0]], j[1], sizes[j[0]]), jobs))
    dets = {}; found = []                                       # one detector per frame size
    for (cid, t), im in zip(jobs, ims):
        if im is None:
            continue
        aw, ah = sizes[cid]
        if (aw, ah) not in dets:
            dets[(aw, ah)] = cv2.FaceDetectorYN.create(det_model, "", (aw, ah), 0.8, 0.3, 50)
        im = _see(im); _, fs = dets[(aw, ah)].detect(im)
        for r in ([] if fs is None else fs):
            if r[2] < 40 or r[3] < 40:
                continue
            x, y, w, h = (float(v) for v in r[:4]); s = int(max(w, h) * 1.5); x0 = int(min(max(0, x + w / 2 - s / 2), max(0, aw - s))); y0 = int(min(max(0, y + h / 2 - s / 2), max(0, ah - s)))
            thumb = cv2.resize(np.ascontiguousarray(im[y0:y0 + s, x0:x0 + s]), (132, 132), interpolation=cv2.INTER_AREA)
            found.append({"cid": cid, "t": round(t, 2), "f": _feature(rec, im, r), "size": h / ah, "q": float(w * h * r[14]), "thumb": thumb[:, :, ::-1]})
    groups = []
    for a in sorted(found, key=lambda a: -a["q"]):              # the clearest faces first: they make the best centres
        best = max(groups, key=lambda g: float(a["f"] @ (g["sum"] / np.linalg.norm(g["sum"]))), default=None)
        if best is not None and float(a["f"] @ (best["sum"] / np.linalg.norm(best["sum"]))) >= SAME + 0.02:
            best["m"].append(a); best["sum"] = best["sum"] + a["f"]
        else:
            groups.append({"m": [a], "sum": a["f"].copy()})
    merged = True
    while merged:                                               # two groups whose centres are alike are one person seen two ways
        merged = False
        for i in range(len(groups)):
            for k in range(i + 1, len(groups)):
                ci, ck = groups[i]["sum"] / np.linalg.norm(groups[i]["sum"]), groups[k]["sum"] / np.linalg.norm(groups[k]["sum"])
                if float(ci @ ck) >= SAME + 0.08:
                    groups[i]["m"] += groups[k]["m"]; groups[i]["sum"] = groups[i]["sum"] + groups[k]["sum"]; del groups[k]; merged = True; break
            if merged:
                break
    keep = [g for g in groups if len(g["m"]) >= 2] or groups
    keep.sort(key=lambda g: -sum(min(a["size"], 0.6) for a in g["m"])); keep = keep[:12]; mine = _remembered(); out = []
    for i, g in enumerate(keep):
        c = g["sum"] / np.linalg.norm(g["sum"]); ex = [c]; pool = sorted(g["m"], key=lambda a: -a["q"])[:40]
        while pool and len(ex) < 12:                            # examples that differ from each other: the person from several sides
            a = min(pool, key=lambda a: max(float(a["f"] @ e) for e in ex)); ex.append(a["f"]); pool.remove(a)
        out.append({"id": chr(65 + i), "frames": len(g["m"]), "clips": sorted({a["cid"] for a in g["m"]}), "size": round(float(np.mean([a["size"] for a in g["m"]])), 3),
                    "faces": [[round(float(v), 5) for v in e] for e in ex], "remembered": bool(mine is not None and likeness(ex, mine) >= SAME + 0.04)})
    res = {"v": 1, "clips": ids, "sampled": len(jobs), "others": len(groups) - len(keep), "people": out}
    json.dump(res, open(PEOPLE, "w"))
    # the sheet: a row per person
    cols = 9; cell = 132; lab = 250; sheet = Image.new("RGB", (lab + cols * cell, max(1, len(keep)) * cell), (18, 18, 18)); d = ImageDraw.Draw(sheet)
    for i, (g, p) in enumerate(zip(keep, out)):
        y = i * cell; d.text((14, y + 14), f"person {p['id']}", fill=(255, 220, 90)); d.text((14, y + 36), f"in {len(p['clips'])} clips, {p['frames']} of the frames looked at", fill=(230, 230, 230))
        d.text((14, y + 54), f"face about {p['size'] * 100:.0f}% of the frame's height", fill=(230, 230, 230))
        if p["remembered"]:
            d.text((14, y + 78), "the remembered main person", fill=(120, 230, 140))
        shown = sorted(g["m"], key=lambda a: -a["q"])[:60]; shown = sorted(shown[::max(1, len(shown) // cols)][:cols], key=lambda a: (a["cid"], a["t"]))
        for k, a in enumerate(shown):
            im = Image.fromarray(np.ascontiguousarray(a["thumb"])); dd = ImageDraw.Draw(im); t = f"{a['cid']} {a['t']:.0f}s"
            dd.rectangle([0, 0, 6 * len(t) + 6, 13], fill=(0, 0, 0)); dd.text((3, 1), t, fill=(255, 255, 0)); sheet.paste(im, (lab + k * cell, y))
    os.makedirs(os.path.join(L.DD, "sheets"), exist_ok=True); sp = os.path.join(L.DD, "sheets", "people.jpg"); sheet.save(sp, quality=85); res["sheet"] = sp
    return res


def people_report(res):
    if not res["people"]:
        return f"no faces were found in the {res['sampled']} frames looked at ({len(res['clips'])} clips)"
    out = [f"people in the footage ({res['sampled']} frames of {len(res['clips'])} clips looked at), most seen first:"]
    for p in res["people"]:
        out.append(f"  {p['id']}  in {len(p['clips'])} clips ({', '.join(p['clips'][:14])}{' ...' if len(p['clips']) > 14 else ''}), {p['frames']} frames, "
                   f"face about {p['size'] * 100:.0f}% of the frame's height" + ("   <- the remembered main person" if p["remembered"] else ""))
    if res.get("others"):
        out.append(f"  and {res['others']} more faces seen once or rarely")
    sp = res.get("sheet") or os.path.join(L.DD, "sheets", "people.jpg")
    out.append(f"sheet: {sp}  (a row per person; each face is labelled 'clip seconds')")
    out.append("The main person of a vlog is whoever holds the camera and talks to it: look at the sheet, then beauty_make(who=<letter>).")
    return "\n".join(out)


# ====================================================================== the pass
def _wanted(E, man):
    """{clip: [(from, to)]}: the stretches the edit shows that no copy covers yet, with handles, joined where close."""
    fps = E["fps"]; segs = [s for s in man.get("segments", []) if s.get("sig") == man.get("sig") and os.path.exists(os.path.join(L.SRC, s["file"]))]
    want = {}
    for e in E["v"]:
        if e["k"] not in "vf" or e.get("beauty") is False:
            continue
        cid = e.get("ocid", e["cid"]); lo, hi = span(e, fps)
        if any(s["cid"] == cid and s["t0"] - 0.02 <= lo and hi <= s["t1"] + 0.02 for s in segs) or _inside(man.get("clear", {}).get(cid, []), lo, hi):
            continue
        want.setdefault(cid, []).append((lo, hi))
    out = {}
    for cid, spans in want.items():
        d = L.clip_dur(cid); joined = []
        for lo, hi in sorted(spans):
            lo, hi = max(0.0, lo - PAD), min(d, hi + PAD)
            if joined and lo <= joined[-1][1] + JOIN:
                joined[-1][1] = max(joined[-1][1], hi)
            else:
                joined.append([lo, hi])
        out[cid] = [(math.floor(lo * fps) / fps, hi) for lo, hi in joined if hi - lo > 0.05]     # starts on a timeline frame: the shift is then a whole number of them
    return out


def _target(who):
    """-> (name shown, face descriptions or None for everyone, note)"""
    if who == "everyone":
        return "everyone", None, ""
    res = people(); ps = {p["id"]: p for p in res["people"]}
    if not ps:
        raise SystemExit("no faces were found in the footage, so there is nobody to smooth. Use who=\"everyone\" to treat any face the shots do show.")
    note = ""
    if not who:
        p = next((p for p in res["people"] if p["remembered"]), None)
        note = "the remembered main person" if p else "the person seen most; check the people sheet that this is the main person"
        p = p or res["people"][0]
    elif who.upper() in ps:
        p = ps[who.upper()]
    else:
        raise SystemExit(f"no person {who!r}: beauty_people found {', '.join(ps)} (or use \"everyone\")")
    return p["id"], np.asarray(p["faces"], np.float32), note


def make(who="", strength=1.0, remember=False):
    edl = os.path.join(L.DD, "edl.json")
    if not os.path.exists(edl):
        raise SystemExit("no compiled edit yet: the beauty pass smooths the shots an edit shows. Run edit_build first.")
    strength = float(strength)
    if not 0.2 <= strength <= 1.6:
        raise SystemExit("strength runs from 0.2 (barely there) to 1.6 (heavy); 1.0 is the usual")
    cv2 = _cv(); name, target, note = _target(who); E = json.load(open(edl)); fps = E["fps"]
    det_model = models(target is not None)[0]; rec_model = models()[1] if target is not None else None
    sig = hashlib.md5(json.dumps([ALGO, round(strength, 3), "everyone" if target is None else [round(float(v), 4) for v in target[0]]]).encode()).hexdigest()[:10]
    man = manifest()
    if man.get("sig") != sig:
        man["clear"] = {}                                       # what was looked at for another person or strength says nothing now
    man.update(v=1, sig=sig, who=name, strength=strength); man.setdefault("segments", []); man.setdefault("clear", {})
    want = _wanted(E, man); os.makedirs(OUT, exist_ok=True); todo = [(cid, a, b) for cid, spans in sorted(want.items()) for a, b in spans]
    print(f"beauty pass for {'everyone' if target is None else 'person ' + name}{' (' + note + ')' if note else ''}, strength {strength:g}: "
          f"{len(todo)} stretches of {len(want)} clips to look at", flush=True)

    def one(job):
        cid, a, b = job; path = L.FILES[cid]; info = vinfo(path)
        if info["w"] % 2 or info["h"] % 2:
            return job, None, f"{cid}: its picture is {info['w']}x{info['h']}, an odd size the pass cannot write: left as filmed"
        rec = cv2.FaceRecognizerSF.create(rec_model, "") if rec_model else None
        faces, n, seen, avoid = follow(path, info, a, b, target, det_model, rec)
        if n < 2:
            return job, None, f"{cid} {a:.1f}-{b:.1f}s: no frames could be read"
        end = a + n / info["rate"]
        if not faces:
            return job, {"clear": [round(a, 4), round(end, 4)]}, (f"{cid} {a:.1f}-{end:.1f}s: " + ("no face" if not seen["faces"] else
                         f"{seen['faces']} face{'s' if seen['faces'] > 1 else ''}, none of them person {name} (closest likeness {seen['best']:.2f}, {SAME} needed)"))
        m = int(round(a * fps)); key = hashlib.md5(json.dumps([sig, os.path.basename(path), os.path.getsize(path), m, n]).encode()).hexdigest()[:6]
        rel = os.path.join("edit assets", "beauty", f"{cid.replace(':', '_')} beauty {key}.mp4"); dst = os.path.join(L.SRC, rel)
        done = write_copy(path, info, a, b, faces, n, strength, dst, avoid) if not os.path.exists(dst) else -1
        big = max(faces, key=lambda q: max(bx[1][2] * bx[1][3] for bx in faces[q]))
        seg = {"id": f"beauty:{cid}.{key}", "cid": cid, "file": rel, "sig": sig, "m": m, "t0": round(m / fps, 5), "t1": round(m / fps + n / info["rate"], 5),
               "frames": n, "dur": round(n / info["rate"], 4), "w": info["w"], "h": info["h"], "fps": info["fps"], "smoothed": done if done >= 0 else len(faces),
               "look": [big, [round(v, 4) for v in max(faces[big], key=lambda bx: bx[1][2] * bx[1][3])[1]]], "hdr": info["colour"].get("color_transfer") in ("arib-std-b67", "smpte2084")}
        return job, {"seg": seg}, f"{cid} {a:.1f}-{end:.1f}s: {seg['smoothed']} of {n} frames smoothed" + (" (copy already there)" if done < 0 else "")

    from concurrent.futures import ThreadPoolExecutor
    new = []; failed = 0
    with ThreadPoolExecutor(3) as ex:
        for (cid, a, b), res, line in ex.map(one, todo):
            print("  " + line, flush=True)
            if res is None:
                failed += 1
            elif "clear" in res:
                man["clear"].setdefault(cid, []).append(res["clear"])
            else:
                man["segments"] = [s for s in man["segments"] if s["id"] != res["seg"]["id"]] + [res["seg"]]; new.append(res["seg"])
    json.dump(man, open(MANIFEST, "w"), indent=1)
    # the copies exist from here on: make them known in this process too, then point the edit list at them
    for s in man["segments"]:
        f = os.path.join(L.SRC, s["file"])
        if os.path.exists(f) and s["id"] not in L.FILES:
            L.register_beauty(s)
    st = os.stat(edl); n = apply(E["v"], fps, man); json.dump(E, open(edl, "w"), ensure_ascii=False)
    os.utime(edl, (st.st_atime, st.st_mtime))                   # same edit, same graphics and sound: the builds must not take it for a new compile
    lines, warn = report(n, man); print("\n".join(l.strip() for l in lines + warn))
    used = [s for s in man["segments"] if s.get("sig") == sig and any(e.get("cid") == s["id"] for e in E["v"])]
    if used:
        print("before and after, to look at: " + sheet(used))
        if any(s.get("hdr") for s in used):
            print("NOTE some of these clips are HDR (HLG or PQ): compare a smoothed shot with its neighbours in the editor, the copy must look like the clip")
    if remember and target is not None:
        os.makedirs(L.HOME, exist_ok=True)
        json.dump({"faces": [[round(float(v), 5) for v in f] for f in target], "date": datetime.date.today().isoformat(), "from": L.TITLE}, open(REMEMBERED, "w"))
        print(f"remembered as the main person for later videos ({REMEMBERED}; delete the file to forget)")
    old = [s for s in man["segments"] if s.get("sig") != sig]
    if old:
        print(f"{len(old)} copies made for another person or strength are still in {OUT}: nothing uses them now")
    print("BEAUTY DONE" + (f" with {failed} stretches left as filmed" if failed else "") + ": build in the editor now (resolve_build or capcut_build); a later edit_build keeps using the copies")


def sheet(segs, most=12):
    """A picture of each smoothed shot's clearest face, before (left) and after (right)."""
    from PIL import Image, ImageDraw
    cell = 300; segs = segs[:most]; cols = min(3, len(segs)); rows = (len(segs) + cols - 1) // cols
    out = Image.new("RGB", (cols * cell * 2, rows * cell), (18, 18, 18))
    for i, s in enumerate(segs):
        j, (bx, by, bw, bh) = s["look"]; W, H = s["w"], s["h"]; side = int(min(W, H, max(bw * W * 1.7, bh * H * 1.5))) & ~1
        x0 = int(min(max(0, (bx + bw / 2) * W - side / 2), W - side)) & ~1; y0 = int(min(max(0, (by + bh / 2) * H - side / 2), H - side)) & ~1
        rate = float(Fraction(s["fps"])); t = j / rate
        for k, (path, tt, lab) in enumerate(((L.FILES[s["cid"]], s["t0"] + t, f"{s['cid']} {s['t0'] + t:.1f}s as filmed"), (os.path.join(L.SRC, s["file"]), t, "smoothed"))):
            a = _grab(path, tt, (cell, cell), (x0, y0, side, side)); im = Image.fromarray(np.ascontiguousarray(a[:, :, ::-1])) if a is not None else Image.new("RGB", (cell, cell), (40, 0, 0))
            d = ImageDraw.Draw(im); d.rectangle([0, 0, 6 * len(lab) + 6, 13], fill=(0, 0, 0)); d.text((3, 1), lab, fill=(255, 255, 0))
            out.paste(im, (((i % cols) * 2 + k) * cell, (i // cols) * cell))
    os.makedirs(os.path.join(L.DD, "sheets"), exist_ok=True); p = os.path.join(L.DD, "sheets", "beauty.jpg"); out.save(p, quality=92); return p


def status():
    man = manifest()
    if not man.get("sig"):
        print("no beauty pass has been made for this folder"); return
    segs = [s for s in man.get("segments", []) if s.get("sig") == man["sig"]]
    print(f"beauty pass: {'everyone' if man.get('who') == 'everyone' else 'person ' + str(man.get('who'))}, strength {man.get('strength', 1.0):g}; "
          f"{len(segs)} copies, {sum(s['dur'] for s in segs):.0f}s in all, in {OUT}")
    for s in sorted(segs, key=lambda s: (s["cid"], s["t0"])):
        print(f"  {s['id']}  clip {s['cid']} {s['t0']:.1f}-{s['t1']:.1f}s, {s['smoothed']} of {s['frames']} frames smoothed" + ("" if s["id"] in L.FILES else "  (FILE MISSING)"))
    edl = os.path.join(L.DD, "edl.json")
    if os.path.exists(edl):
        E = json.load(open(edl)); print(f"the compiled edit shows {sum(1 for e in E['v'] if 'ocid' in e)} shots from these copies")


def selftest():
    """The filter on a drawn face: marks must go, a thin dark line (a glasses rim) must stay, the rest of the frame must not change."""
    cv2 = _cv(); W, H = 1280, 720; rng = np.random.default_rng(7)
    Y = np.full((H, W), 380, np.float32); U = np.full((H // 2, W // 2), 512, np.float32); V = np.full((H // 2, W // 2), 512, np.float32)
    box = (430, 120, 420, 480); cx, cy = 640, 360
    cv2.ellipse(Y, (cx, cy), (200, 250), 0, 0, 360, 600.0, -1); cv2.ellipse(U, (cx // 2, cy // 2), (100, 125), 0, 0, 360, 440.0, -1); cv2.ellipse(V, (cx // 2, cy // 2), (100, 125), 0, 0, 360, 600.0, -1)
    Y += rng.normal(0, 3, Y.shape).astype(np.float32)
    spots = [(560, 400), (700, 420), (610, 470), (690, 330), (585, 300)]
    for sx, sy in spots:
        cv2.circle(Y, (sx, sy), 5, 548.0, -1); cv2.circle(V, (sx // 2, sy // 2), 3, 632.0, -1)
    cv2.line(Y, (500, 250), (780, 250), 160.0, 4)
    Y = np.clip(np.rint(Y), 0, 1023).astype(np.uint16); U = U.astype(np.uint16); V = V.astype(np.uint16); Y0, U0, V0 = Y.copy(), U.copy(), V.copy()
    tone, share = soften_face(Y, U, V, box, 1.0, 4.0, 1023)
    spot = lambda P: float(np.mean([np.mean(P[sy - 30:sy + 30, sx - 30:sx + 30].astype(np.float32)) - float(P[sy, sx]) for sx, sy in spots]))
    line = lambda P: float(np.mean(P[230:236, 560:720].astype(np.float32)) - np.mean(P[249:252, 560:720].astype(np.float32)))
    far = np.ones((H, W), bool); far[0:720, 200:1080] = False
    checks = [("marks fade", spot(Y) < 0.4 * spot(Y0), f"{spot(Y0):.1f} -> {spot(Y):.1f} code values darker than the skin around"),
              ("red of the marks fades", float(V[spots[0][1] // 2, spots[0][0] // 2]) - 600 < 0.6 * (632 - 600), f"{float(V0[spots[0][1] // 2, spots[0][0] // 2]) - 600:.0f} -> {float(V[spots[0][1] // 2, spots[0][0] // 2]) - 600:.0f} above the skin"),
              ("a thin dark line stays", line(Y) > 0.8 * line(Y0), f"{line(Y0):.0f} -> {line(Y):.0f}"),
              ("nothing changes away from the face", bool((Y[far] == Y0[far]).all()), "outside the head area"),
              ("the skin colour is found", tone is not None and abs(tone[0] - 110) < 3 and abs(tone[1] - 150) < 3, f"Cb {tone[0]:.0f}, Cr {tone[1]:.0f}" if tone else "none")]
    for name, ok, what in checks:
        print(f"  {'ok  ' if ok else 'FAIL'} {name}: {what}")
    if not all(ok for _, ok, _ in checks):
        raise SystemExit("BEAUTY SELFTEST FAILED")
    print("BEAUTY SELFTEST PASSED")


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "people":
        print(people_report(people(again="--again" in a)))
    elif a[0] == "make":
        opt = {"who": "", "strength": 1.0}
        for k in ("who", "strength"):
            for i, v in enumerate(a):
                if v == "--" + k and i + 1 < len(a):
                    opt[k] = a[i + 1]
                elif v.startswith(f"--{k}="):
                    opt[k] = v.split("=", 1)[1]
        make(opt["who"], float(opt["strength"]), "--remember" in a)
    elif a[0] == "status":
        status()
    elif a[0] == "selftest":
        selftest()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
