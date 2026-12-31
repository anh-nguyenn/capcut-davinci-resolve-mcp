"""Project paths and shared media helpers.

Every pipeline module is run as ``python -m vlogkit.<module>`` with the environment variable
``VLOGKIT_PROJECT`` set to the footage folder. This module reads ``<footage>/.vlogkit/project.json``
(written by ``vlogkit.project``) and exposes the paths and helpers the other modules share.
"""
import os, json, subprocess, re
from fractions import Fraction
import numpy as np

SRC = os.environ.get("VLOGKIT_PROJECT", "")
if not SRC or not os.path.isdir(SRC):
    raise SystemExit("VLOGKIT_PROJECT must point at the footage folder (run project_init first).")
SRC = os.path.abspath(SRC)
DD = os.path.join(SRC, ".vlogkit")                 # workspace: caches and intermediate files
ASSETS = os.path.join(SRC, "edit assets")           # durable files that Resolve imports
GFX_OUT = os.path.join(ASSETS, "graphics")
AUDIO_OUT = os.path.join(ASSETS, "audio")
EXPORT = os.path.join(SRC, "export")
HOME = os.environ.get("VLOGKIT_HOME") or os.path.expanduser("~/.vlogkit")   # user-level library and history
_pj = os.path.join(DD, "project.json")
if not os.path.exists(_pj):
    raise SystemExit(f"No project file at {_pj}. Run project_init for this folder first.")
PROJECT = json.load(open(_pj))
TITLE = PROJECT["title"]
SAFE_TITLE = re.sub(r'[\\/:*?"<>|]+', " ", TITLE).strip() or "vlog"      # usable in file names
SLUG = PROJECT["slug"]
FPS = float(Fraction(PROJECT["fps"]))
FPS_STR = PROJECT["fps"]                              # e.g. "30000/1001"
W, H = int(PROJECT["width"]), int(PROJECT["height"])
SR = 48000
class _ById(dict):
    """A table by clip or photo id. Asking it for an id the project does not have ends the step with the ids that
    exist, where a plain dict would end it with a bare KeyError and a traceback ("12" for "012" is an easy slip)."""
    what = "clip"

    def __missing__(self, key):
        ids = sorted(self)
        raise SystemExit(f"no {self.what} {key!r}: this project has {', '.join(ids[:40]) or 'none'}{' ...' if len(ids) > 40 else ''}")


class _Photos(_ById):
    what = "photo"


CLIPS = _ById(PROJECT.get("clips", {}))               # id -> {file, dur, w, h, fps, rot, audio}
FILES = _ById({cid: os.path.join(SRC, c["file"]) for cid, c in CLIPS.items()})
PHOTOS = _Photos({pid: os.path.join(SRC, p["file"]) for pid, p in PROJECT.get("photos", {}).items()})
_ASR = _ById({cid: os.path.join(DD, "asr", cid + ".json") for cid in CLIPS})
# footage of other vlogkit projects, addressed as "alias:id" (flashbacks, recaps)
for _alias, _dir in PROJECT.get("sources", {}).items():
    _op = os.path.join(_dir, ".vlogkit", "project.json")
    if os.path.exists(_op):
        for _cid, _c in json.load(open(_op)).get("clips", {}).items():
            _k = f"{_alias}:{_cid}"
            CLIPS[_k] = _c; FILES[_k] = os.path.join(_dir, _c["file"])
            _ASR[_k] = os.path.join(_dir, ".vlogkit", "asr", _cid + ".json")


def register_beauty(s):
    """A smoothed copy made by the beauty pass (see beauty.py) is a clip of its own, "beauty:<clip>.<key>": a stretch
    of its clip, without sound. The edit list is pointed at it where a shot shows the person it was made for."""
    CLIPS[s["id"]] = {"file": s["file"], "dur": s["dur"], "w": s["w"], "h": s["h"], "fps": s["fps"], "rot": 0, "audio": False, "of": s["cid"]}
    FILES[s["id"]] = os.path.join(SRC, s["file"]); _ASR[s["id"]] = _ASR.get(s["cid"], "")


try:
    _bm = json.load(open(os.path.join(DD, "beauty.json")))
except (OSError, ValueError):
    _bm = {}
for _s in _bm.get("segments", []):
    if os.path.exists(os.path.join(SRC, _s["file"])):
        register_beauty(_s)


def tag():
    """Letters that make this build's generated file names unique (see resolve.py: Resolve must never
    see a changed file under a path it has already imported)."""
    return json.load(open(_pj)).get("state", {}).get("tag", "a")


def asr_path(cid):
    return _ASR[cid]


def clip_fps(cid):
    return float(Fraction(CLIPS[cid].get("fps") or PROJECT["fps"]))


