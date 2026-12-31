"""The edit-script language.

An edit script is a short Python file that starts with ``from vlogkit.dsl import *`` and describes the
video from top to bottom: chapters (each with its music and colour look), then picture events that
advance a cursor along the timeline, with overlays, sound effects and narration attached to them.
``finish()`` writes the edit list that the graphics, audio and Resolve steps read.

All positions returned by events are timeline frames; times you pass in are seconds in the source clip.
See skills/vlog-editor/references/edit-script.md for the full reference with examples.
"""
import json, os, bisect, hashlib, itertools, subprocess
import numpy as np
from . import lib as L

FPS = L.FPS; DD = L.DD; W = L.W; H = L.H
V = []; OV = []; BITES = []; DUCK = []; SFX = []; CHAPS = []; GFX = []; ANIMS = []; WARN = []; NARR = []
st = {"cur": 0, "ch": None, "n": 0, "theme": "pop", "opts": {}, "beauty": True}
ROLE = dict(frame=5, fx=6, sub=7, title=8)       # overlay roles -> video tracks (2,3,4 are picture layers)
HOOK = {"attach": None}                            # set HOOK["attach"]=fn(event, options) to decorate every event
TAG = L.tag()


def fr(t):
    """seconds -> frames"""
    return int(round(t * FPS))


def theme(name, **options):
    """Choose the graphics theme: a bundled name ("pop", "signage", "storybook", "documentary", "vhs")
    or the path of your own theme file. Options are passed to the theme (see each theme's docstring)."""
    st["theme"] = name; st["opts"] = options


def beauty(on=True):
    """Whether the shots that follow may be shown from the beauty pass's smoothed copies (see beauty_make). They are
    by default, wherever a copy covers them; beauty(False) keeps what follows as filmed, and a single shot can say
    beauty=False. The script never names a copy: the compile swaps them in."""
    st["beauty"] = bool(on)


def _norm(w):
    return "".join(ch for ch in w.lower() if ch.isalnum())


def segspan(cid, a, b=None):
    """Source times of spoken words: from the first word of phrase `a` to the last word of phrase `b`
    (b=None: to the end of the sentence that holds `a`). Matching ignores case and punctuation."""
    _check_clip(cid); segs = L.segments(cid); words = [(_norm(w[2]), w) for w in L.words(cid)]; words = [x for x in words if x[0]]

    def find(ph, after=-1.0):
        toks = [t for t in (_norm(t) for t in ph.split()) if t]
        for i in range(len(words) - len(toks) + 1):
            if words[i][1][0] >= after - 0.01 and all(words[i + j][0] == toks[j] for j in range(len(toks))):
                return words[i][1][0], words[i + len(toks) - 1][1][1]
        for s in segs:                                      # no word timings (or split differently): fall back to the whole sentence
            if ph.lower() in s["text"].lower() and s["end"] > after:
                return s["start"], s["end"]
        raise SystemExit(f"words not found in what was heard in clip {cid}: {ph!r} (read transcript() for the exact wording)")
    t0, a_end = find(a)
    if b:
        return t0, find(b, t0)[1]
    seg = next((s for s in segs if s["start"] - 0.02 <= t0 <= s["end"] + 0.02), None)
    return t0, max(a_end, seg["end"]) if seg else a_end


def _check_clip(cid, kind="v"):
    if kind == "p":
        if cid not in L.PROJECT.get("photos", {}):
            raise SystemExit(f"no photo {cid!r}: this folder has {', '.join(sorted(L.PROJECT.get('photos', {}))) or 'no photos'}")
    elif cid not in L.CLIPS:
        ids = sorted(L.CLIPS); raise SystemExit(f"no clip {cid!r}: clips are {', '.join(ids[:40])}{' ...' if len(ids) > 40 else ''} (ids follow the number in each file name)")


