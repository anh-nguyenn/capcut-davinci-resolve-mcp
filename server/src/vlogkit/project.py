"""Create or refresh the project file of a footage folder.

usage: python -m vlogkit.project <footage folder> [--title T] [--fps 30000/1001] [--size 1920x1080]
                                 [--language vi|en|auto] [--source alias=/other/footage/folder ...]

Clips are taken in natural file-name order ("2.mp4" before "10.mp4"). When every file name starts
with a different number, that number is the clip id ("007"); otherwise ids are 001, 002, ... in
order. Ids never change once assigned, so adding clips later keeps existing edits valid.
"""
import os, re, sys, json, glob, hashlib, subprocess, argparse
from fractions import Fraction
from concurrent.futures import ThreadPoolExecutor

VIDEO_EXT = (".mp4", ".mov", ".m4v", ".mts", ".m2ts", ".avi", ".mkv", ".mxf")
PHOTO_EXT = (".jpg", ".jpeg", ".png")
STD_FPS = ["24000/1001", "24", "25", "30000/1001", "30", "48", "50", "60000/1001", "60", "100", "120000/1001", "120"]
HOME = os.environ.get("VLOGKIT_HOME") or os.path.expanduser("~/.vlogkit")


def natural_key(name):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def user_config():
    p = os.path.join(HOME, "config.json")
    return json.load(open(p)) if os.path.exists(p) else {}


def snap_fps(text):
    try:
        f = float(Fraction(text))
    except (ValueError, ZeroDivisionError):
        return None
    if f <= 0:
        return None
    best = min(STD_FPS, key=lambda s: abs(float(Fraction(s)) - f))
    return best if abs(float(Fraction(best)) - f) < 0.02 * f else f"{Fraction(text).limit_denominator(1001)}"


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,pix_fmt:stream_tags=rotate:"
                        "stream_side_data=rotation:format=duration:format_tags=creation_time", "-of", "json", path],
                       capture_output=True, text=True)
    try:
        j = json.loads(r.stdout)
    except json.JSONDecodeError:
        return None
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v:
        return None
    rot = 0
    for sd in v.get("side_data_list", []):
        if "rotation" in sd:
            rot = int(round(float(sd["rotation"])))
    if not rot and v.get("tags", {}).get("rotate"):
        rot = int(v["tags"]["rotate"])
    w, h = int(v["width"]), int(v["height"])
    if abs(rot) % 180 == 90:
        w, h = h, w
    avg, rr = snap_fps(v.get("avg_frame_rate", "0/1")), snap_fps(v.get("r_frame_rate", "0/1"))
    out = {"dur": round(float(j.get("format", {}).get("duration") or 0), 3), "w": w, "h": h, "rot": rot,
           "fps": rr or avg, "codec": v.get("codec_name"),
           "audio": any(s.get("codec_type") == "audio" for s in j.get("streams", []))}
    if avg and rr and avg != rr:
        out["vfr"] = True            # variable frame rate: Resolve may drift, consider transcoding first
    ct = j.get("format", {}).get("tags", {}).get("creation_time")
    if ct:
        out["created"] = ct
    return out


def next_tag(tag):
    """a -> b, ..., z -> aa"""
    n = 0
    for ch in tag:
        n = n * 26 + (ord(ch) - 96)
    n += 1; out = ""
    while n:
        n, r = divmod(n - 1, 26); out = chr(97 + r) + out
    return out


def first_state(src):
    """Build state for a folder without a project file. The workspace may have been deleted after earlier builds
    while their stems and graphics are still in "edit assets" and in Resolve: start after the build tags found in
    the stem names, so no generated file is written again under a name Resolve has already imported."""
    tags = set()
    for f in glob.glob(os.path.join(glob.escape(src), "edit assets", "audio", "*")):
        m = re.search(r" - (?:music \(ducked\)|original audio|sound effects|narrator) ([a-z]+)\.(?:flac|wav)$", os.path.basename(f))
        if m:
            tags.add(m.group(1))
    tags = sorted(tags, key=lambda t: (len(t), t))
    return {"tag": next_tag(tags[-1]) if tags else "a", "imported": tags}