_dur = {}
def clip_dur(cid):
    if cid not in _dur:
        d = CLIPS[cid].get("dur")
        if not d:
            d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                      "default=nw=1:nk=1", FILES[cid]], capture_output=True, text=True).stdout)
        _dur[cid] = float(d)
    return _dur[cid]


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, **kw)


_mcache = {}
def motion(cid, t0, t1, fps=10):
    """Frame-to-frame difference (camera/subject motion) and brightness between t0 and t1."""
    key = (cid, round(t0, 2), round(t1, 2))
    if key in _mcache:
        return _mcache[key]
    t0 = max(0, t0)
    raw = run(["ffmpeg", "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{t1-t0:.3f}", "-i", FILES[cid], "-an",
               "-vf", f"fps={fps},scale=96:54,format=gray", "-f", "rawvideo", "-"]).stdout
    fr = np.frombuffer(raw, dtype=np.uint8)
    fr = fr[:len(fr) // (54 * 96) * 54 * 96].reshape(-1, 54, 96).astype(np.float32)
    d = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2)) if len(fr) > 1 else np.zeros(1)
    br = fr.mean(axis=(1, 2)) if len(fr) else np.zeros(1)
    _mcache[key] = (d, br)
    return d, br


def best_start(cid, t, dur, before=0.7, after=1.3, fps=10):
    """Start time near t whose window of `dur` seconds is the steadiest (least motion)."""
    a = max(0.0, t - before); b = min(clip_dur(cid) - dur - 0.1, t + after)
    if b <= a:
        return max(0.0, min(t, clip_dur(cid) - dur - 0.05)), 0.0
    d, _ = motion(cid, a, b + dur, fps); n = max(1, int(dur * fps)); best = (1e9, a)
    for i in range(0, max(1, len(d) - n + 1)):
        w = d[i:i + n]; score = w.max() + 0.5 * w.mean() + 0.15 * abs((a + i / fps) - t)
        if score < best[0]:
            best = (score, a + i / fps)
    return best[1], best[0]


def segments(cid):
    p = asr_path(cid)
    return json.load(open(p)).get("segments", []) if os.path.exists(p) else []


def words(cid):
    out = []
    for s in segments(cid):
        for w in s.get("words", []):
            out.append((w["start"], w["end"], w["word"].strip()))
    return out


def lufs(args):
    """Integrated loudness and true peak of ffmpeg input args, e.g. ["-i", path]."""
    r = run(["ffmpeg", "-hide_banner", "-nostats"] + args + ["-af", "ebur128=peak=true", "-f", "null", "-"]).stderr.decode()
    I = re.findall(r"^\s+I:\s+(-?[\d.]+) LUFS", r, re.M); P = re.findall(r"^\s+Peak:\s+(-?[\d.]+) dBFS", r, re.M)
    return (float(I[-1]) if I else None, float(P[-1]) if P else None)


def load_audio(path, ch=2, sr=SR, ss=None, t=None):
    cmd = (["ffmpeg", "-v", "error"] + (["-ss", f"{ss:.4f}"] if ss is not None else [])
           + (["-t", f"{t:.4f}"] if t is not None else [])
           + ["-i", path, "-map", "0:a:0", "-f", "f32le", "-ac", str(ch), "-ar", str(sr), "-"])
    return np.frombuffer(run(cmd, check=True).stdout, dtype=np.float32).reshape(-1, ch).astype(np.float64)


def save_audio(path, x, sr=SR):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", str(x.shape[1]),
                          "-i", "-", "-c:a", "pcm_s24le", path], stdin=subprocess.PIPE)
    p.stdin.write(x.astype(np.float32).tobytes()); p.stdin.close(); p.wait()


def check_built():
    """Stop a build when the graphics or the stems were made for an earlier compile: they share file names with
    the new edit, so it would be built with the old captions and out-of-sync sound, and nothing would say so."""
    edl = os.path.join(DD, "edl.json")
    if not os.path.exists(edl):
        raise SystemExit("no compiled edit yet: run edit_build first")
    for what, p in (("graphics", os.path.join(DD, "gfx", "rendered")), ("audio stems", os.path.join(DD, "stems.json"))):
        if not os.path.exists(p) or os.path.getmtime(p) < os.path.getmtime(edl):
            raise SystemExit(f"the {what} are older than the compiled edit (it was compiled again without rendering them): "
                             f"run edit_build, then build")


# ---------------- music registered for this project (see music.py)
def music_index():
    p = os.path.join(DD, "music", "index.json")
    return json.load(open(p)) if os.path.exists(p) else {}


def music_path(mid):
    idx = music_index()
    if mid not in idx:
        raise SystemExit(f"music '{mid}' is not registered; call music_add first (known: {sorted(idx)})")
    return idx[mid]["path"]


def beats(mid):
    music_path(mid)
    j = json.load(open(os.path.join(DD, "music", "an", mid + ".json")))
    return np.array(j["beats"]), j