def CH(name, music=None, m0=0.0, look=None, snap=True, xf=1.2, mgain=0.0, bpm=100.0):
    """Start a chapter. music = id of a registered track (None = no music), m0 = where in the track to
    start (snapped to a beat), look = colour look for its footage, snap = cut b-roll on beats,
    xf = crossfade seconds from the previous chapter's music, mgain = dB offset for this track.
    m0="continue" lets the previous chapter's track play straight on (new chapter, new look, same song)."""
    cont = m0 == "continue"
    if cont:
        p = CHAPS[-1] if CHAPS else None
        if not p or p["music"] != music or music is None:
            raise SystemExit('m0="continue" needs the previous chapter to use the same music track')
        m0 = p["m0"] + (st["cur"] - p["start"]) / FPS; xf = 0.0
    ch = {"name": name, "music": music, "m0": m0, "look": look, "snap": snap, "start": st["cur"], "xf": xf, "mgain": mgain}
    if cont:
        ch["cont"] = True                      # the audio step joins it to the previous chapter's stretch of music
    if music is not None:
        beats, info = L.beats(music); bpm = info.get("bpm_fit") or info.get("bpm")
        if not cont:
            ch["asked"] = m0; m0 = float(beats[np.argmin(np.abs(beats - m0))])
        ch["m0"] = m0
        ch["bf"] = [st["cur"] + fr(b - m0) for b in beats if b >= m0 - 0.02]; ch["mdur"] = info.get("duration") or float(beats[-1])
    else:
        ch["bf"] = [st["cur"] + int(round(i * 60.0 / bpm * FPS)) for i in range(4000)]; ch["mdur"] = 1e9
    ch["bpm"] = bpm; ch["blen"] = 60.0 / bpm * FPS
    if CHAPS:
        CHAPS[-1]["end"] = st["cur"]
    CHAPS.append(ch); st["ch"] = ch


def _beat_end(n, minlen=8):
    ch = st["ch"]; cur = st["cur"]; target = cur + n * ch["blen"]
    if not ch["snap"]:
        return int(round(target))
    bf = ch["bf"]; i = bisect.bisect_left(bf, target)
    cands = [bf[j] for j in (i - 1, i) if 0 <= j < len(bf) and bf[j] - cur >= minlen]
    if not cands:
        why = "the chapter has run past the end of its music: shorten it or start the track earlier" if (not bf or target > bf[-1]) else "the shot is shorter than the minimum: give it more beats"
        WARN.append(f"no beat for the shot at {cur / FPS:.1f}s ({ch['name']}): {why}"); return int(round(target))
    return min(cands, key=lambda x: abs(x - target))


def _len(n=None, dur=None, minlen=8):
    if dur is not None:
        return max(2, fr(dur))
    return _beat_end(n, minlen) - st["cur"]


def _name(kind):
    i = len(GFX)       # letters only: Resolve turns numbered stills into an image sequence
    return f"g{TAG}{chr(97 + i // 676)}{chr(97 + (i // 26) % 26)}{chr(97 + i % 26)}_{kind}"


def _track(role):
    """The video track of an overlay role: one of the names in ROLE, or a track number above the picture track.
    Anything else is refused here, at the line of the script that wrote it: it used to pass through as text and stop
    the storyboard and both editor builds later, with a TypeError from sorting text against numbers."""
    if role in ROLE:
        return ROLE[role]
    if isinstance(role, int) and not isinstance(role, bool) and role >= 2:
        return role
    raise SystemExit(f"overlay role {role!r} is not one of {', '.join(repr(k) for k in ROLE)} or a video track number from 2 up")


def ov(kind, r, n, role="sub", fi=3, fo=4, op=None, cm=None, **g):
    """Rendered still overlay of theme kind `kind` at timeline frame r for n frames. role picks the track
    ("frame", "fx", "sub", "title" or a track number); fi/fo = fade frames; op = opacity 0-100;
    cm = Resolve composite mode number; the remaining keywords go to the theme."""
    name = _name(kind); g.update(name=name, kind=kind); GFX.append(g)
    o = {"png": name, "r": int(r), "n": int(max(3, n)), "trk": _track(role), "fi": fi, "fo": fo}
    if op is not None: o["op"] = op
    if cm is not None: o["cm"] = cm
    OV.append(o); return o


def on(ev, kind, start=0.0, end=None, role="sub", **g):
    """Overlay tied to a picture event: from `start` to `end` seconds after the event begins (default: all of it)."""
    n = ev["n"] if end is None else fr(end)
    return ov(kind, ev["r"] + fr(start), n - fr(start), role, **g)


def at(ev, t):
    """timeline frame at which source time t (seconds) of event ev is shown"""
    x = ev.get("x", 1.0) or 1.0
    if x < 0:                                   # reversed: the shot begins at the end of its source range and runs back
        return ev["r"] + int(round((ev["s"] + ev["n"] - fr(t)) / -x))
    return ev["r"] + int(round((fr(t) - ev["s"]) / x))