def assign_ids(names, existing, digits=3):
    """existing: {file: id}. Returns {file: id} for all names, keeping existing ids."""
    if not names:
        return {}
    out = {n: existing[n] for n in names if n in existing}
    new = [n for n in names if n not in existing]
    used = set(existing.values())
    prefixes = {n: re.match(r"\d+", n) for n in names}
    numeric = all(prefixes.values()) and len({int(m.group()) for m in prefixes.values()}) == len(names)
    if numeric and not any(not re.fullmatch(r"\d+", i) for i in used):
        width = max(digits, max(len(str(int(m.group()))) for m in prefixes.values()))
        for n in new:
            out[n] = str(int(prefixes[n].group())).zfill(width)
        if len(set(out.values())) == len(out):
            return out
        out = {n: existing[n] for n in names if n in existing}
    k = 1
    for n in new:
        while str(k).zfill(digits) in used:
            k += 1
        out[n] = str(k).zfill(digits); used.add(out[n])
    return out


def init(src, title=None, fps=None, size=None, language=None, sources=None):
    src = os.path.abspath(src)
    if not os.path.isdir(src):
        raise SystemExit(f"not a folder: {src}")
    dd = os.path.join(src, ".vlogkit"); os.makedirs(dd, exist_ok=True)
    pj = os.path.join(dd, "project.json")
    old = json.load(open(pj)) if os.path.exists(pj) else {}
    cfg = user_config()
    names = sorted((n for n in os.listdir(src) if not n.startswith(".") and os.path.isfile(os.path.join(src, n))), key=natural_key)
    vids = [n for n in names if n.lower().endswith(VIDEO_EXT)]
    pics = [n for n in names if n.lower().endswith(PHOTO_EXT)]
    with ThreadPoolExecutor(8) as ex:
        meta = dict(zip(vids, ex.map(lambda n: probe(os.path.join(src, n)), vids)))
    bad = [n + " (could not be read)" for n in vids if not meta[n]]
    bad += [n + " (HEIC photo: export it as JPG or PNG to use it)" for n in names if n.lower().endswith((".heic", ".heif"))]
    vids = [n for n in vids if meta[n]]
    ids = assign_ids(vids, {c["file"]: cid for cid, c in old.get("clips", {}).items()})
    clips = {ids[n]: dict(file=n, **meta[n]) for n in vids}
    pids = assign_ids(pics, {p["file"]: pid[1:] for pid, p in old.get("photos", {}).items()})
    photos = {}
    for n in pics:
        try:
            from PIL import Image, ImageOps
            pw, ph = ImageOps.exif_transpose(Image.open(os.path.join(src, n))).size
        except Exception:
            bad.append(n + " (photo could not be read)"); continue
        photos["p" + pids[n]] = {"file": n, "w": pw, "h": ph}
    if fps:                                     # given now: it has to be a frame rate, and is kept in its standard form (29.97 -> 30000/1001)
        asked, fps = fps, snap_fps(str(fps))
        if not fps:
            raise SystemExit(f"fps {asked!r} is not a frame rate: give a number or a fraction, such as 25 or 30000/1001")
    elif snap_fps(str(old.get("fps") or "")):   # the one this project already has, as it is
        fps = old["fps"]
    else:                                       # the user's standing preference, if it is a frame rate
        fps = snap_fps(str(cfg.get("fps") or ""))
    if not fps:
        tally = {}
        for c in clips.values():
            if c.get("fps"):
                tally[c["fps"]] = tally.get(c["fps"], 0) + c["dur"]
        fps = max(tally, key=tally.get) if tally else "30000/1001"
        while float(Fraction(fps)) > 31:        # high-frame-rate footage goes on a normal-speed timeline
            half = Fraction(fps) / 2
            fps = snap_fps(str(half))
    if size:
        w, h = (int(x) for x in size.lower().split("x"))
    else:
        w, h = old.get("width") or cfg.get("width") or 1920, old.get("height") or cfg.get("height") or 1080
    title = title or old.get("title") or os.path.basename(src.rstrip("/"))
    # the slug names this project's files in places every project shares (Resolve's LUT folder, the CapCut media
    # folder), so two folders with the same title ("Day 1" of two trips) must not get the same one
    slug = old.get("slug") or (re.sub(r"[^a-z0-9]+", "", title.lower())[:20] or "vlog") + "-" + hashlib.md5(src.encode()).hexdigest()[:6]
    srcs = dict(old.get("sources", {}))
    for s in sources or []:
        a, eq, d = s.partition("="); d = os.path.abspath(os.path.expanduser(d))
        if not a or not eq:
            raise SystemExit(f"source {s!r} must be written alias=/path/to/another/footage/folder")
        if not os.path.exists(os.path.join(d, ".vlogkit", "project.json")):     # its clips would silently not exist
            raise SystemExit(f"source '{a}': {d} has no vlogkit project. Run project_init on that folder first, then add it here.")
        srcs[a] = d
    proj = {"title": title, "slug": slug, "fps": fps, "width": w, "height": h,
            "language": language or old.get("language") or cfg.get("language") or "auto",
            "clips": clips, "photos": photos, "sources": srcs,
            "state": old.get("state") or first_state(src)}
    for k in ("theme", "resolve_project", "timeline", "render", "capcut"):      # what the builds and the render recorded
        if k in old:
            proj[k] = old[k]
    json.dump(proj, open(pj, "w"), ensure_ascii=False, indent=1)
    return proj, bad


