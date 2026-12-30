"""Music for a project, plus the user's own music library.

usage: python -m vlogkit.music add <audio file> [id] [--title T] [--source URL] [--license L] [--mood "words"] [--keep]
       python -m vlogkit.music list            tracks registered for this project
       python -m vlogkit.music library          tracks in the library (~/.vlogkit/music) with how often each was used
       python -m vlogkit.music profile <id>     energy over time, to choose where to start and where the drops are

`add` analyses tempo and beats (the edit snaps cuts to them) and registers the track under a short id.
With --keep the file is also copied into the library, so later videos can reuse it without the internet;
the library remembers title, source and licence so credits can be written when a video is posted.
"""
import os, re, sys, json, shutil, filecmp, subprocess, argparse
from . import lib as L

LIB = os.path.join(L.HOME, "music")
EXT = (".mp3", ".m4a", ".wav", ".flac", ".aac", ".ogg", ".aiff", ".aif")


def _load(p, default):
    return json.load(open(p)) if os.path.exists(p) else default


def catalog():
    return _load(os.path.join(LIB, "catalog.json"), {})


def analyse(path, out_json):
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    r = subprocess.run([sys.executable, "-m", "vlogkit.beats", path, "--json", out_json], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(out_json):
        raise SystemExit("music analysis failed: " + (r.stderr or r.stdout)[-400:])
    return json.load(open(out_json)), r.stdout


def add(path, mid=None, keep=False, **meta):
    path = os.path.abspath(path)
    if not os.path.exists(path):
        raise SystemExit(f"no such file: {path}")
    mid = mid or re.sub(r"[^a-z0-9]+", "", os.path.splitext(os.path.basename(path))[0].lower())[:16] or "track"
    if not re.fullmatch(r"\w[\w .-]*", mid):          # the id becomes file names in the workspace and in the library
        raise SystemExit(f"the id {mid!r} cannot be used: give a short name of letters and digits, such as funk or day2")
    if keep and not path.startswith(LIB + os.sep):
        os.makedirs(LIB, exist_ok=True); dst = os.path.join(LIB, mid + os.path.splitext(path)[1].lower())
        held = catalog().get(mid, {}).get("file")           # an id names one track in the library, for every video
        if (held and held != os.path.basename(dst)) or (os.path.exists(dst) and not filecmp.cmp(path, dst, shallow=False)):
            raise SystemExit(f"the music library already holds a different track under the id '{mid}' ({os.path.join(LIB, held or os.path.basename(dst))}). "
                             f"Register this file under another id (music_library lists the ids in use).")
        if not os.path.exists(dst):
            shutil.copy2(path, dst)
        path = dst
    info, text = analyse(path, os.path.join(L.DD, "music", "an", mid + ".json"))
    idx = L.music_index(); idx[mid] = {"path": path, **{k: v for k, v in meta.items() if v}}
    os.makedirs(os.path.join(L.DD, "music"), exist_ok=True)
    json.dump(idx, open(os.path.join(L.DD, "music", "index.json"), "w"), ensure_ascii=False, indent=1)
    if path.startswith(LIB + os.sep):
        cat = catalog(); e = cat.get(mid, {}); e.update({"file": os.path.basename(path), "bpm": round(info.get("bpm_fit") or 0, 1), "duration": round(info["duration"], 1)})
        e.update({k: v for k, v in meta.items() if v}); e.setdefault("used_in", [])
        if L.TITLE not in e["used_in"]:
            e["used_in"].append(L.TITLE)
        cat[mid] = e; json.dump(cat, open(os.path.join(LIB, "catalog.json"), "w"), ensure_ascii=False, indent=1)
    print(f"registered '{mid}': {info['duration']:.1f}s, {info.get('bpm_fit', 0):.1f} bpm, {len(info['beats'])} beats, first beat {info['beats'][0]:.2f}s")
    print(text.strip().split("\n")[-1])
    return mid


def profile(mid):
    b, j = L.beats(mid); e = j.get("beat_energy_db", []); bars = []
    for i in range(0, len(e) - 3, 8):
        bars.append((b[i], sum(e[i:i + 8]) / len(e[i:i + 8])))
    if not bars:
        print(f"{mid}: {j['duration']:.0f}s, {j.get('bpm_fit', 0):.1f} bpm, {len(b)} beats: too short for an energy profile (it needs at least 4 beats)")
        return
    lo = min(v for _, v in bars); hi = max(v for _, v in bars)
    print(f"{mid}: {j['duration']:.0f}s, {j.get('bpm_fit', 0):.1f} bpm. Energy per 8 beats (time: level 0-9):")
    print(" ".join(f"{t:.0f}s:{int(round(9 * (v - lo) / max(1e-6, hi - lo)))}" for t, v in bars))
    jumps = [f"{bars[i][0]:.1f}s" for i in range(1, len(bars)) if bars[i][1] - bars[i - 1][1] > 0.25 * (hi - lo)]
    print("big lifts (good places for a title or a new chapter):", ", ".join(jumps) or "none")


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add"); a.add_argument("path"); a.add_argument("id", nargs="?"); a.add_argument("--keep", action="store_true")
    for k in ("title", "source", "license", "mood"):
        a.add_argument("--" + k)
    sub.add_parser("list"); sub.add_parser("library"); p = sub.add_parser("profile"); p.add_argument("id")
    g = ap.parse_args()
    if g.cmd == "add":
        add(g.path, g.id, g.keep, title=g.title, source=g.source, license=g.license, mood=g.mood)
    elif g.cmd == "list":
        for mid, e in L.music_index().items():
            j = json.load(open(os.path.join(L.DD, "music", "an", mid + ".json")))
            print(f"{mid:<16} {j['duration']:6.1f}s {j.get('bpm_fit', 0):6.1f} bpm  {e.get('title', '')}  {e['path']}")
        folder = os.path.join(L.SRC, "music")
        if os.path.isdir(folder):
            idx = L.music_index().values(); known = {os.path.realpath(e["path"]) for e in idx} | {os.path.realpath(e["source"]) for e in idx if e.get("source")}
            sizes = {os.path.getsize(e["path"]) for e in idx if os.path.exists(e["path"])}
            new = [f for f in sorted(os.listdir(folder)) if f.lower().endswith(EXT) and os.path.realpath(os.path.join(folder, f)) not in known and os.path.getsize(os.path.join(folder, f)) not in sizes]
            if new:
                print("not registered yet, in the footage folder's music/:", ", ".join(new))
    elif g.cmd == "library":
        cat = catalog()
        if not cat:
            print(f"the library at {LIB} is empty")
        for mid, e in sorted(cat.items(), key=lambda kv: len(kv[1].get("used_in", []))):
            print(f"{mid:<16} {e.get('duration', 0):6.1f}s {e.get('bpm', 0):6.1f} bpm  in {len(e.get('used_in', []))} video(s)  mood: {e.get('mood', '-')}  "
                  f"title: {e.get('title', '-')}  licence: {e.get('license', '-')}  file: {os.path.join(LIB, e['file'])}")
    elif g.cmd == "profile":
        profile(g.id)


if __name__ == "__main__":
    main()