def subs(ev, lines, kind="sub", role="sub", gap=2, **g):
    """Subtitles for a sound bite. lines = [(t0, t1, "text"), ...] with source times in seconds; each is
    clipped to the event and to the next line."""
    out = []; end = ev["r"] + ev["n"]
    for i, (t0, t1, text) in enumerate(lines):
        a = max(ev["r"], at(ev, t0)); b = min(end, at(ev, t1))
        if i + 1 < len(lines):
            b = min(b, at(ev, lines[i + 1][0]) - gap)
        if b - a >= 6:
            o = ov(kind, a, b - a, role, text=text, **g); o["sub"] = text; out.append(o)      # "sub": lets an editor show it as retypable text
    return out


def ova(name, r, n, role="fx", fi=0, fo=0, op=None, cm=None, s=0, ext="png"):
    """Overlay from a ready-made asset in the graphics folder: a still (png) or an animation with
    transparency (ext="mov", s = source start frame)."""
    o = {"png": name, "r": int(r), "n": int(max(2, n)), "trk": _track(role), "fi": fi, "fo": fo, "ext": ext, "s": s}
    if op is not None: o["op"] = op
    if cm is not None: o["cm"] = cm
    OV.append(o); return o


def anim(name, kind, **params):
    """Render (once, cached) an animation of the current theme, e.g. anim("opening", "board", rows=[...]).
    Returns {"name", "dur", "frames", "alpha", ...theme metadata}. Place it with M() if opaque or ova(ext="mov")
    if it has transparency."""
    from . import gfx
    info = gfx.render_anim(st["theme"], st["opts"], f"{name}_{TAG}", kind, params)
    ANIMS.append(info); return info


PROPS = ("zoom", "pan", "tilt", "rot", "crop", "flipx", "dz", "op", "cm", "fade")


def fillzoom(cid, kind="v"):
    """zoom that makes a clip or photo of another shape fill the frame (Resolve fits it inside by default)"""
    m = L.PROJECT["photos"].get(cid, {}) if kind == "p" else L.CLIPS.get(cid, {})
    w, h = m.get("w") or W, m.get("h") or H
    return round(max(W / w, H / h) / min(W / w, H / h), 4)


def _item(trk, kind, cid, s, n, r, x=1.0, look=None, **o):
    ev = {"trk": trk, "k": kind, "cid": cid, "s": int(s), "n": int(n), "r": int(r), "x": x, "look": look}
    for k in PROPS:
        if k in o and o[k] is not None:
            ev[k] = o[k]
    if kind in "vf" and (o.get("beauty") is False or not st["beauty"]):
        ev["beauty"] = False                   # this shot stays as filmed
    V.append(ev); return ev


def _add(kind, cid, s, n, x=1.0, **o):
    ch = st["ch"]
    if ch is None:
        raise SystemExit("start a chapter with CH(...) before adding pictures")
    if kind in "vfp":
        _check_clip(cid, kind)
    if int(n) < 1:
        raise SystemExit(f"the picture at {st['cur'] / FPS:.1f}s ({kind} {cid}) would be {int(n)} frames long: check its times")
    look = o.pop("look", ch["look"])
    if kind not in "vfp":
        look = None                            # cards and animations are drawn in their final colours
    if kind in "vfp" and o.pop("fill", kind == "p") and "zoom" not in o and fillzoom(cid, kind) > 1.002:
        o["zoom"] = fillzoom(cid, kind)          # fill=True: crop to fill the frame instead of showing bars
    ev = _item(1, kind, cid, s, n, st["cur"], x, look, **o); ev["ch"] = ch["name"]; ev["i"] = st["n"]
    fx = o.get("fx", ())
    if "dis" in fx: ev["tr"] = "dis"          # cross dissolve from the previous shot
    if "dip" in fx: ev["tr"] = "dip"          # dip to colour
    if "push" in fx: ev["dz"] = 1             # slow push-in (Resolve dynamic zoom)
    st["cur"] += int(n); st["n"] += 1
    if HOOK["attach"]:
        HOOK["attach"](ev, o)
    return ev