def summary(proj, bad=()):
    c = proj["clips"]; tot = sum(x["dur"] for x in c.values())
    lines = [f'project "{proj["title"]}": {len(c)} clips, {tot/60:.1f} min of footage, {len(proj["photos"])} photos; '
             f'timeline {proj["width"]}x{proj["height"]} at {float(Fraction(proj["fps"])):.3f} fps; speech language: {proj["language"]}']
    if abs(proj["width"] * 9 - proj["height"] * 16) > 16:
        lines.append(f'WARNING: {proj["width"]}x{proj["height"]} is not 16:9. The bundled themes draw 1920x1080 pictures, so captions, cards and '
                     f'animations will not fit this frame. Only 16:9 is supported for now: use a 16:9 size')
    if proj["photos"]:
        lines.append("photos (open the files to look at them): " + "; ".join(f'{pid} = {p["file"]} {p.get("w", "?")}x{p.get("h", "?")}' for pid, p in sorted(proj["photos"].items())[:60]))
    ids = sorted(c)
    if ids and ids != [f"{i:03d}" for i in range(1, len(ids) + 1)]:
        lines.append("clip ids follow the number in each file name: " + ", ".join(ids[:60]) + (" ..." if len(ids) > 60 else ""))
    odd = [f'{cid} ({x["fps"]})' for cid, x in c.items() if x.get("fps") and x["fps"] != proj["fps"]]
    if odd:
        lines.append("clips with another frame rate than the timeline: " + ", ".join(odd[:20]) + (" ..." if len(odd) > 20 else ""))
    vert = [cid for cid, x in c.items() if x["h"] > x["w"]]
    if vert:
        lines.append("vertical clips: " + ", ".join(vert))
    vfr = [cid for cid, x in c.items() if x.get("vfr")]
    if vfr:
        lines.append("variable-frame-rate clips (phone footage; may drift in Resolve): " + ", ".join(vfr))
    mute = [cid for cid, x in c.items() if not x["audio"]]
    if mute:
        lines.append("clips without sound: " + ", ".join(mute))
    if bad:
        lines.append("files skipped: " + ", ".join(bad))
    lines.append("clips: " + "  ".join(f'{cid}={x["file"]}({x["dur"]:.0f}s)' for cid, x in c.items()))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("--title"); ap.add_argument("--fps"); ap.add_argument("--size")
    ap.add_argument("--language"); ap.add_argument("--source", action="append")
    a = ap.parse_args(argv)
    proj, bad = init(a.src, a.title, a.fps, a.size, a.language, a.source)
    print(summary(proj, bad))


if __name__ == "__main__":
    main()