def S(cid, a, b=None, pre=0.15, post=0.25, lvl=-16.0, duck=-10.0, **o):
    """Sync sound bite: the picture with its own voice. a, b = source seconds, or a = words to find in
    the transcript (b = words that end it). lvl = voice loudness target, duck = dB the music drops."""
    _check_clip(cid)
    if not L.CLIPS[cid].get("audio", True):
        WARN.append(f"S({cid!r}): this clip has no sound, so the bite is silent")
    if not isinstance(a, str) and b is None:
        raise SystemExit(f"S({cid!r}, {a}): give the second at which the bite ends too (or words to find)")
    t0, t1 = (segspan(cid, a, b) if isinstance(a, str) else (a, b)); t0 = max(0, t0 - pre); t1 = min(L.clip_dur(cid) - 0.04, t1 + post)
    s = fr(t0); n = fr(t1) - s
    if n < 2:
        raise SystemExit(f"S({cid!r}, {a!r}, {b!r}): nothing of that is inside the clip, which is {L.clip_dur(cid):.1f}s long")
    ev = _add("v", cid, s, n, **o)
    BITES.append({"cid": cid, "t0": s / FPS, "dur": n / FPS, "at": ev["r"] / FPS, "lvl": lvl, "kind": "voice"})
    DUCK.append((ev["r"] / FPS, (ev["r"] + n) / FPS, duck)); return ev


def B(cid, t, n=2, x=1.0, amb=-31.0, stab=True, dur=None, **o):
    """B-roll for n beats (or dur seconds) from about t seconds. x = speed (0.5 slow motion, 4 fast,
    negative = reverse: then t is the moment shown first and the clip runs backwards from it).
    amb = level of the clip's own ambience under the music (None = silent; only at normal speed).
    stab = pick the steadiest moment near t."""
    _check_clip(cid); d = _len(n, dur); need = d / FPS * abs(x); clip = L.clip_dur(cid)
    if need > clip - 0.1:
        WARN.append(f"{cid}@{t}: source too short for {need:.1f}s at speed {x}")
    if x < 0:
        # Resolve plays a reversed clip backwards from the END of the range it was given, and needs
        # n * |x| source frames before that point: so t is the moment shown first (the latest one).
        hi = max(need + 0.05, min(t, clip - 0.05)); ev = _add("v", cid, max(0, fr(hi) - d), d, x=x, **o)
        return ev
    t0 = L.best_start(cid, t, need)[0] if (stab and abs(x) <= 1.5) else max(0, min(t, clip - need - 0.05))
    ev = _add("v", cid, fr(t0), d, x=x, **o)
    if amb is not None and x == 1.0 and L.CLIPS[cid].get("audio", True):
        BITES.append({"cid": cid, "t0": fr(t0) / FPS, "dur": d / FPS, "at": ev["r"] / FPS, "lvl": amb, "kind": "amb"})
    return ev


def VO(cid, t0, t1, lvl=-16.0, duck=-11.0, pre=0.1, post=0.2):
    """Voice-over: the sound of cid[t0:t1] starts at the cursor while other pictures play (add them
    afterwards). Returns its length in seconds."""
    _check_clip(cid); asked = (t0, t1)
    t0 = max(0, t0 - pre); t1 = min(L.clip_dur(cid) - 0.04, t1 + post); a = st["cur"] / FPS
    if t1 - t0 < 0.05:
        raise SystemExit(f"VO({cid!r}, {asked[0]}, {asked[1]}): nothing of that is inside the clip, which is {L.clip_dur(cid):.1f}s long")
    BITES.append({"cid": cid, "t0": t0, "dur": t1 - t0, "at": a, "lvl": lvl, "kind": "voice"}); DUCK.append((a, a + t1 - t0, duck)); return t1 - t0


def F(cid, t, n=4, dur=None, **o):
    """Freeze frame of cid at t seconds for n beats (or dur seconds)."""
    _check_clip(cid); last = max(0.0, L.clip_dur(cid) - 0.1)
    if t > last:
        WARN.append(f"F({cid}@{t}): past the end of the clip ({L.clip_dur(cid):.1f}s), its last frame is used"); t = last
    return _add("f", cid, fr(t), _len(n, dur, 20), **o)


def P(photo, n=3, dur=None, **o):
    """Photo (id like "p001") for n beats or dur seconds."""
    return _add("p", photo, 0, _len(n, dur, 15), **o)


def C(kind, n=None, dur=3.0, **g):
    """Full-screen card rendered by the theme (title, chapter card, ...), as a picture event."""
    opts = {k: g.pop(k) for k in list(g) if k in ("fx", "cap")}
    name = _name(kind); g.update(name=name, kind=kind, opaque=True); GFX.append(g)
    return _add("c", name, 0, _len(n, dur if n is None else None), **opts)


def M(a, dur=None, s=0.0, **o):
    """Opaque animation clip as a picture event. a = the dict returned by anim() or an asset name."""
    name = a["name"] if isinstance(a, dict) else a
    dur = dur if dur is not None else (a["dur"] - s if isinstance(a, dict) else None)
    if dur is None:
        raise SystemExit("M(): give dur for a named asset")
    return _add("m", name, fr(s), fr(dur), **o)


def place(rect, cx=None, cy=None, zf=1.0, rot=None):
    """Transform that shows a clip inside rect=(x, y, w, h) of the frame (picture-in-picture, split
    screens), keeping the source point (cx, cy) in the middle of the window. Use as B(..., **place(...))
    on a layer: LAY(cid, t, trk=2, **place((1000, 80, 800, 450)))."""
    cx = W / 2 if cx is None else cx; cy = H / 2 if cy is None else cy
    x, y, w, h = rect; z = max(w / W, h / H) * zf; vw = w / z; vh = h / z
    cx = min(max(cx, vw / 2), W - vw / 2); cy = min(max(cy, vh / 2), H - vh / 2)
    p = {"zoom": round(z, 4), "crop": [round(cx - vw / 2, 1), round(W - (cx + vw / 2), 1), round(cy - vh / 2, 1), round(H - (cy + vh / 2), 1)],
         "pan": round((x + w / 2) - W / 2 - (cx - W / 2) * z, 1), "tilt": round(-((y + h / 2) - H / 2 - (cy - H / 2) * z), 1)}
    if rot:
        p["rot"] = rot
    return p


def LAY(cid, t, trk=2, r=None, n=None, x=1.0, look="ch", kind="v", amb=None, **props):
    """Extra picture layer (track 2-4) over the last picture event, or at frame r for n frames."""
    if st["ch"] is None:
        raise SystemExit("start a chapter with CH(...) before adding pictures")
    if kind in "vfp":
        _check_clip(cid, kind)
    base = [e for e in V if e["trk"] == 1]
    if not base and (r is None or n is None):
        raise SystemExit("LAY() goes over the last picture event: add one first, or give r= and n=")
    r = base[-1]["r"] if r is None else r; n = base[-1]["n"] if n is None else n
    if look == "ch":
        look = st["ch"]["look"]
    if props.pop("fill", False) and "zoom" not in props:
        props["zoom"] = fillzoom(cid, kind)
    if kind == "v" and t + n / FPS * abs(x) > L.clip_dur(cid) + 0.05:
        WARN.append(f"LAY {cid}@{t}: source too short for {n / FPS * abs(x):.1f}s at speed {x}")
    ev = _item(trk, kind, cid, fr(t) if kind != "p" else 0, n, r, x, look if kind in "vfp" else None, **props)
    if amb is not None and kind == "v" and x == 1.0:
        BITES.append({"cid": cid, "t0": fr(t) / FPS, "dur": n / FPS, "at": r / FPS, "lvl": amb, "kind": "amb"})
    return ev


def N(text, voice="Daniel", rate=165, lvl=-15.0, at=None, duck=-12.0, gap=0.0):
    """Narrator line spoken by the macOS speech synthesizer, placed at the cursor (or `at` seconds).
    It goes on its own audio track so it can be muted or re-recorded. Returns its length in seconds."""
    os.makedirs(DD + "/narr", exist_ok=True); h = hashlib.md5(f"{voice}|{rate}|{text}".encode()).hexdigest()[:10]; p = f"{DD}/narr/{h}.wav"
    if not os.path.exists(p):
        a = p[:-4] + ".aiff"; subprocess.run(["say", "-v", voice, "-r", str(rate), "-o", a, text], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a, "-ar", "48000", "-ac", "2", p], check=True); os.remove(a)
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", p], capture_output=True, text=True).stdout)
    t = (st["cur"] / FPS if at is None else at) + gap
    NARR.append({"wav": p, "at": t, "dur": d, "lvl": lvl, "text": text}); DUCK.append((t - 0.05, t + d + 0.1, duck)); return d + gap


def sfx(name, dt=0.0, lvl=-22, at=None):
    """Sound effect `name` (see the sound list) at the cursor + dt seconds, or at `at` seconds."""
    from . import sfx as _sfx
    if name not in _sfx.GEN and not os.path.exists(os.path.join(L.SRC, "sfx", name)) and not any(os.path.exists(os.path.join(L.SRC, "sfx", name + e)) for e in (".wav", ".mp3", ".m4a", ".flac")):
        raise SystemExit(f"unknown sound effect {name!r}. Built in: {', '.join(_sfx.GEN)} (or a file in the footage folder's sfx/)")
    SFX.append((name, (st["cur"] / FPS if at is None else at) + dt, lvl))


def now():
    """current cursor position in frames"""
    return st["cur"]


def finish(fade_out=0.8):
    """Write the edit list and print the report. Read the report: OVERRUN means a chapter is longer than
    its music, WARN lines need a look. fade_out = seconds of fade to black on the last picture."""
    if not CHAPS:
        raise SystemExit("empty edit: no chapters")
    CHAPS[-1]["end"] = st["cur"]
    if not any(e["trk"] == 1 for e in V):
        raise SystemExit("empty edit: no pictures (add S, B, F, P, C or M events after CH)")
    last = [e for e in V if e["trk"] == 1][-1]
    if fade_out and "fade" not in last:
        last["fade"] = [0, min(last["n"] // 2, fr(fade_out))]
    spans = {}; moved = []                              # track -> [(start, end)] of the overlays that stay on it
    for o in sorted(OV, key=lambda o: o["r"]):
        if spans.get(o["trk"]) and o["r"] < spans[o["trk"]][-1][1]:
            moved.append(o)
        else:
            spans.setdefault(o["trk"], []).append((o["r"], o["r"] + o["n"]))
    for o in moved:                                     # overlays that collide on a track move to the first spare one (9, 10, ...) with room
        a, b = o["r"], o["r"] + o["n"]
        o["trk"] = next(t for t in itertools.count(9) if all(b <= s or a >= e for s, e in spans.get(t, [])))
        spans.setdefault(o["trk"], []).append((a, b)); WARN.append(f"overlay moved to V{o['trk']}: {o['png']} @{o['r']}")
    for trk in (2, 3, 4):
        last = -1
        for e in sorted([e for e in V if e["trk"] == trk], key=lambda e: e["r"]):
            if e["r"] < last:
                WARN.append(f"LAYER OVERLAP on V{trk} @{e['r']}")
            last = e["r"] + e["n"]
    for o in OV:
        if o["r"] + o["n"] > st["cur"]:
            WARN.append(f"overlay {o['png']} runs past the end of the video")
    end = st["cur"] / FPS                               # sound that outlasts the pictures is cut where the video ends
    for b in BITES:
        if b["kind"] == "voice" and b["at"] + b["dur"] > end + 0.1:
            WARN.append(f"the voice of {b['cid']} that starts at {b['at']:.1f}s runs {b['at'] + b['dur'] - end:.1f}s past the end of the video "
                        f"and is cut off there: add pictures after it, or shorten it")
    for nr in NARR:
        if nr["at"] + nr["dur"] > end + 0.1:
            WARN.append(f"the narrator line at {nr['at']:.1f}s runs {nr['at'] + nr['dur'] - end:.1f}s past the end of the video "
                        f"and is cut off there: add pictures after it")
    for name, t, _lvl in SFX:
        if t >= end:
            WARN.append(f"sound effect {name!r} at {t:.1f}s starts after the end of the video ({end:.1f}s) and is not heard")
    blines = []
    try:                                                    # shots the beauty pass has smoothed copies for are shown from those
        from . import beauty as _beauty
        blines, bwarn = _beauty.report(_beauty.apply(V, FPS)); WARN.extend(bwarn)
    except Exception as e:
        WARN.append(f"the beauty pass's copies could not be used ({type(e).__name__}: {e}): every shot is shown as filmed")
    out = {"fps": FPS, "total": st["cur"], "tag": TAG, "theme": st["theme"], "theme_options": st["opts"],
           "v": V, "ov": OV, "bites": BITES, "duck": DUCK, "sfx": SFX, "narr": NARR, "anims": ANIMS,
           "chapters": [{k: v for k, v in c.items() if k not in ("bf", "asked")} for c in CHAPS]}
    json.dump(out, open(DD + "/edl.json", "w"), ensure_ascii=False)
    json.dump({"theme": st["theme"], "options": st["opts"], "jobs": GFX}, open(DD + "/gfx_jobs.json", "w"), ensure_ascii=False)
    base = [e for e in V if e["trk"] == 1]; T = st["cur"]
    print(f"total {T} frames = {T/FPS:.1f}s ({T/FPS/60:.2f} min); pictures {len(base)}; layers {len(V)-len(base)}; overlays {len(OV)}; "
          f"graphics {len(GFX)}; animations {len(ANIMS)}; voice bites {sum(1 for b in BITES if b['kind']=='voice')}; narration {len(NARR)}; sfx {len(SFX)}; build tag {TAG}")
    for c in CHAPS:
        used = c["m0"] + (c["end"] - c["start"]) / FPS
        over = "OVERRUN" if c["music"] and used > c["mdur"] - 0.5 else ""
        print(f"  {c['name']:<14} {c['start']/FPS:6.1f}-{c['end']/FPS:6.1f}s ({(c['end']-c['start'])/FPS:5.1f}s) "
              f"music {c['music']} {c['m0']:.2f}-{used:.1f} of {c['mdur'] if c['music'] else 0:.0f}s"
              + (f" (asked {c['asked']:g}, moved to the beat)" if c.get("asked") is not None and abs(c["asked"] - c["m0"]) > 0.02 else "") + f" look {c['look']} {over}")
    for l in blines:
        print(l)
    spoken = [b for b in BITES if b["kind"] == "voice"]
    if spoken:
        print("  spoken lines (check each says what you meant):")
        for b in spoken[:80]:
            ws = [w[2] for w in L.words(b["cid"]) if b["t0"] - 0.05 <= w[0] and w[1] <= b["t0"] + b["dur"] + 0.05]
            print(f"    {b['at']:6.1f}s  {b['cid']} {b['t0']:.1f}-{b['t0'] + b['dur']:.1f}  {' '.join(ws)[:110] or '(no words heard)'}")
    try:                                                    # names that would only fail later
        from . import looks as _looks, gfx as _gfx
        for lk in sorted({e["look"] for e in V if e.get("look")}):
            try:
                _looks.cube_path(lk)
            except SystemExit:
                WARN.append(f"look {lk!r} has not been made yet (looks_make), the build would stop on it")
        th = _gfx.load_theme(st["theme"], st["opts"]); kinds = set(getattr(th, "KINDS", {}))
        made = {g["name"] for g in GFX} | {j["name"] for j in getattr(th, "EXTRA", [])} | {a["name"] for a in ANIMS}
        for o in OV:                                         # ova("white", ...) in a theme without that asset, a typo, a file not there yet
            if o["png"] not in made and not os.path.exists(os.path.join(L.GFX_OUT, f"{o['png']}.{o.get('ext', 'png')}")):
                WARN.append(f"overlay asset {o['png']!r} is not made by theme {st['theme']!r} and is not a file in the graphics folder: "
                            f"the build would stop on it (theme_kinds lists each theme's always-rendered assets)")
        for g in GFX:
            if kinds and g["kind"] not in kinds:
                WARN.append(f"theme {st['theme']!r} has no graphic kind {g['kind']!r} (it has: {', '.join(sorted(kinds))})")
            elif not kinds and hasattr(th, "body"):          # HTML themes: building the markup is cheap and shows a bad kind or a missing field now
                try:
                    th.body(dict(g))
                except SystemExit as e:
                    WARN.append(f"graphic {g['name']} (kind {g['kind']!r}): {e}")
                except Exception as e:
                    WARN.append(f"graphic {g['name']} (kind {g['kind']!r}) cannot be drawn: {type(e).__name__}: {e} (theme_kinds lists the kinds and their fields)")
    except Exception as e:
        WARN.append(f"could not check looks and graphic kinds ({type(e).__name__}: {e})")
    for w in WARN[:40]:
        print("  WARN", w)


__all__ = ["theme", "beauty", "CH", "S", "B", "VO", "F", "P", "C", "M", "LAY", "N", "ov", "on", "at", "subs", "ova", "anim", "sfx",
           "place", "fillzoom", "now", "fr", "finish", "segspan", "TAG", "HOOK", "ROLE", "FPS", "W", "H", "V", "OV", "WARN"]
